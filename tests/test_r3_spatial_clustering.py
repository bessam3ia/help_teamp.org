"""
Test Suite: R3 - Spatial & Temporal Clustering Algorithm
Covers:
- Haversine distance accuracy
- Spatiotemporal incident grouping (<= 150 meters and <= 3 hours)
- Incident isolation (> 150 meters or > 3 hours)
- Dynamic incident centroid recalculation on member addition (arithmetic mean)
- Aggregation recalculations: request_count, total_headcount, peak triage score
- Multi-incident nearest cluster selection and active vs inactive status handling
"""

import math
from datetime import datetime, timedelta, timezone
import pytest

def haversine_dist_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Computes great-circle distance in km using Haversine formula."""
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) ** 2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


class MockIncident:
    def __init__(self, inc_id: int, lat: float, lng: float, created_at: datetime, landmark: str = "", active: bool = True):
        self.id = inc_id
        self.latitude = lat
        self.longitude = lng
        self.landmark_desc = landmark
        self.create_date = created_at
        self.active = active
        self.request_ids = []
        self.request_count = 0
        self.total_headcount = 0
        self.highest_triage_score = 0

    def add_request(self, req):
        self.request_ids.append(req)
        self._recalculate()

    def _recalculate(self):
        n = len(self.request_ids)
        self.request_count = n
        if n > 0:
            self.latitude = sum(r.latitude for r in self.request_ids) / n
            self.longitude = sum(r.longitude for r in self.request_ids) / n
            self.total_headcount = sum(r.household_size for r in self.request_ids)
            self.highest_triage_score = max(r.triage_score for r in self.request_ids)


class MockRequest:
    def __init__(self, req_id: int, lat: float, lng: float, created_at: datetime, household_size: int = 1, triage_score: int = 50, landmark: str = ""):
        self.id = req_id
        self.latitude = lat
        self.longitude = lng
        self.create_date = created_at
        self.household_size = household_size
        self.triage_score = triage_score
        self.landmark_desc = landmark
        self.incident_id = None


class IncidentClusterEngine:
    """
    Spatiotemporal Clustering Engine implementing Algorithm 1 from Specification:
    - Threshold: Distance <= 150m (0.15km) and Time <= 3 hours (10,800s)
    - Auto-groups into closest active incident or instantiates a new one
    - Recalculates centroid dynamically
    """
    def __init__(self):
        self.incidents = []
        self.next_inc_id = 1

    def cluster_request(self, req: MockRequest) -> MockIncident:
        t_cutoff = req.create_date - timedelta(hours=3)
        candidate_incidents = [
            inc for inc in self.incidents
            if inc.active and inc.create_date >= t_cutoff
        ]

        matched_incident = None
        min_distance = float('inf')

        for inc in candidate_incidents:
            dist_km = haversine_dist_km(req.latitude, req.longitude, inc.latitude, inc.longitude)
            if dist_km <= 0.15 and dist_km < min_distance:
                min_distance = dist_km
                matched_incident = inc

        if matched_incident is not None:
            req.incident_id = matched_incident.id
            matched_incident.add_request(req)
            return matched_incident
        else:
            new_inc = MockIncident(
                inc_id=self.next_inc_id,
                lat=req.latitude,
                lng=req.longitude,
                created_at=req.create_date,
                landmark=req.landmark_desc or "Clustered Emergency Zone",
                active=True
            )
            self.next_inc_id += 1
            new_inc.add_request(req)
            req.incident_id = new_inc.id
            self.incidents.append(new_inc)
            return new_inc


def test_co_located_requests_cluster_within_150m_and_3h():
    """
    R3.S1: Verify that requests within 150m and within 3 hours are auto-grouped into the same incident.
    """
    engine = IncidentClusterEngine()
    now = datetime(2026, 8, 28, 14, 0, 0, tzinfo=timezone.utc)

    # Request 1: Base origin in Algiers Center
    # Lat: 36.7538000, Lng: 3.0588000
    r1 = MockRequest(req_id=1, lat=36.7538, lng=3.0588, created_at=now, household_size=3, triage_score=60)
    inc1 = engine.cluster_request(r1)

    assert inc1.id == 1
    assert inc1.request_count == 1
    assert inc1.total_headcount == 3
    assert inc1.highest_triage_score == 60

    # Request 2: ~70 meters away (approx 0.0006 degrees lat offset), 15 mins later
    # 0.0006 deg lat ~ 66.7 meters
    r2 = MockRequest(req_id=2, lat=36.7544, lng=3.0588, created_at=now + timedelta(minutes=15), household_size=4, triage_score=85)
    inc2 = engine.cluster_request(r2)

    assert inc2.id == 1, "r2 should join existing incident inc1 (< 150m and < 3h)"
    assert inc1.request_count == 2
    assert inc1.total_headcount == 7  # 3 + 4
    assert inc1.highest_triage_score == 85  # max(60, 85)

    # Centroid should be updated to mean: (36.7538 + 36.7544)/2 = 36.7541
    assert abs(inc1.latitude - 36.7541) < 1e-5
    assert abs(inc1.longitude - 3.0588) < 1e-5


def test_spatial_distance_exceeding_150m_creates_separate_incident():
    """
    R3.S2: Verify that requests > 150m away create a new distinct incident even if concurrent.
    """
    engine = IncidentClusterEngine()
    now = datetime(2026, 8, 28, 14, 0, 0, tzinfo=timezone.utc)

    # Request 1: Algiers Center
    r1 = MockRequest(req_id=1, lat=36.7538, lng=3.0588, created_at=now, household_size=2, triage_score=50)
    inc1 = engine.cluster_request(r1)

    # Request 2: ~500 meters away (0.0045 deg lat ~ 500m)
    r2 = MockRequest(req_id=2, lat=36.7583, lng=3.0588, created_at=now + timedelta(minutes=5), household_size=5, triage_score=90)
    inc2 = engine.cluster_request(r2)

    dist = haversine_dist_km(r1.latitude, r1.longitude, r2.latitude, r2.longitude)
    assert dist > 0.15, f"Test distance must be > 0.15 km, got {dist:.3f} km"
    assert inc2.id != inc1.id, "r2 must create a separate incident because distance > 150m"
    assert len(engine.incidents) == 2


def test_temporal_window_exceeding_3_hours_creates_separate_incident():
    """
    R3.S3: Verify that requests within 150m but > 3 hours later create a separate incident.
    """
    engine = IncidentClusterEngine()
    t0 = datetime(2026, 8, 28, 10, 0, 0, tzinfo=timezone.utc)

    # Request 1 at 10:00 UTC
    r1 = MockRequest(req_id=1, lat=36.7538, lng=3.0588, created_at=t0, household_size=2, triage_score=40)
    inc1 = engine.cluster_request(r1)

    # Request 2 at 13:30 UTC (3.5 hours later), exact same coordinate
    t1 = t0 + timedelta(hours=3, minutes=30)
    r2 = MockRequest(req_id=2, lat=36.7538, lng=3.0588, created_at=t1, household_size=3, triage_score=70)
    inc2 = engine.cluster_request(r2)

    assert inc2.id != inc1.id, "r2 must create a separate incident because time delta (3.5h) > 3.0h cutoff"
    assert len(engine.incidents) == 2


def test_dynamic_centroid_recalculation_across_multiple_members():
    """
    R3.S4: Verify arithmetic mean centroid calculation across 4 grouped requests.
    """
    engine = IncidentClusterEngine()
    now = datetime(2026, 8, 28, 14, 0, 0, tzinfo=timezone.utc)

    coords = [
        (36.7500, 3.0500, 2, 30),
        (36.7505, 3.0502, 1, 50),
        (36.7498, 3.0499, 4, 95),
        (36.7502, 3.0501, 3, 70),
    ]

    for idx, (lat, lng, hc, score) in enumerate(coords, 1):
        req = MockRequest(req_id=idx, lat=lat, lng=lng, created_at=now + timedelta(minutes=idx * 2), household_size=hc, triage_score=score)
        inc = engine.cluster_request(req)
        assert inc.id == 1, f"Request {idx} failed to cluster"

    inc = engine.incidents[0]
    assert inc.request_count == 4
    assert inc.total_headcount == 10  # 2 + 1 + 4 + 3
    assert inc.highest_triage_score == 95

    expected_lat = sum(c[0] for c in coords) / 4.0
    expected_lng = sum(c[1] for c in coords) / 4.0
    assert abs(inc.latitude - expected_lat) < 1e-6
    assert abs(inc.longitude - expected_lng) < 1e-6


def test_inactive_incident_is_not_clustered():
    """
    R3.S5: Verify that closed / inactive incidents (active=False) are ignored during clustering.
    """
    engine = IncidentClusterEngine()
    now = datetime(2026, 8, 28, 14, 0, 0, tzinfo=timezone.utc)

    # Request 1 creates Incident 1
    r1 = MockRequest(req_id=1, lat=36.7538, lng=3.0588, created_at=now)
    inc1 = engine.cluster_request(r1)

    # Deactivate Incident 1 (e.g. disaster resolved / contained)
    inc1.active = False

    # Request 2 arrives 10 minutes later at exact same location
    r2 = MockRequest(req_id=2, lat=36.7538, lng=3.0588, created_at=now + timedelta(minutes=10))
    inc2 = engine.cluster_request(r2)

    assert inc2.id != inc1.id, "Inactive incident must not accept new requests"
    assert inc2.id == 2
    assert inc2.active is True
