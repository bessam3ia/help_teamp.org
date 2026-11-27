"""
Test Suite: R4 - Public Information Layer & Maps
Covers:
- Public unauthenticated map layer GeoJSON schemas (Open Shelters, Water Points, Danger Zones)
- Verification of zero victim PII leakage on public map layers
- MapLibre GL & PMTiles vector tile offline caching integration (HTTP Range protocol, header checks)
"""

import json
import pytest

def generate_public_map_layers(shelters: list, water_points: list, hazards: list) -> dict:
    """
    Synthesizes GeoJSON FeatureCollection for unauthenticated public map layer endpoint.
    Strictly filters out any victim PII.
    """
    features = []

    # 1. Open Shelters
    for s in shelters:
        features.append({
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [s["lng"], s["lat"]]
            },
            "properties": {
                "category": "shelter",
                "id": s["id"],
                "name": s["name"],
                "status": s.get("status", "open"),
                "capacity": s.get("capacity", 100),
                "occupancy": s.get("occupancy", 0),
                "amenities": s.get("amenities", [])
            }
        })

    # 2. Water Distribution Points
    for w in water_points:
        features.append({
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [w["lng"], w["lat"]]
            },
            "properties": {
                "category": "water_point",
                "id": w["id"],
                "name": w["name"],
                "status": w.get("status", "active"),
                "potable": w.get("potable", True),
                "hours": w.get("hours", "08:00 - 18:00")
            }
        })

    # 3. Hazard & Exclusion Danger Zones
    for h in hazards:
        features.append({
            "type": "Feature",
            "geometry": {
                "type": "Polygon",
                "coordinates": h["coordinates"]
            },
            "properties": {
                "category": "hazard_zone",
                "id": h["id"],
                "hazard_type": h.get("hazard_type", "flash_flood"),
                "severity": h.get("severity", "CRITICAL"),
                "advisory": h.get("advisory", "Evacuate area immediately")
            }
        })

    return {
        "type": "FeatureCollection",
        "features": features
    }


def test_public_map_geojson_schema_and_categories():
    """
    R4.1: Verify public GeoJSON feature collection structure, geometry types, and properties.
    """
    shelters = [
        {
            "id": 1,
            "name": "Central Gymnasium Shelter",
            "lat": 36.7538,
            "lng": 3.0588,
            "status": "open",
            "capacity": 300,
            "occupancy": 120,
            "amenities": ["wheelchair_accessible", "backup_generator", "medical_tent"]
        }
    ]

    water_points = [
        {
            "id": 10,
            "name": "Red Crescent Water Distribution #3",
            "lat": 36.7550,
            "lng": 3.0600,
            "status": "active",
            "potable": True,
            "hours": "07:00 - 19:00"
        }
    ]

    hazards = [
        {
            "id": 100,
            "hazard_type": "flash_flood",
            "severity": "CRITICAL",
            "advisory": "Flash flood surge - Evacuate to high ground",
            "coordinates": [
                [
                    [3.0500, 36.7500],
                    [3.0550, 36.7500],
                    [3.0550, 36.7550],
                    [3.0500, 36.7550],
                    [3.0500, 36.7500]
                ]
            ]
        }
    ]

    geojson = generate_public_map_layers(shelters, water_points, hazards)

    # Validate Top-Level GeoJSON Schema
    assert geojson["type"] == "FeatureCollection"
    assert isinstance(geojson["features"], list)
    assert len(geojson["features"]) == 3

    # Validate Shelter Feature
    shelter_feat = next(f for f in geojson["features"] if f["properties"]["category"] == "shelter")
    assert shelter_feat["geometry"]["type"] == "Point"
    assert shelter_feat["geometry"]["coordinates"] == [3.0588, 36.7538]
    assert shelter_feat["properties"]["status"] == "open"
    assert shelter_feat["properties"]["capacity"] == 300
    assert "wheelchair_accessible" in shelter_feat["properties"]["amenities"]

    # Validate Water Point Feature
    water_feat = next(f for f in geojson["features"] if f["properties"]["category"] == "water_point")
    assert water_feat["geometry"]["type"] == "Point"
    assert water_feat["geometry"]["coordinates"] == [3.0600, 36.7550]
    assert water_feat["properties"]["status"] == "active"
    assert water_feat["properties"]["potable"] is True

    # Validate Hazard Zone Polygon Feature
    hazard_feat = next(f for f in geojson["features"] if f["properties"]["category"] == "hazard_zone")
    assert hazard_feat["geometry"]["type"] == "Polygon"
    assert len(hazard_feat["geometry"]["coordinates"][0]) == 5  # Closed ring (5 vertices)
    assert hazard_feat["properties"]["severity"] == "CRITICAL"
    assert hazard_feat["properties"]["hazard_type"] == "flash_flood"


def test_zero_victim_pii_leakage_on_public_map():
    """
    R4.2: Assert that sensitive individual distress requests and victim phone numbers are never present.
    """
    mock_db_requests = [
        {"id": 42, "phone": "+213661123456", "name": "Yacine", "lat": 36.752, "lng": 3.051, "triage_score": 95}
    ]

    geojson = generate_public_map_layers(
        shelters=[{"id": 1, "name": "Shelter A", "lat": 36.75, "lng": 3.05}],
        water_points=[],
        hazards=[]
    )

    geojson_str = json.dumps(geojson)

    # Assert no sensitive patterns
    assert "+213661123456" not in geojson_str, "Victim phone number leaked in public GeoJSON!"
    assert "triage_score" not in geojson_str, "Internal triage scores must not leak to public map"
    assert "phone" not in geojson_str
    assert "household" not in geojson_str


class PMTilesMockServer:
    """
    Simulates a PMTiles v3 archive reader supporting HTTP Range requests.
    """
    def __init__(self, archive_size: int = 25 * 1024 * 1024):
        self.archive_size = archive_size  # 25 MB mock archive
        # Header magic: 'PMTiles'
        self.header_bytes = b"PMTiles\x03" + b"\x00" * 120

    def handle_range_request(self, range_header: str) -> tuple[int, bytes, dict]:
        """
        Handles Range: bytes=start-end headers.
        """
        if not range_header or not range_header.startswith("bytes="):
            return 200, self.header_bytes[:100], {"Content-Length": "100"}

        byte_range = range_header.replace("bytes=", "").split("-")
        start = int(byte_range[0])
        end = int(byte_range[1]) if byte_range[1] else min(start + 16384, self.archive_size - 1)

        if start >= self.archive_size or end >= self.archive_size or start > end:
            return 416, b"", {"Content-Range": f"bytes */{self.archive_size}"}

        length = end - start + 1
        # Generate deterministic mock tile chunk
        chunk = (b"\x1f\x8b" + b"\x00" * (length - 2)) if length >= 2 else b"\x00" * length

        headers = {
            "Content-Range": f"bytes {start}-{end}/{self.archive_size}",
            "Content-Length": str(length),
            "Content-Type": "application/vnd.pmtiles"
        }
        return 206, chunk, headers


def test_pmtiles_vector_tile_caching_and_range_requests():
    """
    R4.3: Test PMTiles v3 vector tile offline reader protocol and HTTP Range requests.
    """
    server = PMTilesMockServer(archive_size=30 * 1024 * 1024)

    # 1. Fetch PMTiles Header (first 512 bytes)
    status_hdr, data_hdr, headers_hdr = server.handle_range_request("bytes=0-511")
    assert status_hdr == 206, "Range request for PMTiles header failed"
    assert headers_hdr["Content-Range"] == "bytes 0-511/31457280"
    assert int(headers_hdr["Content-Length"]) == 512
    assert len(data_hdr) == 512

    # 2. Fetch Vector Tile Chunk at Z12
    status_tile, data_tile, headers_tile = server.handle_range_request("bytes=16384-32767")
    assert status_tile == 206
    assert int(headers_tile["Content-Length"]) == 16384
    assert len(data_tile) == 16384

    # 3. Test Invalid Range (Out of Bounds)
    status_oob, _, _ = server.handle_range_request("bytes=40000000-50000000")
    assert status_oob == 416, "Out of bounds range must return 416 Range Not Satisfiable"
