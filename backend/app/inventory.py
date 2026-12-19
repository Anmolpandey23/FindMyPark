"""Administrative inventory CRUD and all-or-nothing, preview-first structured imports."""

import csv
import io
import json
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import ValidationError
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from .db import Zone, Authorization, Capacity, ParkingTerms, ZoneProfile, InventoryChange, Audit, User, get_db, now
from .domain import distance_m
from .schemas import InventoryRecord, InventoryUpdate, ImportInput
from .security import admin

router = APIRouter(prefix="/api/v1/admin/inventory", tags=["Verified inventory"])


def record_payload(db, zone):
    auth = db.scalar(select(Authorization).where(Authorization.zone_id == zone.id))
    cap = db.get(Capacity, zone.id)
    terms = db.get(ParkingTerms, zone.id)
    profile = db.get(ZoneProfile, zone.id)
    return {
        "id": zone.id,
        "revision": profile.revision if profile else 0,
        "deleted": bool(profile and profile.data.get("deleted")),
        "zone": {
            "name": zone.name,
            "lat": zone.lat,
            "lon": zone.lon,
            "mode": zone.mode,
            "vehicles": zone.vehicles,
            "legal_status": auth.status if auth else "unverified",
            "source": auth.source if auth else "",
            "verified_at": auth.verified_at if auth else None,
            "valid_until": auth.valid_until if auth else None,
            "capacity": cap.spaces if cap else None,
            "capacity_source": cap.source if cap else None,
        },
        "evidence_reference": profile.data.get("evidence_reference", "") if profile else "",
        "evidence_notes": profile.data.get("evidence_notes", "") if profile else "",
        "external_id": profile.data.get("external_id") if profile else None,
        "access": profile.data.get("access", "unknown") if profile else "unknown",
        "hours": profile.data.get("hours", {"kind": "unknown", "timezone": "Asia/Kolkata", "weekly": {}, "exceptions": {}})
        if profile
        else {"kind": "unknown", "timezone": "Asia/Kolkata", "weekly": {}, "exceptions": {}},
        "terms": terms.terms if terms else None,
    }


def duplicates(db, body, exclude=None):
    for zone in db.scalars(select(Zone).where(Zone.mode == "live")):
        if zone.id == exclude:
            continue
        profile = db.get(ZoneProfile, zone.id)
        auth = db.scalar(select(Authorization).where(Authorization.zone_id == zone.id))
        same_id = bool(
            body.external_id
            and profile
            and profile.data.get("external_id") == body.external_id
            and auth
            and auth.source.casefold() == body.zone.source.casefold()
        )
        same_place = zone.name.casefold() == body.zone.name.casefold() and distance_m(zone.lat, zone.lon, body.zone.lat, body.zone.lon) <= 15
        if same_id or same_place:
            return zone.id
    return None


def save_record(db, body, actor, zone=None):
    before = record_payload(db, zone) if zone else None
    if zone:
        profile = db.get(ZoneProfile, zone.id)
        expected = body.revision
        if (
            not profile
            or db.execute(update(ZoneProfile).where(ZoneProfile.zone_id == zone.id, ZoneProfile.revision == expected).values(revision=expected + 1)).rowcount
            != 1
        ):
            raise HTTPException(409, "Inventory changed since it was loaded; reload before saving")
        db.refresh(profile)
        zone.name, zone.lat, zone.lon, zone.vehicles = body.zone.name, body.zone.lat, body.zone.lon, list(dict.fromkeys(body.zone.vehicles))
    else:
        zone = Zone(name=body.zone.name, lat=body.zone.lat, lon=body.zone.lon, vehicles=list(dict.fromkeys(body.zone.vehicles)), mode="live")
        db.add(zone)
        db.flush()
        profile = ZoneProfile(zone_id=zone.id, revision=1, data={})
        db.add(profile)
    zone.suspended = body.zone.legal_status == "suspended"
    profile.data = {
        "evidence_reference": body.evidence_reference,
        "evidence_notes": body.evidence_notes,
        "external_id": body.external_id,
        "access": body.access,
        "hours": body.hours.model_dump(mode="json"),
        "deleted": False,
        "updated_at": now().isoformat(),
    }
    auth = db.scalar(select(Authorization).where(Authorization.zone_id == zone.id))
    if not auth:
        auth = Authorization(zone_id=zone.id)
        db.add(auth)
    auth.status, auth.source = body.zone.legal_status, body.zone.source
    auth.verified_at = body.zone.verified_at.astimezone(now().tzinfo).isoformat()
    auth.valid_until = body.zone.valid_until.astimezone(now().tzinfo).isoformat()
    cap = db.get(Capacity, zone.id)
    if body.zone.capacity is None:
        if cap:
            db.delete(cap)
    else:
        if not cap:
            cap = Capacity(zone_id=zone.id)
            db.add(cap)
        cap.spaces, cap.source, cap.verified_at = body.zone.capacity, body.zone.capacity_source, auth.verified_at
    terms = db.get(ParkingTerms, zone.id)
    if body.terms:
        if not terms:
            terms = ParkingTerms(zone_id=zone.id)
            db.add(terms)
        terms.terms = {
            **body.terms.model_dump(mode="json"),
            "verified_at": body.terms.verified_at.astimezone(now().tzinfo).isoformat(),
            "valid_until": body.terms.valid_until.astimezone(now().tzinfo).isoformat(),
        }
    elif terms:
        db.delete(terms)
    db.flush()
    after = record_payload(db, zone)
    action = "update" if before else "create"
    db.add(InventoryChange(zone_id=zone.id, actor=actor.id, action=action, timestamp=now().isoformat(), snapshot={"before": before, "after": after}))
    db.add(Audit(actor=actor.id, action="inventory_" + action, resource=zone.id, timestamp=now().isoformat()))
    return after


@router.get("")
def list_inventory(limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0), user: User = Depends(admin), db: Session = Depends(get_db)):
    zones = db.scalars(select(Zone).where(Zone.mode == "live").order_by(Zone.name, Zone.id)).all()
    return {"items": [record_payload(db, z) for z in zones[offset : offset + limit]], "total": len(zones), "limit": limit, "offset": offset}


@router.post("", status_code=201)
def create(body: InventoryRecord, user: User = Depends(admin), db: Session = Depends(get_db)):
    if duplicates(db, body):
        raise HTTPException(409, "Duplicate source ID or nearby record with same name; edit the existing record")
    result = save_record(db, body, user)
    db.commit()
    return result


@router.get("/template")
def template(user: User = Depends(admin)):
    return {
        "csv_header": "name,lat,lon,vehicles,legal_status,source,verified_at,valid_until,evidence_reference,access,hours_json,capacity,capacity_source,external_id,terms_json",
        "notes": "vehicles: car|two_wheeler. hours_json and terms_json are JSON cells. GeoJSON accepts Point features with corresponding properties. All imports are atomic; preview before commit.",
    }


def decode_import(body):
    if body.format == "csv":
        reader = csv.DictReader(io.StringIO(body.content))
        if not reader.fieldnames or len(reader.fieldnames) != len(set(reader.fieldnames)):
            raise ValueError("CSV requires unique column names")
        rows = list(reader)
    else:
        collection = json.loads(body.content)
        if collection.get("type") != "FeatureCollection" or not isinstance(collection.get("features"), list):
            raise ValueError("Expected GeoJSON FeatureCollection")
        rows = []
        for feature in collection["features"]:
            if feature.get("type") != "Feature" or feature.get("geometry", {}).get("type") != "Point":
                raise ValueError("Every feature must have Point geometry; polygons must not be silently reduced to a point")
            coords = feature["geometry"]["coordinates"]
            if not isinstance(coords, list) or len(coords) != 2:
                raise ValueError("Point requires longitude, latitude")
            rows.append({**feature.get("properties", {}), "lon": coords[0], "lat": coords[1]})
    if not rows or len(rows) > 100:
        raise ValueError("Import must contain 1–100 records")
    return rows


def normalize(row):
    if None in row:
        raise ValueError("CSV row has extra unnamed columns")
    allowed = {
        "zone",
        "evidence_reference",
        "evidence_notes",
        "external_id",
        "access",
        "hours",
        "hours_json",
        "terms",
        "terms_json",
        "name",
        "lat",
        "lon",
        "mode",
        "vehicles",
        "legal_status",
        "source",
        "verified_at",
        "valid_until",
        "capacity",
        "capacity_source",
    }
    if set(row) - allowed:
        raise ValueError("Unknown import fields: " + ", ".join(sorted(set(row) - allowed)))
    if row.get("mode") not in (None, "", "live"):
        raise ValueError("Fictional/demo data cannot be imported into live inventory")
    if "zone" in row:
        value = dict(row)
        lat, lon = value.pop("lat", None), value.pop("lon", None)
        if lat is not None and lon is not None:
            value["zone"] = {**value["zone"], "lat": lat, "lon": lon}
        return InventoryRecord.model_validate(value)

    def parse(value, default):
        return json.loads(value) if isinstance(value, str) and value.strip() else value if isinstance(value, (dict, list)) else default

    vehicles = row.get("vehicles", [])
    if isinstance(vehicles, str):
        vehicles = vehicles.split("|")
    return InventoryRecord.model_validate(
        {
            "zone": {k: row.get(k) for k in ["name", "lat", "lon", "legal_status", "source", "verified_at", "valid_until"]}
            | {"mode": "live", "vehicles": vehicles, "capacity": row.get("capacity") or None, "capacity_source": row.get("capacity_source") or None},
            "evidence_reference": row.get("evidence_reference"),
            "evidence_notes": row.get("evidence_notes") or "",
            "external_id": row.get("external_id") or None,
            "access": row.get("access"),
            "hours": parse(row.get("hours", row.get("hours_json")), {}),
            "terms": parse(row.get("terms", row.get("terms_json")), None),
        }
    )


@router.post("/import")
def import_records(body: ImportInput, user: User = Depends(admin), db: Session = Depends(get_db)):
    try:
        rows = decode_import(body)
    except (ValueError, TypeError, KeyError, AttributeError, csv.Error):
        raise HTTPException(422, "Malformed import. Use CSV or GeoJSON Point FeatureCollection with 1–100 records.")
    errors = []
    valid = []
    for number, row in enumerate(rows, 1):
        try:
            record = normalize(row)
            duplicate = duplicates(db, record)
            if duplicate:
                raise ValueError("Duplicate existing record " + duplicate)
            if any(
                (record.external_id and record.external_id == r.external_id and record.zone.source.casefold() == r.zone.source.casefold())
                or (record.zone.name.casefold() == r.zone.name.casefold() and distance_m(record.zone.lat, record.zone.lon, r.zone.lat, r.zone.lon) <= 15)
                for r in valid
            ):
                raise ValueError("Duplicate within import")
            valid.append(record)
        except (ValidationError, ValueError, TypeError, KeyError, AttributeError) as exc:
            errors.append({"row": number, "message": str(exc)[:1500]})
    if errors:
        return {"committed": False, "valid_count": len(valid), "errors": errors, "items": []}
    if not body.commit:
        return {"committed": False, "valid_count": len(valid), "errors": [], "preview": [r.model_dump(mode="json") for r in valid]}
    results = [save_record(db, r, user) for r in valid]
    db.commit()
    return {"committed": True, "valid_count": len(results), "errors": [], "items": results}


@router.get("/{zone_id}")
def get_record(zone_id: str, user: User = Depends(admin), db: Session = Depends(get_db)):
    zone = db.get(Zone, zone_id)
    if not zone or zone.mode != "live":
        raise HTTPException(404, "Live record not found")
    return record_payload(db, zone)


@router.put("/{zone_id}")
def update_record(zone_id: str, body: InventoryUpdate, user: User = Depends(admin), db: Session = Depends(get_db)):
    zone = db.get(Zone, zone_id)
    if not zone or zone.mode != "live":
        raise HTTPException(404, "Live record not found")
    if duplicates(db, body, zone_id):
        raise HTTPException(409, "Duplicate inventory record")
    result = save_record(db, body, user, zone)
    db.commit()
    return result


@router.delete("/{zone_id}")
def archive(zone_id: str, revision: int = Query(ge=1), user: User = Depends(admin), db: Session = Depends(get_db)):
    zone = db.get(Zone, zone_id)
    profile = db.get(ZoneProfile, zone_id)
    if not zone or zone.mode != "live" or not profile:
        raise HTTPException(404, "Live record not found")
    before = record_payload(db, zone)
    if (
        db.execute(
            update(ZoneProfile)
            .where(ZoneProfile.zone_id == zone_id, ZoneProfile.revision == revision)
            .values(revision=revision + 1, data={**profile.data, "deleted": True, "updated_at": now().isoformat()})
        ).rowcount
        != 1
    ):
        raise HTTPException(409, "Record changed; reload before archiving")
    zone.suspended = True
    db.add(InventoryChange(zone_id=zone_id, actor=user.id, action="archive", timestamp=now().isoformat(), snapshot={"before": before}))
    db.add(Audit(actor=user.id, action="inventory_archive", resource=zone_id, timestamp=now().isoformat()))
    db.commit()
    return {"archived": True, "id": zone_id, "revision": revision + 1}


@router.get("/{zone_id}/history")
def history(zone_id: str, user: User = Depends(admin), db: Session = Depends(get_db)):
    return {
        "items": [
            {"id": c.id, "action": c.action, "timestamp": c.timestamp, "snapshot": c.snapshot}
            for c in db.scalars(select(InventoryChange).where(InventoryChange.zone_id == zone_id).order_by(InventoryChange.timestamp.desc()).limit(100))
        ]
    }
