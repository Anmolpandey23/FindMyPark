"""Public evidence leads and bounded administrator checks. No source auto-approves parking."""

import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from .db import ExternalCache, User, get_db, now
from .security import admin

router = APIRouter(prefix="/api/v1/sources", tags=["Sources and evidence"])
LEADS = [
    {
        "id": "metro-parking-document",
        "name": "Nagpur Metro parking procurement document",
        "url": "https://www.metrorailnagpur.com/pdf/MahaMetro%20Parking.pdf",
        "kind": "historical_authority_document",
        "description": "Names and terms in a historical procurement document require current authority review. The URL may have changed. No active permission or tariff is assumed.",
    },
    {
        "id": "metro-khapri-layout",
        "name": "Khapri Metro Station — documented parking layout",
        "url": "https://www.metrorailnagpur.com/pdf/mmi/MMI.pdf",
        "kind": "historical_station_layout",
        "description": "Official indexed layout and implementation photographs describe parking at Khapri. Station coordinates are not a verified parking entrance; current permission, hours, tariffs and vacancy remain unknown.",
    },
    {
        "id": "nagpur-mobility-plan",
        "name": "Nagpur comprehensive mobility plan",
        "url": "https://www.metrorailnagpur.com/assets/Draft%20CMP%20Report%20Nagpur_Modified_250727_171134-0wiXQRq5.pdf",
        "kind": "planning_document",
        "description": "Planning and historical status reference. Proposals and old status tables are not current parking authorization.",
    },
    {
        "id": "nmc-estate",
        "name": "Nagpur Municipal Corporation — Estate Department",
        "url": "https://nmcnagpur.gov.in/estate-department",
        "kind": "authority_contact",
        "description": "Official authority contact/source lead for property and parking evidence. No occupancy API was identified.",
    },
]


@router.get("")
def sources(db: Session = Depends(get_db)):
    return {
        "items": [
            {
                **lead,
                "review_status": "not_currently_authorized_inventory",
                "license_status": "Public document reference; redistribution rights not assumed",
                "health": db.get(ExternalCache, "source-health:" + lead["id"]).payload if db.get(ExternalCache, "source-health:" + lead["id"]) else None,
            }
            for lead in LEADS
        ],
        "warning": "Named official source leads are not parking recommendations. No legal expiry, parking entrance, price, capacity or vacancy is fabricated.",
    }


@router.post("/{source_id}/check")
async def check(source_id: str, user: User = Depends(admin), db: Session = Depends(get_db)):
    lead = next((lead for lead in LEADS if lead["id"] == source_id), None)
    if not lead:
        raise HTTPException(404, "Unknown configured source")
    cached = db.get(ExternalCache, "source-health:" + source_id)
    from .domain import parse_time

    if cached and (now() - parse_time(cached.fetched_at)).total_seconds() < 300:
        return cached.payload
    stamp = now().isoformat()
    try:
        async with httpx.AsyncClient(timeout=15, follow_redirects=False) as client:
            response = await client.head(lead["url"], headers={"User-Agent": "FindMyPark-local/0.3 (http://localhost:3000)"})
        mime = response.headers.get("content-type", "")
        status = "reachable" if response.status_code == 200 else "unavailable_or_redirected"
        if lead["url"].lower().endswith(".pdf") and "pdf" not in mime.lower():
            status = "document_content_changed_or_unavailable"
        result = {
            "checked_at": stamp,
            "http_status": response.status_code,
            "content_type": mime,
            "status": status,
            "occupancy_feed": False,
            "permission_verified": False,
        }
    except httpx.HTTPError:
        result = {"checked_at": stamp, "status": "network_unavailable", "occupancy_feed": False, "permission_verified": False}
    db.merge(ExternalCache(key="source-health:" + source_id, payload=result, fetched_at=stamp))
    db.commit()
    return result
