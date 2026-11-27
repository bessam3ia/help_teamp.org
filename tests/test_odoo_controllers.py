# -*- coding: utf-8 -*-
"""
Unit Tests for Odoo API Controller Payload Transformation & GeoJSON Map Generation Logic.
"""

import json
import pytest
from datetime import datetime

def transform_pwa_payload(data: dict) -> tuple:
    """Simulates submit_disaster_request validation & mapping"""
    phone_raw = data.get('phone', '').strip()
    if not phone_raw:
        raise ValueError("Missing required phone")

    location = data.get('location', {})
    lat = float(location.get('lat', 0.0))
    lng = float(location.get('lng', 0.0))

    req_vals = {
        'phone': phone_raw,
        'latitude': lat,
        'longitude': lng,
        'landmark_desc': data.get('landmark', ''),
        'immediate_danger': bool(data.get('immediateDanger', False)),
        'household_size': max(1, int(data.get('householdSize', 1))),
        'has_elderly': 'elderly' in data.get('vulnerable', []),
        'has_infants': 'infants' in data.get('vulnerable', []),
        'has_pregnant': 'pregnant' in data.get('vulnerable', []),
        'has_disabled': 'disabled' in data.get('vulnerable', []),
    }

    needs = data.get('needs', {})
    food_storage = data.get('foodStorage', 'non_perishable')
    need_vals = []
    if needs.get('water'):
        need_vals.append({'category': 'water', 'quantity_needed': 1})
    if needs.get('food'):
        need_vals.append({'category': 'food', 'food_storage_type': food_storage, 'quantity_needed': 1})
    if needs.get('medical'):
        need_vals.append({'category': 'medical', 'quantity_needed': 1})

    return req_vals, need_vals


def generate_geojson_layers(incidents: list, resources: list, danger_requests: list) -> dict:
    """Simulates get_public_map_layers logic"""
    features = []
    for inc in incidents:
        features.append({
            'type': 'Feature',
            'geometry': {'type': 'Point', 'coordinates': [inc['lng'], inc['lat']]},
            'properties': {
                'layer_type': 'incident_cluster',
                'incident_id': inc['id'],
                'severity': inc.get('severity', 'medium'),
                'request_count': inc.get('request_count', 1),
                'total_headcount': inc.get('total_headcount', 1)
            }
        })
    for res in resources:
        features.append({
            'type': 'Feature',
            'geometry': {'type': 'Point', 'coordinates': [res.get('lng', 0.0), res.get('lat', 0.0)]},
            'properties': {
                'layer_type': 'relief_depot',
                'name': res['name'],
                'category': res['category'],
                'quantity_available': res['quantity_available']
            }
        })
    for req in danger_requests:
        features.append({
            'type': 'Feature',
            'geometry': {'type': 'Point', 'coordinates': [req['lng'], req['lat']]},
            'properties': {
                'layer_type': 'danger_hazard',
                'reference': req['name'],
                'triage_score': req['triage_score']
            }
        })
    return {'type': 'FeatureCollection', 'features': features}


def test_pwa_payload_transformation():
    payload = {
        "phone": "+15550199",
        "location": {"lat": 36.7538, "lng": 3.0588},
        "immediateDanger": True,
        "householdSize": 5,
        "vulnerable": ["elderly", "disabled"],
        "needs": {"water": True, "food": True, "medical": True},
        "foodStorage": "refrigerated",
        "landmark": "Near Hospital"
    }

    req_vals, need_vals = transform_pwa_payload(payload)
    assert req_vals['phone'] == "+15550199"
    assert req_vals['immediate_danger'] is True
    assert req_vals['household_size'] == 5
    assert req_vals['has_elderly'] is True
    assert req_vals['has_disabled'] is True
    assert req_vals['has_infants'] is False
    assert len(need_vals) == 3
    food_need = [n for n in need_vals if n['category'] == 'food'][0]
    assert food_need['food_storage_type'] == 'refrigerated'


def test_geojson_map_layers_generation():
    incidents = [{'id': 1, 'lat': 36.75, 'lng': 3.05, 'severity': 'critical', 'request_count': 3, 'total_headcount': 12}]
    resources = [{'name': 'Central Water Depot', 'category': 'water', 'quantity_available': 500, 'lat': 36.76, 'lng': 3.06}]
    danger = [{'name': 'REQ/2026/08/00001', 'lat': 36.752, 'lng': 3.051, 'triage_score': 95}]

    geojson = generate_geojson_layers(incidents, resources, danger)
    assert geojson['type'] == 'FeatureCollection'
    assert len(geojson['features']) == 3
    types = [f['properties']['layer_type'] for f in geojson['features']]
    assert 'incident_cluster' in types
    assert 'relief_depot' in types
    assert 'danger_hazard' in types
