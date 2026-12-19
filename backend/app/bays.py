"""Opt-in grid consensus. Independent of confirmed counts and inventory."""
from datetime import timedelta
from math import hypot

from fastapi import HTTPException
from sqlalchemy import select

from . import live
from .db import ExternalCache, Consent
from .domain import parse_time


def boundary(db, zone_id):
    city = live.get_cached(db, live.CITY_KEY, 7*86400)
    for zone in (city or {}).get("items", []):
        if zone["id"] != zone_id or zone.get("access") not in (
                "yes", "public", "customers", "Not independently verified"):
            continue
        geom = zone.get("geometry")
        if geom and geom.get("type") == "Polygon" and len(geom["coordinates"]) == 1:
            return geom["coordinates"][0]
    return []


def inside(ring, x, y):
    # One grid unit is approximately one metre in Nagpur. Reject the boundary strip.
    if len(ring) < 4 or ring[0] != ring[-1]:
        return False
    odd = False
    for (lon, lat), (end_lon, end_lat) in zip(ring, ring[1:]):
        a, b = lon*100000-x, lat*100000-y
        dx, dy = (end_lon-lon)*100000, (end_lat-lat)*100000
        t = min(1, max(0, -(a*dx+b*dy)/(dx*dx+dy*dy or 1)))
        if hypot(a+t*dx, b+t*dy) < 1.5:
            return False
        if (b > 0) != (b+dy > 0) and a-b*dx/dy > 0:
            odd = not odd
    return odd


def submit(db, user_id, body, at):
    permission = db.scalar(select(Consent).where(Consent.user_id == user_id).with_for_update())
    if not permission or not permission.granted:
        raise HTTPException(403, "Movement consent required")
    key = "bayvote:" + user_id
    previous = db.get(ExternalCache, key)
    stamp = at.isoformat()
    cutoff = (at-timedelta(hours=24)).isoformat()
    if body.state == "left":
        if (not previous or previous.fetched_at <= cutoff or previous.payload["zone"] != body.zone_id
                or previous.payload["state"] != "parked"):
            raise HTTPException(409, "No matching recent stop")
        x, y = previous.payload["x"], previous.payload["y"]
    else:
        x, y = body.x, body.y
        if x is None or y is None or not (7890000 <= x <= 7930000 and 2100000 <= y <= 2130000):
            raise HTTPException(422, "Missing or invalid grid cell")
        if (previous and previous.payload["state"] == "parked" and
                previous.fetched_at > (at-timedelta(minutes=10)).isoformat()):
            return {"accepted": False}
    if not inside(boundary(db, body.zone_id), x, y):
        raise HTTPException(422, "Outside a supported parking boundary")
    cell = f"{body.zone_id}:{x}:{y}"
    data = dict(zone=body.zone_id, x=x, y=y, state=body.state, cell=cell, event=stamp)
    # A departure cannot renew a driver's original consented observation.
    acquired = previous.fetched_at if body.state == "left" else stamp
    db.merge(ExternalCache(key=key, fetched_at=acquired, payload=data))
    db.flush()
    if body.state == "parked":
        votes = db.scalars(select(ExternalCache).where(
            ExternalCache.key.like("bayvote:%"), ExternalCache.fetched_at > cutoff,
            ExternalCache.fetched_at <= stamp))
        if sum(row.payload["cell"] == cell for row in votes) >= 5:
            db.merge(ExternalCache(key="baygrid:"+cell, fetched_at=stamp,
                                   payload=dict(x=x, y=y, cell=cell)))
    db.commit()
    return {"accepted": True}


def learned(db, zone_id, at):
    if not zone_id.startswith("osm-way-") or not zone_id[8:].isdigit():
        return []
    ring = boundary(db, zone_id)
    if not ring:
        return []
    rows = db.scalars(select(ExternalCache).where(
        ExternalCache.key.startswith("baygrid:"+zone_id+":"),
        ExternalCache.fetched_at > (at-timedelta(days=30)).isoformat()))
    cells = {(r.payload["x"], r.payload["y"]): r.payload["cell"] for r in rows}
    if not cells:
        return []
    updates = {}
    for row in db.scalars(select(ExternalCache).where(
            ExternalCache.key.like("bayvote:%"),
            ExternalCache.fetched_at > (at-timedelta(hours=24)).isoformat())):
        event = row.payload
        if event["zone"] != zone_id:
            continue
        when = parse_time(event["event"])
        if at-timedelta(seconds=120) < when <= at:
            updates.setdefault(event["cell"], []).append((when, event["state"]))
    result = []
    for (x, y), cell in cells.items():
        # Neighbouring cells could be drift from the same stop. Suppress both.
        if any((x+i, y+j) in cells for i in (-1, 0, 1) for j in (-1, 0, 1) if i or j):
            continue
        if not inside(ring, x, y):
            continue
        events = updates.get(cell, [])
        states = {state for _, state in events}
        state = states.pop() if len(states) == 1 else "unknown"
        until = (max(events)[0]+timedelta(seconds=120)).isoformat() if events else None
        result.append(dict(lat=y/100000, lon=x/100000, state=state, until=until))
    return result
