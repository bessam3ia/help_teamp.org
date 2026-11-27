# -*- coding: utf-8 -*-
"""
Adversarial Stress Test Harness: Spatial & Temporal Clustering
Boundary tolerances, geodesic edge cases, antipodal points, prime meridian & equator crossings.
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
                if dist_km <= 0.15 and dist_km < min_dist:  # 150m threshold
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


# ============================================================================
# 1. EXTREME SPATIAL BOUNDARY TESTS (149.9m vs 150.1m)
# ============================================================================

def test_exact_distance_boundary_149_9m_clusters():
    """
    149.9 meters (0.1499 km <= 0.15 km) MUST cluster into existing incident.
    1 degree of latitude ~ 111.195 km at equator.
    0.1499 km / 111.195 km = 0.00134808 degrees latitude.
    """
    engine = MockClusteringEngine()
    now = datetime(2026, 8, 28, 12, 0, 0)
    
    base_lat, base_lng = 0.0, 0.0
    req1 = {'id': 1, 'latitude': base_lat, 'longitude': base_lng, 'household_size': 2, 'triage_score': 50}
    inc_id1 = engine.cluster_request(req1, now)

    # Offset to yield exactly ~149.9 meters
    dlat = 0.1499 / 6371.0 * (180.0 / math.pi)  # in degrees
    req2 = {'id': 2, 'latitude': base_lat + dlat, 'longitude': base_lng, 'household_size': 3, 'triage_score': 80}
    
    dist = haversine_km(base_lat, base_lng, req2['latitude'], req2['longitude'])
    assert pytest.approx(dist * 1000, abs=0.1) == 149.9
    assert dist <= 0.15

    inc_id2 = engine.cluster_request(req2, now)
    assert inc_id2 == inc_id1
    assert len(engine.incidents) == 1
    assert engine.incidents[0].request_count == 2
    assert engine.incidents[0].total_headcount == 5
    assert engine.incidents[0].highest_triage_score == 80
    assert engine.incidents[0].severity == 'critical'


def test_exact_distance_boundary_150_1m_rejects():
    """
    150.1 meters (0.1501 km > 0.15 km) MUST NOT cluster; MUST create a new incident.
    """
    engine = MockClusteringEngine()
    now = datetime(2026, 8, 28, 12, 0, 0)
    
    base_lat, base_lng = 0.0, 0.0
    req1 = {'id': 1, 'latitude': base_lat, 'longitude': base_lng, 'household_size': 1, 'triage_score': 40}
    inc_id1 = engine.cluster_request(req1, now)

    # Offset to yield exactly ~150.1 meters
    dlat = 0.1501 / 6371.0 * (180.0 / math.pi)  # in degrees
    req2 = {'id': 2, 'latitude': base_lat + dlat, 'longitude': base_lng, 'household_size': 2, 'triage_score': 60}
    
    dist = haversine_km(base_lat, base_lng, req2['latitude'], req2['longitude'])
    assert pytest.approx(dist * 1000, abs=0.1) == 150.1
    assert dist > 0.15

    inc_id2 = engine.cluster_request(req2, now)
    assert inc_id2 != inc_id1
    assert len(engine.incidents) == 2


# ============================================================================
# 2. EXTREME TEMPORAL BOUNDARY TESTS (2h59m vs 3h01m)
# ============================================================================

def test_temporal_boundary_2h_59m_clusters():
    """
    At 2 hours 59 minutes (179 min <= 180 min), request within 150m MUST cluster.
    """
    engine = MockClusteringEngine()
    t0 = datetime(2026, 8, 28, 10, 0, 0)
    
    req1 = {'id': 1, 'latitude': 36.7500, 'longitude': 3.0500, 'household_size': 2, 'triage_score': 50}
    inc_id1 = engine.cluster_request(req1, t0)

    # 2 hours 59 minutes later
    t1 = t0 + timedelta(hours=2, minutes=59)
    req2 = {'id': 2, 'latitude': 36.7505, 'longitude': 3.0500, 'household_size': 1, 'triage_score': 65}
    
    dist = haversine_km(req1['latitude'], req1['longitude'], req2['latitude'], req2['longitude'])
    assert dist <= 0.15  # ~55 meters

    inc_id2 = engine.cluster_request(req2, t1)
    assert inc_id2 == inc_id1
    assert len(engine.incidents) == 1


def test_temporal_boundary_3h_01m_creates_new():
    """
    At 3 hours 01 minutes (181 min > 180 min), request at exact same location MUST create new incident.
    """
    engine = MockClusteringEngine()
    t0 = datetime(2026, 8, 28, 10, 0, 0)
    
    req1 = {'id': 1, 'latitude': 36.7500, 'longitude': 3.0500, 'household_size': 2, 'triage_score': 50}
    inc_id1 = engine.cluster_request(req1, t0)

    # 3 hours 1 minute later
    t1 = t0 + timedelta(hours=3, minutes=1)
    req2 = {'id': 2, 'latitude': 36.7500, 'longitude': 3.0500, 'household_size': 1, 'triage_score': 70}

    inc_id2 = engine.cluster_request(req2, t1)
    assert inc_id2 != inc_id1
    assert len(engine.incidents) == 2


# ============================================================================
# 3. GEODESIC SPECIAL COORDINATE CROSSINGS
# ============================================================================

def test_prime_meridian_crossing():
    """
    Two points on opposite sides of Prime Meridian (Greenwich: lat 51.4769, lng -0.0005 vs +0.0005).
    Distance is ~70 meters -> MUST cluster.
    """
    engine = MockClusteringEngine()
    now = datetime(2026, 8, 28, 12, 0, 0)

    req1 = {'id': 1, 'latitude': 51.4769, 'longitude': -0.0005, 'household_size': 1, 'triage_score': 30}
    req2 = {'id': 2, 'latitude': 51.4769, 'longitude': 0.0005, 'household_size': 2, 'triage_score': 60}

    dist = haversine_km(req1['latitude'], req1['longitude'], req2['latitude'], req2['longitude'])
    assert dist < 0.15  # ~69.8m

    inc1 = engine.cluster_request(req1, now)
    inc2 = engine.cluster_request(req2, now)
    assert inc1 == inc2
    assert pytest.approx(engine.incidents[0].longitude, abs=1e-6) == 0.0  # Centroid at Prime Meridian


def test_equator_crossing():
    """
    Two points across the Equator (lat -0.0005 to +0.0005, lng 0.0).
    Distance is ~111 meters -> MUST cluster.
    """
    engine = MockClusteringEngine()
    now = datetime(2026, 8, 28, 12, 0, 0)

    req1 = {'id': 1, 'latitude': -0.0005, 'longitude': 0.0, 'household_size': 4, 'triage_score': 45}
    req2 = {'id': 2, 'latitude': 0.0005, 'longitude': 0.0, 'household_size': 1, 'triage_score': 55}

    dist = haversine_km(req1['latitude'], req1['longitude'], req2['latitude'], req2['longitude'])
    assert dist < 0.15  # ~111.2m

    inc1 = engine.cluster_request(req1, now)
    inc2 = engine.cluster_request(req2, now)
    assert inc1 == inc2
    assert pytest.approx(engine.incidents[0].latitude, abs=1e-6) == 0.0


def test_antipodal_points_maximum_distance():
    """
    Antipodal points (e.g., North Pole (90, 0) and South Pole (-90, 0), or (0, 0) and (0, 180)).
    Distance is ~20,015 km (half Earth circumference).
    MUST NOT cluster.
    """
    engine = MockClusteringEngine()
    now = datetime(2026, 8, 28, 12, 0, 0)

    # (0, 0) vs (0, 180)
    req1 = {'id': 1, 'latitude': 0.0, 'longitude': 0.0, 'household_size': 1, 'triage_score': 20}
    req2 = {'id': 2, 'latitude': 0.0, 'longitude': 180.0, 'household_size': 1, 'triage_score': 90}

    dist = haversine_km(req1['latitude'], req1['longitude'], req2['latitude'], req2['longitude'])
    assert pytest.approx(dist, abs=1.0) == 20015.08  # Half circumference pi * 6371

    inc1 = engine.cluster_request(req1, now)
    inc2 = engine.cluster_request(req2, now)
    assert inc1 != inc2
    assert len(engine.incidents) == 2


def test_massive_cluster_centroid_convergence():
    """
    Cluster of 50 requests randomly scattered in a 100m circle around (36.7500, 3.0500).
    Centroid must converge accurately, headcount must sum up, and peak severity must match max.
    """
    engine = MockClusteringEngine()
    now = datetime(2026, 8, 28, 12, 0, 0)

    base_lat, base_lng = 36.7500, 3.0500
    expected_headcount = 0
    max_score = 0

    for i in range(50):
        angle = 2 * math.pi * (i / 50.0)
        radius_m = (i % 5 + 1) * 15.0  # 15m to 75m
        dlat = (radius_m / 1000.0) / 6371.0 * (180.0 / math.pi) * math.cos(angle)
        dlng = (radius_m / 1000.0) / (6371.0 * math.cos(math.radians(base_lat))) * (180.0 / math.pi) * math.sin(angle)
        
        hc = (i % 4) + 1
        expected_headcount += hc
        score = 20 + i
        if score > max_score:
            max_score = score

        req = {
            'id': i + 1,
            'latitude': base_lat + dlat,
            'longitude': base_lng + dlng,
            'household_size': hc,
            'triage_score': score
        }
        inc_id = engine.cluster_request(req, now)
        assert inc_id == 1

    assert len(engine.incidents) == 1
    inc = engine.incidents[0]
    assert inc.request_count == 50
    assert inc.total_headcount == expected_headcount
    assert inc.highest_triage_score == max_score
    assert inc.severity == 'low' if max_score <= 25 else ('medium' if max_score <= 50 else ('high' if max_score <= 75 else 'critical'))
    # Centroid should be within 5 meters of base_lat, base_lng
    c_dist = haversine_km(base_lat, base_lng, inc.latitude, inc.longitude) * 1000.0
    assert c_dist < 5.0
