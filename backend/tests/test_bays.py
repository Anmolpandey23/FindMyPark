from datetime import timedelta

from app.bays import learned, inside
from app.db import ExternalCache, now, Observation
from app.live import CITY_KEY, cache
from app.main import prune
from test_safety import register

ZID = "osm-way-45"
POST = "/api/v1/mobility/bays"
GET = "/api/v1/parking-zones/"+ZID+"/bays"
CELL = dict(zone_id=ZID, state="parked", x=7908000, y=2114000)
RING = [[79.079, 21.139], [79.081, 21.139], [79.081, 21.141], [79.079, 21.141], [79.079, 21.139]]


def site(client, access="yes"):
    with client.factory() as db:
        cache(db, CITY_KEY, dict(items=[dict(id=ZID, access=access,
              geometry=dict(type="Polygon", coordinates=[RING]))]))


def test_bay_scope(client):
    assert inside(RING, CELL["x"], CELL["y"])
    assert not inside(RING, 7908099, CELL["y"])
    assert not inside(RING[:-1], CELL["x"], CELL["y"])
    assert client.post(POST, json=CELL).status_code == 401
    register(client)
    assert client.post(POST, json=CELL).status_code == 403
    client.post("/api/v1/mobility/consent", json={"granted": True})
    site(client, "Private / restricted according to OSM")
    assert client.post(POST, json=CELL).status_code == 422
    site(client)
    assert client.post(POST, json={**CELL, "x": 7909000}).status_code == 422
    assert client.post(POST, json={**CELL, "state": "left"}).status_code == 409


def test_bay_consensus_and_expiry(client):
    site(client)
    for i in range(5):
        register(client, f"bay{i}@example.test")
        client.post("/api/v1/mobility/consent", json={"granted": True})
        assert client.get(GET).json()["items"] == []
        assert client.post(POST, json=CELL).json()["accepted"]
        assert not client.post(POST, json=CELL).json()["accepted"]
    item = client.get(GET).json()["items"][0]
    assert set(item) == {"lat", "lon", "state", "until"}
    assert item["state"] == "parked"
    assert client.post(POST, json=dict(zone_id=ZID, state="left")).is_success
    assert client.get(GET).json()["items"][0]["state"] == "unknown"
    with client.factory() as db:
        for row in db.query(ExternalCache).filter(ExternalCache.key.like("bayvote:%")):
            if row.payload["state"] == "parked":
                row.payload = {**row.payload, "event": (now()-timedelta(minutes=4)).isoformat()}
        db.commit()
        assert learned(db, ZID, now())[0]["state"] == "left"
        assert learned(db, ZID, now()+timedelta(minutes=3))[0]["state"] == "unknown"
        assert db.query(Observation).count() == 0
    client.post("/api/v1/mobility/consent", json={"granted": False})
    assert client.get(GET).json()["items"][0]["state"] == "unknown"
    with client.factory() as db:
        assert db.query(ExternalCache).filter(ExternalCache.key.like("bayvote:%")).count() == 4
        for prefix in ("bayvote:%", "baygrid:%"):
            db.query(ExternalCache).filter(ExternalCache.key.like(prefix)).update(
                {"fetched_at": (now()-timedelta(days=31)).isoformat()})
        prune(db)
        db.commit()
        assert db.query(ExternalCache).filter(ExternalCache.key.like("bay%")).count() == 0
    assert not client.get(GET).json()["items"]
