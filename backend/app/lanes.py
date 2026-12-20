"""Field-reviewed public side lanes and matched field surveys for Nagpur."""
from datetime import datetime, timedelta
from statistics import median
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field, StrictBool, StrictInt
from sqlalchemy import select

from .bookings import IST, commit
from .db import Authorization, Feedback, InventoryChange, Zone, ZoneProfile, get_db, now
from .schemas import Input
from .security import admin

router = APIRouter(prefix='/api/v1/admin/lanes')


class Review(Input):
    district: Literal['Sitabuldi', 'Dharampeth', 'Sadar']
    street: str = Field(min_length=3, max_length=120)
    evidence: str = Field(min_length=8, max_length=300)
    signs: StrictBool
    clearance: StrictBool
    entrances: StrictBool
    emergency: StrictBool
    pedestrians: StrictBool


class Survey(Input):
    before: datetime
    after: datetime
    vehicles_before: StrictInt = Field(ge=0, le=10000)
    vehicles_after: StrictInt = Field(ge=0, le=10000)
    seconds_before: list[StrictInt] = Field(min_length=1, max_length=100)
    seconds_after: list[StrictInt] = Field(min_length=1, max_length=100)
    reference: str = Field(min_length=5, max_length=200)


class Change(Input):
    revision: int = Field(ge=1)
    action: Literal['review', 'withdraw', 'survey']
    review: Review | None = None
    survey: Survey | None = None


def current(zone, profile, auth, at):
    return bool(zone.mode == 'live' and not zone.suspended and profile and
                not profile.data.get('deleted') and profile.data.get('access') == 'public' and
                profile.data.get('evidence_reference') and auth and auth.status == 'approved' and
                datetime.fromisoformat(auth.verified_at) <= at < datetime.fromisoformat(auth.valid_until))


def lane_info(profile, at):
    lane = profile.data.get('lane') if profile else None
    if lane and at < datetime.fromisoformat(lane['expires']):
        return {key: lane[key] for key in ('district', 'street', 'checked', 'expires')}
    return None


@router.get('')
def dashboard(user=Depends(admin), db=Depends(get_db)):
    at = now()
    rows = db.execute(select(Zone, ZoneProfile, Authorization).join(
        ZoneProfile, Zone.id == ZoneProfile.zone_id).outerjoin(
        Authorization, Zone.id == Authorization.zone_id).where(Zone.mode == 'live').order_by(Zone.name))
    reports = {}
    for report in db.scalars(select(Feedback).where(
            Feedback.category.in_(['obstruction', 'access', 'restrictions']),
            Feedback.timestamp >= (at-timedelta(days=30)).isoformat()).order_by(Feedback.timestamp.desc())):
        reports.setdefault(report.zone_id, []).append(dict(category=report.category, text=report.message,
                                                           at=report.timestamp))
    return [dict(id=z.id, name=z.name, lat=z.lat, lon=z.lon, revision=p.revision,
                 permission=p.data.get('evidence_reference'), eligible=current(z, p, a, at),
                 lane=p.data.get('lane'), active=bool(current(z, p, a, at) and lane_info(p, at)),
                 reports=reports.get(z.id, [])[:10]) for z, p, a in rows if not p.data.get('deleted')]


def compare(s, at):
    if not s.before.tzinfo or not s.after.tzinfo or not s.before < s.after <= at:
        raise HTTPException(422, 'Use two dated observations in chronological order up to now')
    if s.before.astimezone(IST).strftime('%w %H:%M') != s.after.astimezone(IST).strftime('%w %H:%M'):
        raise HTTPException(422, 'Match weekday and time in India for both street counts')
    if any(t < 1 or t > 7200 for t in s.seconds_before + s.seconds_after):
        raise HTTPException(422, 'Each search must take 1 to 7200 seconds')
    return dict(**s.model_dump(mode='json'), median_before=median(s.seconds_before),
                median_after=median(s.seconds_after), fewer_cars=s.vehicles_before-s.vehicles_after)


@router.post('/{zone_id}')
def update(zone_id: str, body: Change, user=Depends(admin), db=Depends(get_db)):
    p = db.get(ZoneProfile, zone_id, with_for_update=True)
    z = db.get(Zone, zone_id)
    if not p or not z or z.mode != 'live' or p.data.get('deleted'):
        raise HTTPException(404, 'Live site required')
    if p.revision != body.revision:
        raise HTTPException(409, 'Site changed. Refresh and check the evidence again.')
    at = now()
    a = db.scalar(select(Authorization).where(Authorization.zone_id == zone_id))
    previous = p.data.get('lane')
    lane = None
    if body.action != 'withdraw' and not current(z, p, a, at):
        raise HTTPException(409, 'Review public parking permission in Inventory first')
    if body.action == 'review':
        r = body.review
        if not r or not all((r.signs, r.clearance, r.entrances, r.emergency, r.pedestrians)):
            raise HTTPException(422, 'Complete all five field checks')
        expires = min(at+timedelta(days=30), datetime.fromisoformat(a.valid_until))
        lane = dict(**r.model_dump(), checked=at.isoformat(), expires=expires.isoformat())
    elif body.action == 'survey':
        if not lane_info(p, at) or not body.survey:
            raise HTTPException(409, 'A current lane review and matched survey are required')
        lane = dict(previous, survey=compare(body.survey, at))
    elif not previous:
        raise HTTPException(409, 'No lane review to withdraw')
    p.data = dict(p.data, lane=lane)
    p.revision += 1
    action = 'lane_' + body.action
    db.add(InventoryChange(zone_id=z.id, actor=user.id, action=action, timestamp=at.isoformat(),
                           snapshot={'before': previous, 'after': lane}))
    commit(db, user, action, zone_id)
    return dict(revision=p.revision, lane=lane)
