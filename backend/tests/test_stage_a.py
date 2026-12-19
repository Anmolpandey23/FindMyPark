"""All inventory here is isolated synthetic test evidence, never live deployment data."""

import csv
import io
import json
from datetime import datetime, timedelta
from sqlalchemy import select
import pytest
from app.db import Authorization, ZoneProfile, InventoryChange, now
from app.inventory_policy import open_at
from test_safety import register, inventory, recommendations


def record(**changes):
    value = {
        "zone": {
            "name": "TEST private fixture",
            "lat": 21.14,
            "lon": 79.08,
            "mode": "live",
            "vehicles": ["car"],
            "legal_status": "approved",
            "source": "TEST authority evidence",
            "verified_at": (now() - timedelta(days=1)).isoformat(),
            "valid_until": (now() + timedelta(days=1)).isoformat(),
            "capacity": None,
            "capacity_source": None,
        },
        "evidence_reference": "TEST document 123",
        "evidence_notes": "Synthetic software test only",
        "external_id": "TEST-1",
        "access": "public",
        "hours": {"kind": "always_open", "timezone": "Asia/Kolkata"},
        "terms": None,
    }
    value.update(changes)
    return value


def create(client, body=None):
    register(client, administrator=True)
    response = client.post("/api/v1/admin/inventory", json=body or record())
    assert response.status_code == 201, response.text
    return response.json()


def test_inventory_crud_revision_history_archive_restore(client):
    created = create(client)
    assert recommendations(client)[0]["id"] == created["id"]
    assert client.get("/api/v1/admin/inventory").json()["total"] == 1
    update = {k: v for k, v in created.items() if k not in ["id", "deleted"]}
    update["zone"]["name"] = "TEST changed name"
    saved = client.put("/api/v1/admin/inventory/" + created["id"], json=update)
    assert saved.status_code == 200 and saved.json()["revision"] == 2
    assert client.put("/api/v1/admin/inventory/" + created["id"], json=update).status_code == 409
    assert client.delete("/api/v1/admin/inventory/" + created["id"] + "?revision=1").status_code == 409
    assert client.delete("/api/v1/admin/inventory/" + created["id"] + "?revision=2").status_code == 200
    assert recommendations(client) == []
    archived = client.get("/api/v1/admin/inventory/" + created["id"]).json()
    assert archived["deleted"] is True
    restore = {k: v for k, v in archived.items() if k not in ["id", "deleted"]}
    assert client.put("/api/v1/admin/inventory/" + created["id"], json=restore).status_code == 200
    assert len(recommendations(client)) == 1
    changes = client.get("/api/v1/admin/inventory/" + created["id"] + "/history").json()["items"]
    assert len(changes) == 4 and {c["action"] for c in changes} == {"create", "update", "archive"}
    with client.factory() as db:
        assert db.scalar(select(InventoryChange)).snapshot.get("after")


@pytest.mark.parametrize(
    "endpoint,method",
    [
        ("/api/v1/admin/inventory", "get"),
        ("/api/v1/admin/inventory", "post"),
        ("/api/v1/admin/inventory/import", "post"),
        ("/api/v1/admin/inventory/template", "get"),
    ],
)
def test_inventory_requires_admin(client, endpoint, method):
    register(client)
    kwargs = {"json": record() if endpoint.endswith("inventory") else {"format": "csv", "content": "x"}} if method == "post" else {}
    assert getattr(client, method)(endpoint, **kwargs).status_code == 403


@pytest.mark.parametrize("status", ["unverified", "prohibited", "suspended"])
def test_admin_status_is_mandatory_recommendation_gate(client, status):
    body = record()
    body["zone"]["legal_status"] = status
    create(client, body)
    assert recommendations(client) == []


def test_missing_hours_and_customer_confirmation_fail_closed(client):
    created = create(client, record(hours={"kind": "unknown", "timezone": "Asia/Kolkata"}))
    assert recommendations(client) == []
    body = {k: v for k, v in created.items() if k not in ["id", "deleted"]}
    body["access"] = "customer_only"
    body["hours"] = {"kind": "always_open", "timezone": "Asia/Kolkata"}
    assert client.put("/api/v1/admin/inventory/" + created["id"], json=body).status_code == 200
    assert recommendations(client) == []
    response = client.post("/api/v1/recommendations", json={"lat": 21.14, "lon": 79.08, "customer": True})
    assert response.json()["total"] == 1


def test_weekday_overnight_exception_timezone_and_boundary():
    hours = {"kind": "scheduled", "timezone": "Asia/Kolkata", "weekly": {"0": [{"start": "22:00", "end": "02:00"}]}, "exceptions": {}}
    assert open_at(hours, datetime.fromisoformat("2026-12-14T23:00:00+05:30")) is True
    assert open_at(hours, datetime.fromisoformat("2026-12-15T01:59:00+05:30")) is True
    assert open_at(hours, datetime.fromisoformat("2026-12-15T02:00:00+05:30")) is False
    assert open_at(hours, datetime.fromisoformat("2026-12-14T18:00:00+00:00")) is True
    hours["exceptions"] = {"2026-12-15": []}
    assert open_at(hours, datetime.fromisoformat("2026-12-15T01:00:00+05:30")) is False
    assert open_at({"kind": "unknown"}, now()) is None


def test_closed_schedule_expiry_vehicle_price_and_missing_availability(client):
    created = create(client)
    assert client.post("/api/v1/recommendations", json={"lat": 21.14, "lon": 79.08, "price": "free"}).json()["items"] == []
    assert client.post("/api/v1/recommendations", json={"lat": 21.14, "lon": 79.08, "availability": "likely_available"}).json()["items"] == []
    assert client.post("/api/v1/recommendations", json={"lat": 21.14, "lon": 79.08, "vehicle": "two_wheeler"}).json()["items"] == []
    with client.factory() as db:
        profile = db.get(ZoneProfile, created["id"])
        profile.data = {**profile.data, "hours": {"kind": "scheduled", "timezone": "Asia/Kolkata", "weekly": {}, "exceptions": {}}}
        db.commit()
    assert recommendations(client) == []
    with client.factory() as db:
        profile = db.get(ZoneProfile, created["id"])
        profile.data = {**profile.data, "hours": {"kind": "always_open"}}
        auth = db.scalar(select(Authorization).where(Authorization.zone_id == created["id"]))
        auth.valid_until = (now() - timedelta(hours=1)).isoformat()
        db.commit()
    assert recommendations(client) == []


def test_legacy_approval_without_reviewed_rules_is_not_eligible(client):
    zone_id = inventory(client)
    with client.factory() as db:
        db.delete(db.get(ZoneProfile, zone_id))
        db.commit()
    assert recommendations(client) == []


def geo(records):
    features = []
    for body in records:
        body = json.loads(json.dumps(body))
        zone = body.pop("zone")
        coords = [zone.pop("lon"), zone.pop("lat")]
        body["zone"] = {**zone, "lat": coords[1], "lon": coords[0]}
        features.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": coords}, "properties": body})
    return json.dumps({"type": "FeatureCollection", "features": features})


def test_geojson_preview_atomic_commit_and_duplicate_errors(client):
    register(client, administrator=True)
    content = geo([record()])
    preview = client.post("/api/v1/admin/inventory/import", json={"format": "geojson", "content": content}).json()
    assert preview["valid_count"] == 1 and preview["committed"] is False
    assert recommendations(client) == []
    committed = client.post("/api/v1/admin/inventory/import", json={"format": "geojson", "content": content, "commit": True}).json()
    assert committed["committed"] is True
    repeat = client.post("/api/v1/admin/inventory/import", json={"format": "geojson", "content": content, "commit": True}).json()
    assert repeat["committed"] is False and repeat["errors"][0]["row"] == 1
    assert len(recommendations(client)) == 1


def test_csv_validates_rows_and_never_partially_commits(client):
    register(client, administrator=True)
    body = record()
    row = {**body.pop("zone"), **body}
    row["vehicles"] = "car"
    row["hours_json"] = json.dumps(row.pop("hours"))
    row.pop("terms")
    row.pop("mode")
    row["capacity"] = ""
    row["capacity_source"] = ""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(row))
    writer.writeheader()
    writer.writerow(row)
    writer.writerow({**row, "name": "TEST invalid second row", "lat": "not-a-coordinate", "external_id": "OTHER"})
    result = client.post("/api/v1/admin/inventory/import", json={"format": "csv", "content": buffer.getvalue(), "commit": True}).json()
    assert result["committed"] is False and result["valid_count"] == 1 and result["errors"][0]["row"] == 2
    assert recommendations(client) == []
    for malformed in ["{}", '{"type":"FeatureCollection","features":[{"type":"Feature","geometry":{"type":"Polygon"},"properties":{}}]}']:
        assert client.post("/api/v1/admin/inventory/import", json={"format": "geojson", "content": malformed}).status_code == 422


def test_route_filter_outage_never_fabricates_walk_distance(client, monkeypatch):
    from app import live

    create(client)

    async def failure(*args):
        import httpx

        raise httpx.ConnectError("SIMULATED outage")

    monkeypatch.setattr(live, "public_route", failure)
    response = client.post("/api/v1/recommendations", json={"lat": 21.14, "lon": 79.08, "walking_limit_m": 500}).json()
    assert response["items"] == [] and response["total"] == 0 and response["route_failures"] == 1


def test_arrival_and_departure_reports_do_not_create_vacancies(client):
    zone_id = inventory(client)
    assert client.post(f"/api/v1/parking-zones/{zone_id}/arrivals", json={"outcome": "parked"}).status_code == 401
    register(client)
    for outcome in ["arrived", "parked", "left", "full", "inaccessible"]:
        response = client.post(f"/api/v1/parking-zones/{zone_id}/arrivals", json={"outcome": outcome})
        assert response.status_code == 201 and response.json()["occupancy_changed"] is False
    repeat = client.post(f"/api/v1/parking-zones/{zone_id}/arrivals", json={"outcome": "parked"}).json()
    assert repeat.get("duplicate") is not True
    duplicate = client.post(f"/api/v1/parking-zones/{zone_id}/arrivals", json={"outcome": "parked"}).json()
    assert duplicate["duplicate"] is True
    signals = client.get(f"/api/v1/parking-zones/{zone_id}/community-signals").json()
    assert signals["counts"] is None and signals["availability"] == "Unknown"
    assert client.get(f"/api/v1/occupancy/{zone_id}").json()["state"] == "Unknown"


def test_streamed_body_limit_without_content_length(client):
    def chunks():
        yield b'{"query":"'
        yield b"x" * 70000
        yield b'"}'

    assert client.post("/api/v1/geo/search", content=chunks(), headers={"Content-Type": "application/json"}).status_code == 413


def test_source_registry_is_not_authorized_inventory(client):
    body = client.get("/api/v1/sources").json()
    assert body["items"]
    assert all(s["review_status"] == "not_currently_authorized_inventory" for s in body["items"])
    assert recommendations(client) == []
    assert client.post("/api/v1/sources/unknown/check").status_code == 401


def test_departure_requires_own_parking_report(client):
    zone_id = inventory(client)
    register(client)
    assert client.post(f"/api/v1/parking-zones/{zone_id}/arrivals", json={"outcome": "left"}).status_code == 409
    client.post(f"/api/v1/parking-zones/{zone_id}/arrivals", json={"outcome": "parked"})
    assert len(client.get("/api/v1/parking-session").json()["items"]) == 1
    client.post(f"/api/v1/parking-zones/{zone_id}/arrivals", json={"outcome": "left"})
    assert client.get("/api/v1/parking-session").json()["items"] == []


def test_consented_geofence_arrival_and_exit_remain_uncertain(client):
    from uuid import uuid4

    zone_id = inventory(client)
    register(client)
    start = now() - timedelta(minutes=4)

    def point(second, lat=21.14, accuracy=10):
        return {
            "id": str(uuid4()),
            "zone_id": zone_id,
            "timestamp": (start + timedelta(seconds=second)).isoformat(),
            "lat": lat,
            "lon": 79.08,
            "accuracy": accuracy,
        }

    assert client.post("/api/v1/mobility/events", json=point(0)).status_code == 403
    client.post("/api/v1/mobility/consent", json={"granted": True})
    for second in [0, 60, 120, 180]:
        response = client.post("/api/v1/mobility/events", json=point(second))
        assert response.status_code == 201 and response.json()["occupancy_changed"] is False
    assert "possible_parking_arrival_unconfirmed" in response.json()["classification"]
    departed = client.post("/api/v1/mobility/events", json=point(240, 21.142)).json()
    assert "possible_geofence_departure_unconfirmed" in departed["classification"]
    assert client.get(f"/api/v1/occupancy/{zone_id}").json()["state"] == "Unknown"
    client.post("/api/v1/mobility/consent", json={"granted": False})
    assert client.post("/api/v1/mobility/events", json=point(240)).status_code == 403
    from app.db import MobilityEvidence

    with client.factory() as db:
        assert db.scalar(select(MobilityEvidence)) is None


def test_scheduled_retention_sweeps_inactive_data(client, monkeypatch):
    from app import main
    from app.db import Mobility, MobilityEvidence, Session, User, Arrival
    from uuid import uuid4

    zone_id = inventory(client)
    register(client)
    with client.factory() as db:
        user = db.scalar(select(User))
        expired = Mobility(
            id=str(uuid4()),
            user_id=user.id,
            timestamp=(now() - timedelta(hours=25)).isoformat(),
            lat=21.14,
            lon=79.08,
            accuracy=10,
            classification="TEST expired",
        )
        db.add(expired)
        db.flush()
        db.add(MobilityEvidence(event_id=expired.id, zone_id=zone_id, evidence={"classification": "TEST"}))
        db.add(Arrival(user_id=user.id, zone_id=zone_id, timestamp=(now() - timedelta(days=31)).isoformat(), outcome="parked"))
        db.add(Session(token_hash="TEST-EXPIRED", user_id=user.id, expires=0))
        db.commit()
    monkeypatch.setattr(main, "SessionLocal", client.factory)
    main.retention_sweep()
    with client.factory() as db:
        assert db.scalar(select(Mobility)) is None and db.scalar(select(MobilityEvidence)) is None
        assert db.scalar(select(Arrival)) is None and db.get(Session, "TEST-EXPIRED") is None


def test_valid_route_distances_are_used_for_walking_filter(client, monkeypatch):
    from app import live

    create(client)

    async def route(*args):
        return {"status": "available", "route": {"distance": 400, "duration": 300}}

    monkeypatch.setattr(live, "public_route", route)
    result = client.post("/api/v1/recommendations", json={"lat": 21.14, "lon": 79.08, "walking_limit_m": 500, "sort": "route_convenience"}).json()
    assert result["total"] == len(result["items"]) == 1
    assert result["items"][0]["walking_distance_m"] == 400
    assert result["items"][0]["driving_duration_s"] == 300
    assert client.post("/api/v1/recommendations", json={"lat": 21.14, "lon": 79.08, "walking_limit_m": 300}).json()["total"] == 0


def test_community_parking_session_is_not_promoted_to_authoritative_inventory(client):
    from app.db import ExternalCache, now

    with client.factory() as db:
        db.add(
            ExternalCache(
                key="osm-map:TEST",
                fetched_at=now().isoformat(),
                payload={
                    "items": [{"id": "osm-way-123", "name": "TEST community place", "lat": 21.14, "lon": 79.08, "source": "OpenStreetMap", "license": "ODbL"}]
                },
            )
        )
        db.commit()
    register(client)
    assert client.post("/api/v1/parking-zones/osm-way-DOESNOTEXIST/arrivals", json={"outcome": "parked"}).status_code == 404
    result = client.post("/api/v1/parking-zones/osm-way-123/arrivals", json={"outcome": "parked"}).json()
    assert result["occupancy_changed"] is False
    assert client.get("/api/v1/parking-session").json()["items"][0]["zone_id"] == "osm-way-123"
    assert recommendations(client) == []
    assert client.post("/api/v1/parking-zones/osm-way-123/arrivals", json={"outcome": "left"}).status_code == 201
    assert client.get("/api/v1/parking-session").json()["items"] == []
