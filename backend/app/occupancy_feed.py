"""Optional zone-scoped operator push interface. Unconfigured is not connected."""
import os
import secrets
from datetime import datetime
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from pydantic import Field, field_validator, model_validator
from typing import Literal, Annotated
from .driver_activity import evaluate_update
from .db import Authorization, Capacity, CountEvidence, Observation, Zone, ZoneProfile, Audit, get_db, now
from .domain import parse_time
from .inventory_policy import eligibility
from .schemas import Input
from .counts import FRESH_SECONDS, evidence_data

router = APIRouter(prefix='/api/v1/integrations/occupancy',tags=['Authorized occupancy integration'])


class Snapshot(Input):
    event_id: UUID
    zone_id: UUID
    occupied: int = Field(ge=0, le=100000)
    capacity: int = Field(gt=0, le=100000)
    acquired_at: datetime
    bays: dict[Annotated[str, Field(pattern=r'^[A-Za-z0-9_-]{1,24}$')], Literal['free','occupied']] | None = Field(default=None,max_length=1000)

    @model_validator(mode='after')
    def complete_bays(self):
        if self.bays is not None and (len(self.bays)!=self.capacity or
                len({k.casefold() for k in self.bays})!=self.capacity or
                list(self.bays.values()).count('occupied')!=self.occupied):
            raise ValueError('Each physical bay must appear once and match the full count')
        return self

    @field_validator('acquired_at')
    @classmethod
    def fresh(cls, value):
        if value.tzinfo is None or not 0 <= (now()-value).total_seconds() < FRESH_SECONDS:
            raise ValueError('Count must be timezone aware, not future, and less than 120 seconds old')
        return value


def configuration():
    token=os.getenv('OCCUPANCY_FEED_TOKEN','')
    zones={z.strip() for z in os.getenv('OCCUPANCY_FEED_ZONE_IDS','').split(',') if z.strip()}
    source=os.getenv('OCCUPANCY_FEED_SOURCE','').strip()
    license=os.getenv('OCCUPANCY_FEED_LICENSE','').strip()
    configured=len(token)>=32 and bool(zones) and bool(source) and bool(license)
    return token,zones,source,license,configured


@router.get('/status')
def status(db:Session=Depends(get_db)):
    _,zones,source,_,configured=configuration()
    latest=db.scalar(select(Observation).where(Observation.zone_id.in_(zones),Observation.source==source).order_by(Observation.ingested_at.desc()).limit(1)) if configured else None
    recent=bool(latest and 0 <= (now()-parse_time(latest.acquired_at)).total_seconds() < FRESH_SECONDS)
    return {'configured':configured,'state':'receiving_recent_counts' if recent else 'awaiting_counts' if configured else 'not_configured',
            'last_received_at':latest.ingested_at if latest else None,'freshness_seconds':FRESH_SECONDS,
            'warning':'Feed intake configuration does not establish a provider partnership, parking authorization or complete city coverage.'}


@router.post('',status_code=201)
def ingest(body:Snapshot, request:Request, db:Session=Depends(get_db)):
    token,zones,source,license,configured=configuration()
    if not configured:
        raise HTTPException(503,'No authorized occupancy feed configured')
    supplied=request.headers.get('authorization','')
    if not secrets.compare_digest(supplied,'Bearer '+token):
        raise HTTPException(401,'Feed authentication failed')
    zone_id=str(body.zone_id)
    if zone_id not in zones:
        raise HTTPException(403,'Zone outside configured feed scope')
    return store_snapshot(body,db,source,license,'authorized_operator_snapshot')


def store_snapshot(body,db,source,license,kind):
    zone_id=str(body.zone_id)
    zone=db.get(Zone,zone_id,with_for_update=True)
    profile=db.get(ZoneProfile,zone_id)
    auth=db.scalar(select(Authorization).where(Authorization.zone_id==zone_id))
    if not zone or zone.mode!='live' or not zone.vehicles or not eligibility(zone,auth,profile.data if profile else None,zone.vehicles[0],now(),customer=True)[0]:
        raise HTTPException(409,'A current reviewed operating parking zone is required')
    capacity=db.get(Capacity,zone_id)
    if not capacity or body.capacity!=capacity.spaces or body.occupied>capacity.spaces:
        raise HTTPException(422,'Count must match independent verified capacity and not exceed it')
    stamp=body.acquired_at.astimezone(now().tzinfo).isoformat()
    existing=db.get(Observation,str(body.event_id))
    if existing:
        proof=db.get(CountEvidence,existing.id)
        if proof and proof.data.get("bays")==body.bays and existing.zone_id==zone_id and existing.occupied==body.occupied and existing.acquired_at==stamp and existing.source==source:
            return {'id':existing.id,'duplicate':True,'message':'Snapshot already recorded'}
        raise HTTPException(409,'Event ID reused with a different snapshot')
    latest=db.scalar(select(Observation).where(Observation.zone_id==zone_id).order_by(Observation.acquired_at.desc()).limit(1))
    if latest and parse_time(latest.acquired_at)>=body.acquired_at:
        raise HTTPException(409,'Snapshot is not newer than the recorded count')
    observation=Observation(id=str(body.event_id),zone_id=zone_id,occupied=body.occupied,acquired_at=stamp,ingested_at=now().isoformat(),source=source,license=license,reliability=1)
    evidence=evidence_data(capacity,kind)
    if body.bays:
        evidence['bays']=body.bays
    comparison=evaluate_update(db,zone_id,capacity,latest,stamp,body.occupied)
    if comparison:
        evidence['comparison']=comparison
    db.add(observation)
    try:
        db.flush()
        db.add(CountEvidence(observation_id=observation.id,data=evidence))
        db.add(Audit(actor='occupancy-feed',action='provider_snapshot' if kind=='provider_snapshot' else 'operator_snapshot',resource=observation.id,timestamp=now().isoformat()))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409,'Conflicting snapshot; retry with the same event ID')
    return {'id':observation.id,'duplicate':False,'message':'Measured snapshot stored; stale counts expire after 120 seconds'}
