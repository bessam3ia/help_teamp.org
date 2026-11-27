# -*- coding: utf-8 -*-
"""
Unit Tests for Spatiotemporal Incident Clustering & Centroid Recalculation Engine.
Radius threshold: 150 meters (0.15 km). Time window: 3 hours.
"""

import math
import pytest
from datetime import datetime, timedelta

def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Haversine distance in kilometers"""
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2.0) ** 2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
         math.sin(dlon / 2.0) ** 2)
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return R * c


class MockIncident:
    def __init__(self, incident_id: int, lat: float, lng: float, created_at: datetime):
        self.id = incident_id
        self.latitude = lat
        self.longitude = lng
        self.created_at = created_at
        self.active = True
        self.request_list = []
        self.request_count = 0
        self.total_headcount = 0
        self.highest_triage_score = 0
        self.severity = 'low'
        self.bounding_box = ""

    def add_request(self, req):
        self.request_list.append(req)
        self.recompute()

    def recompute(self):
        count = len(self.request_list)
        self.request_count = count
        if count > 0:
            self.total_headcount = sum(r['household_size'] for r in self.request_list)
            scores = [r['triage_score'] for r in self.request_list]
            self.highest_triage_score = max(scores) if scores else 0
            
            lats = [r['latitude'] for r in self.request_list]
            lngs = [r['longitude'] for r in self.request_list]
            self.latitude = sum(lats) / len(lats)
            self.longitude = sum(lngs) / len(lngs)
            
            min_lat, max_lat = min(lats), max(lats)
            min_lng, max_lng = min(lngs), max(lngs)
            self.bounding_box = f"[{min_lat:.5f},{min_lng:.5f}]-[{max_lat:.5f},{max_lng:.5f}]"

            if self.highest_triage_score >= 76:
                self.severity = 'critical'
            elif self.highest_triage_score >= 51:
                self.severity = 'high'
            elif self.highest_triage_score >= 26:
                self.severity = 'medium'
            else:
                self.severity = 'low'


class MockClusteringEngine:
    def __init__(self):
        self.incidents = []
        self.next_id = 1

    def cluster_request(self, req: dict, current_time: datetime = None) -> int:
        now = current_time or datetime.utcnow()
        three_hours_ago = now - timedelta(hours=3)

        matched_incident = None
        min_dist = float('inf')

        for inc in self.incidents:
            if inc.active and inc.created_at >= three_hours_ago:
                dist_km = haversine_km(req['latitude'], req['longitude'], inc.latitude, inc.longitude)
                if dist_km <= 0.15 and dist_km < min_dist:
                    min_dist = dist_km
                    matched_incident = inc

        if matched_incident:
            matched_incident.add_request(req)
            return matched_incident.id
        else:
            new_inc = MockIncident(self.next_id, req['latitude'], req['longitude'], now)
            self.next_id += 1
            new_inc.add_request(req)
            self.incidents.append(new_inc)
            return new_inc.id


def test_haversine_formula_accuracy():
    # Distance between Eiffel Tower (48.8584, 2.2945) and Arc de Triomphe (48.8738, 2.2950) ~ 1.71 km
    dist = haversine_km(48.8584, 2.2945, 48.8738, 2.2950)
    assert 1.6 < dist < 1.8


def test_spatial_clustering_within_150m():
    engine = MockClusteringEngine()
    now = datetime(2026, 8, 28, 14, 0, 0)

    # Base Point: Lat 36.75380, Lng 3.05880
    req1 = {
        'id': 1,
        'latitude': 36.75380,
        'longitude': 3.05880,
        'household_size': 3,
        'triage_score': 60
    }
    inc_id1 = engine.cluster_request(req1, current_time=now)
    assert inc_id1 == 1

    # Second Point: Lat 36.75440, Lng 3.05880 (~66 meters away) within 15 minutes
    req2 = {
        'id': 2,
        'latitude': 36.75440,
        'longitude': 3.05880,
        'household_size': 2,
        'triage_score': 85
    }
    inc_id2 = engine.cluster_request(req2, current_time=now + timedelta(minutes=15))
    assert inc_id2 == 1  # Should cluster into incident 1

    inc = engine.incidents[0]
    assert inc.request_count == 2
    assert inc.total_headcount == 5
    assert inc.highest_triage_score == 85
    assert inc.severity == 'critical'
    # Centroid should be arithmetic mean: (36.75380 + 36.75440) / 2 = 36.75410
    assert pytest.approx(inc.latitude, abs=1e-5) == 36.75410


def test_spatial_clustering_exceeding_150m_creates_new_incident():
    engine = MockClusteringEngine()
    now = datetime(2026, 8, 28, 14, 0, 0)

    req1 = {'id': 1, 'latitude': 36.75000, 'longitude': 3.05000, 'household_size': 2, 'triage_score': 40}
    inc1 = engine.cluster_request(req1, now)

    # Point ~500 meters away (0.5 km > 0.15 km)
    req2 = {'id': 2, 'latitude': 36.75450, 'longitude': 3.05000, 'household_size': 4, 'triage_score': 70}
    inc2 = engine.cluster_request(req2, now)

    assert inc1 != inc2
    assert len(engine.incidents) == 2


def test_temporal_clustering_exceeding_3h_creates_new_incident():
    engine = MockClusteringEngine()
    now = datetime(2026, 8, 28, 14, 0, 0)

    # First request at 14:00
    req1 = {'id': 1, 'latitude': 36.75380, 'longitude': 3.05880, 'household_size': 1, 'triage_score': 50}
    inc1 = engine.cluster_request(req1, now)

    # Second request at exact same location, but 4 hours later (18:00 > 14:00 + 3h)
    req2 = {'id': 2, 'latitude': 36.75380, 'longitude': 3.05880, 'household_size': 2, 'triage_score': 90}
    inc2 = engine.cluster_request(req2, now + timedelta(hours=4))

    assert inc1 != inc2
    assert len(engine.incidents) == 2
