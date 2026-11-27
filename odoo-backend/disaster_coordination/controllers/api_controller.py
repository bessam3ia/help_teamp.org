# -*- coding: utf-8 -*-
from odoo import http
from odoo.http import request
from datetime import datetime
import json
import logging
import re

_logger = logging.getLogger(__name__)

class DisasterApiController(http.Controller):

    @http.route(['/api/request/submit', '/api/v1/request/submit'], type='json', auth='public', methods=['POST'], csrf=False)
    def submit_disaster_request(self, **kwargs):
        """
        High-throughput emergency intake endpoint for Web PWA and Mobile App.
        Ingests emergency victim reports with multi-category needs, vulnerable flags,
        calculates triage score, and clusters into spatial incidents.
        """
        data = request.jsonrequest if hasattr(request, 'jsonrequest') and request.jsonrequest else kwargs
        _logger.info("Inbound Disaster Emergency Submission: %s", data)

        try:
            phone_raw = data.get('phone', '').strip()
            if not phone_raw:
                return {'success': False, 'error': 'Missing required reporter phone number.'}

            location = data.get('location', {})
            lat = float(location.get('lat', 0.0))
            lng = float(location.get('lng', 0.0))

            req_vals = {
                'phone': phone_raw,
                'latitude': lat,
                'longitude': lng,
                'plus_code': data.get('plus_code') or data.get('plusCode', ''),
                'landmark_desc': data.get('landmark', ''),
                'immediate_danger': bool(data.get('immediateDanger', False)),
                'household_size': max(1, int(data.get('householdSize', 1))),
                'has_elderly': 'elderly' in data.get('vulnerable', []),
                'has_infants': 'infants' in data.get('vulnerable', []),
                'has_pregnant': 'pregnant' in data.get('vulnerable', []),
                'has_disabled': 'disabled' in data.get('vulnerable', []),
                'status': 'reported',
            }

            new_req = request.env['disaster.request'].sudo().create(req_vals)

            # Ingest Categorized Need Items
            needs = data.get('needs', {})
            food_storage = data.get('foodStorage', 'non_perishable')
            need_vals_list = []

            if isinstance(needs, dict):
                if needs.get('water'):
                    need_vals_list.append({
                        'request_id': new_req.id,
                        'category': 'water',
                        'quantity_needed': 1
                    })
                if needs.get('food'):
                    need_vals_list.append({
                        'request_id': new_req.id,
                        'category': 'food',
                        'food_storage_type': food_storage if food_storage in ['non_perishable', 'daily', 'refrigerated'] else 'non_perishable',
                        'quantity_needed': 1
                    })
                if needs.get('shelter'):
                    need_vals_list.append({
                        'request_id': new_req.id,
                        'category': 'shelter',
                        'quantity_needed': 1
                    })
                if needs.get('clothing'):
                    need_vals_list.append({
                        'request_id': new_req.id,
                        'category': 'clothing',
                        'quantity_needed': 1
                    })
                if needs.get('medical'):
                    need_vals_list.append({
                        'request_id': new_req.id,
                        'category': 'medical',
                        'quantity_needed': 1
                    })
                if needs.get('search_rescue') or needs.get('rescue'):
                    need_vals_list.append({
                        'request_id': new_req.id,
                        'category': 'search_rescue',
                        'quantity_needed': 1
                    })
            elif isinstance(needs, list):
                for item in needs:
                    cat = item.get('category')
                    if cat:
                        need_vals_list.append({
                            'request_id': new_req.id,
                            'category': cat,
                            'food_storage_type': item.get('food_storage_type', 'non_perishable'),
                            'quantity_needed': item.get('quantity', 1)
                        })

            if need_vals_list:
                request.env['disaster.request.need'].sudo().create(need_vals_list)
                # Recompute triage score with newly created needs
                new_req._compute_triage_score()

            return {
                'success': True,
                'tracking_id': new_req.id,
                'reference': new_req.name,
                'triage_score': new_req.triage_score,
                'status': new_req.status,
                'incident_id': new_req.incident_id.id if new_req.incident_id else None,
                'incident_code': new_req.incident_id.name if new_req.incident_id else None,
            }
        except Exception as e:
            _logger.error("Error submitting disaster request: %s", str(e), exc_info=True)
            return {'success': False, 'error': str(e)}

    @http.route(['/api/sms/webhook', '/api/sms/twilio/webhook'], type='http', auth='public', methods=['POST', 'GET'], csrf=False)
    def handle_sms_webhook(self, **kwargs):
        """
        Inbound Telecom SMS Webhook parsing compact 'HELP|LOC:...' format.
        Protocol: HELP|LOC:lat,lng|DANGER:1|NEEDS:WATER,FOOD-REFRIGERATED,MEDIC|HC:4|TEL:+15550199|LND:Central Hospital
        """
        sms_body = kwargs.get('body', '') or kwargs.get('text', '') or kwargs.get('Body', '')
        sender_phone = kwargs.get('from', '') or kwargs.get('msisdn', '') or kwargs.get('From', '')
        _logger.info("Inbound Telecom SMS Webhook: Sender=%s, Body=%s", sender_phone, sms_body)

        if not sms_body or 'HELP' not in sms_body:
            return request.make_response(
                json.dumps({'status': 'ERROR', 'error': 'INVALID_FORMAT', 'message': 'Missing HELP prefix'}),
                status=400,
                headers=[('Content-Type', 'application/json')]
            )

        try:
            parts = [p.strip() for p in sms_body.split('|') if p.strip()]
            lat, lng = 0.0, 0.0
            immediate_danger = False
            headcount = 1
            landmark = ''
            needs_tokens = []
            alt_phone = ''

            for part in parts:
                if part.startswith('LOC:'):
                    coords = part[4:].split(',')
                    if len(coords) == 2:
                        try:
                            lat, lng = float(coords[0]), float(coords[1])
                        except ValueError:
                            pass
                elif part.startswith('DANGER:'):
                    immediate_danger = (part[7:].strip() in ['1', 'true', 'TRUE', 'yes'])
                elif part.startswith('HC:'):
                    try:
                        headcount = int(part[3:].strip())
                    except ValueError:
                        headcount = 1
                elif part.startswith('LND:'):
                    landmark = part[4:].strip()
                elif part.startswith('TEL:'):
                    alt_phone = part[4:].strip()
                elif part.startswith('NEEDS:'):
                    needs_tokens = [n.strip().upper() for n in part[6:].split(',') if n.strip()]

            final_phone = alt_phone or sender_phone or 'SMS-UNKNOWN'

            new_req = request.env['disaster.request'].sudo().create({
                'phone': final_phone,
                'latitude': lat,
                'longitude': lng,
                'immediate_danger': immediate_danger,
                'household_size': headcount,
                'landmark_desc': f"[SMS Ingestion] {landmark}" if landmark else "[SMS Ingestion]",
                'status': 'reported',
            })

            # Create Needs from tokens
            need_records = []
            for token in needs_tokens:
                if 'WATER' in token:
                    need_records.append({'request_id': new_req.id, 'category': 'water'})
                elif 'FOOD' in token:
                    storage = 'refrigerated' if 'REFRIGERATED' in token or 'COLD' in token else 'non_perishable'
                    need_records.append({'request_id': new_req.id, 'category': 'food', 'food_storage_type': storage})
                elif 'SHELTER' in token or 'TENT' in token:
                    need_records.append({'request_id': new_req.id, 'category': 'shelter'})
                elif 'MEDIC' in token:
                    need_records.append({'request_id': new_req.id, 'category': 'medical'})
                elif 'CLOTH' in token:
                    need_records.append({'request_id': new_req.id, 'category': 'clothing'})
                elif 'RESCUE' in token:
                    need_records.append({'request_id': new_req.id, 'category': 'search_rescue'})

            if need_records:
                request.env['disaster.request.need'].sudo().create(need_records)
                new_req._compute_triage_score()

            response_payload = {
                'status': 'OK',
                'reference': new_req.name,
                'triage_score': new_req.triage_score,
                'danger': new_req.immediate_danger,
                'incident_id': new_req.incident_id.id if new_req.incident_id else None
            }
            return request.make_response(
                json.dumps(response_payload),
                status=200,
                headers=[('Content-Type', 'application/json')]
            )
        except Exception as e:
            _logger.error("Error processing SMS webhook: %s", str(e), exc_info=True)
            return request.make_response(
                json.dumps({'status': 'ERROR', 'error': str(e)}),
                status=500,
                headers=[('Content-Type', 'application/json')]
            )

    @http.route(['/api/responder/assigned', '/api/v1/responder/assigned'], type='json', auth='public', methods=['POST'], csrf=False)
    def fetch_assigned_requests(self, **kwargs):
        """
        Fetch active assigned cases for field responder mobile app.
        Supports session user or responder_id / phone parameter authentication.
        """
        data = request.jsonrequest if hasattr(request, 'jsonrequest') and request.jsonrequest else kwargs
        user = request.env.user
        responder_id = data.get('responder_id')
        responder_phone = data.get('phone')

        domain = []
        if responder_id:
            domain = [('id', '=', int(responder_id))]
        elif responder_phone:
            domain = [('phone', '=', str(responder_phone))]
        elif user and user.id != request.env.ref('base.public_user').id:
            domain = ['|', ('user_id', '=', user.id), ('employee_id.user_id', '=', user.id)]
        else:
            return {'success': False, 'error': 'Unauthorized: Responder identity not provided.'}

        responder = request.env['disaster.responder'].sudo().search(domain, limit=1)
        if not responder:
            return {'success': False, 'error': 'Responder record not found.'}

        # Update telemetry location if provided
        if 'lat' in data and 'lng' in data:
            responder.sudo().write({
                'current_lat': float(data['lat']),
                'current_lng': float(data['lng'])
            })

        requests = request.env['disaster.request'].sudo().search([
            ('responder_id', '=', responder.id),
            ('status', 'in', ['matched', 'dispatched', 'en_route'])
        ], order='triage_score desc, create_date desc')

        results = []
        for r in requests:
            results.append({
                'id': r.id,
                'reference': r.name,
                'phone': r.phone,
                'lat': r.latitude,
                'lng': r.longitude,
                'plus_code': r.plus_code,
                'triage_score': r.triage_score,
                'immediate_danger': r.immediate_danger,
                'household_size': r.household_size,
                'landmark': r.landmark_desc,
                'status': r.status,
                'vulnerabilities': {
                    'elderly': r.has_elderly,
                    'infants': r.has_infants,
                    'pregnant': r.has_pregnant,
                    'disabled': r.has_disabled,
                },
                'needs': [{
                    'category': n.category,
                    'food_storage': n.food_storage_type,
                    'quantity': n.quantity_needed,
                    'status': n.status
                } for n in r.need_ids]
            })

        return {
            'success': True,
            'responder_id': responder.id,
            'responder_name': responder.name,
            'organization': responder.organization_id.name if responder.organization_id else '',
            'availability_status': responder.availability_status,
            'requests': results
        }

    @http.route(['/api/responder/sync-outbox', '/api/responder/status-update', '/api/v1/responder/status-update'], type='json', auth='public', methods=['POST'], csrf=False)
    def sync_responder_outbox(self, **kwargs):
        """
        Synchronize offline status transitions and delivery resolution mutations from Mobile App.
        Payload: { 'mutations': [ { 'request_id': 101, 'new_status': 'delivered', 'reason': '...', 'timestamp': '...' } ] }
        """
        data = request.jsonrequest if hasattr(request, 'jsonrequest') and request.jsonrequest else kwargs
        mutations = data.get('mutations', [])
        if not mutations and 'request_id' in data:
            mutations = [data]

        applied_count = 0
        errors = []

        valid_statuses = ['reported', 'triaged', 'matched', 'dispatched', 'en_route', 'delivered', 'resolved', 'failed', 'stale']

        for m in mutations:
            req_id = m.get('request_id')
            new_status = m.get('new_status') or m.get('status')
            reason = m.get('reason') or m.get('notes', '')

            if not req_id or not new_status:
                continue

            if new_status not in valid_statuses:
                errors.append(f"Invalid status '{new_status}' for request {req_id}")
                continue

            req = request.env['disaster.request'].sudo().browse(int(req_id))
            if req.exists():
                update_vals = {
                    'status': new_status,
                    'last_checkin_time': fields.Datetime.now(),
                }
                if reason:
                    existing_notes = req.resolution_notes or ''
                    update_vals['resolution_notes'] = f"{existing_notes}\n[{datetime.utcnow().isoformat()}] Status -> {new_status}: {reason}".strip()

                req.sudo().write(update_vals)
                applied_count += 1
            else:
                errors.append(f"Request ID {req_id} not found.")

        return {
            'success': len(errors) == 0 or applied_count > 0,
            'applied_count': applied_count,
            'errors': errors,
            'synced_at': datetime.utcnow().isoformat() + 'Z'
        }

    @http.route(['/api/public/map-layers', '/api/v1/public/map-layers'], type='http', auth='public', methods=['GET'], csrf=False)
    def get_public_map_layers(self, **kwargs):
        """
        Public unauthenticated GeoJSON endpoint rendering map layers:
        - Incident Cluster Zones
        - Relief Distribution Depots / Open Shelters / Water Points
        - Immediate Danger Hazard Zones
        """
        try:
            features = []

            # 1. Incident Clusters
            incidents = request.env['disaster.incident'].sudo().search([('active', '=', True)])
            for inc in incidents:
                features.append({
                    'type': 'Feature',
                    'geometry': {
                        'type': 'Point',
                        'coordinates': [inc.longitude, inc.latitude]
                    },
                    'properties': {
                        'layer_type': 'incident_cluster',
                        'incident_id': inc.id,
                        'code': inc.name,
                        'landmark': inc.landmark_desc or 'Active Incident Zone',
                        'severity': inc.severity or 'medium',
                        'highest_triage_score': inc.highest_triage_score,
                        'request_count': inc.request_count,
                        'total_headcount': inc.total_headcount,
                        'bounding_box': inc.bounding_box or ''
                    }
                })

            # 2. Open Shelters and Water Points from Resources
            resources = request.env['disaster.resource'].sudo().search([('quantity_available', '>', 0)])
            for res in resources:
                # If organization has known coordinates or general region
                features.append({
                    'type': 'Feature',
                    'geometry': {
                        'type': 'Point',
                        'coordinates': [0.0, 0.0]  # default fallback
                    },
                    'properties': {
                        'layer_type': 'relief_depot',
                        'resource_id': res.id,
                        'name': res.name,
                        'category': res.category,
                        'organization': res.organization_id.name if res.organization_id else '',
                        'quantity_available': res.quantity_available,
                        'has_cold_chain': res.has_cold_chain_capacity,
                        'location': res.location_desc or 'Emergency Supply Point'
                    }
                })

            # 3. Danger Zone Points
            danger_requests = request.env['disaster.request'].sudo().search([
                ('immediate_danger', '=', True),
                ('status', 'not in', ['resolved', 'failed'])
            ], limit=100)
            for req in danger_requests:
                features.append({
                    'type': 'Feature',
                    'geometry': {
                        'type': 'Point',
                        'coordinates': [req.longitude, req.latitude]
                    },
                    'properties': {
                        'layer_type': 'danger_hazard',
                        'request_id': req.id,
                        'reference': req.name,
                        'triage_score': req.triage_score,
                        'household_size': req.household_size,
                        'landmark': req.landmark_desc or 'Life Threat Rescue Needed'
                    }
                })

            geojson_data = {
                'type': 'FeatureCollection',
                'features': features,
                'generated_at': datetime.utcnow().isoformat() + 'Z'
            }

            return request.make_response(
                json.dumps(geojson_data),
                status=200,
                headers=[('Content-Type', 'application/json'), ('Access-Control-Allow-Origin', '*')]
            )
        except Exception as e:
            _logger.error("Error generating map layers: %s", str(e), exc_info=True)
            return request.make_response(
                json.dumps({'error': str(e)}),
                status=500,
                headers=[('Content-Type', 'application/json')]
            )
