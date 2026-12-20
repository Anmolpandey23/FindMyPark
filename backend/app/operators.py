"""Separate operator sessions and reviewed, owner-scoped parking inventory."""
import os
import secrets
import time
from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import Field
from sqlalchemy import ForeignKey, JSON, String, select
from sqlalchemy.orm import Mapped, mapped_column

from .bookings import Offer, Reservation, Window, commit, publish, rate
from .db import Base, ParkingTerms, Session, User, get_db, now, uid
from .inventory import duplicates, save_record
from .schemas import Credentials, HoursSlot, Input, InventoryRecord
from .security import digest, session_user, verify_password

router = APIRouter(prefix='/api/v1/operators')
COOKIE = 'fmp_operator'


class Site(Base):
    __tablename__ = 'operator_sites'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    owner: Mapped[str] = mapped_column(ForeignKey('users.id'), index=True)
    details: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(20), default='pending')
    zone: Mapped[str | None] = mapped_column(ForeignKey('parking_zones.id'), unique=True)


class ArrivalReceipt(Base):
    __tablename__ = 'operator_checkins'
    reference: Mapped[str] = mapped_column(ForeignKey('parking_reservations.id'), primary_key=True)
    at: Mapped[str] = mapped_column(String(40))


class Price(Input):
    price: int = Field(ge=0, le=100000)


class Application(Price):
    address: str | None = Field(default=None, max_length=250)
    name: str = Field(min_length=3, max_length=160)
    lat: float = Field(ge=20.9, le=21.4)
    lon: float = Field(ge=78.8, le=79.4)
    capacity: int = Field(ge=1, le=10000)
    vehicle: Literal['car', 'two_wheeler']
    evidence: str = Field(min_length=8, max_length=500)
    hours: HoursSlot | None


class OperatorApplication(Application):
    address: str = Field(min_length=12, max_length=250)


class Review(Input):
    location_verified: bool = Field(default=False, strict=True)
    approve: bool
    until: datetime | None = None
    source: str = Field(min_length=5, max_length=500)


class Stock(Input):
    allocation: int = Field(ge=0, le=10000)


def account(request: Request, db=Depends(get_db)):
    return session_user(db, request.cookies.get(COOKIE))


@router.post('/login')
def login(body: Credentials, response: Response, db=Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if not user or user.password == '!' or not verify_password(body.password, user.password):
        raise HTTPException(401, 'Invalid credentials')
    token = secrets.token_urlsafe(32)
    db.add(Session(token_hash=digest(token), user_id=user.id, expires=time.time()+86400))
    db.commit()
    response.set_cookie(COOKIE, token, httponly=True, secure=os.getenv('COOKIE_SECURE') == 'true',
                        samesite='strict', max_age=86400, path='/api/v1/operators')
    return {'email': user.email}


@router.post('/logout')
def logout(request: Request, response: Response, db=Depends(get_db)):
    session = db.get(Session, digest(request.cookies.get(COOKIE, '')))
    if session:
        db.delete(session)
        db.commit()
    response.delete_cookie(COOKIE, path='/api/v1/operators')
    return {}


@router.post('/sites')
def apply(body: OperatorApplication, user=Depends(account), db=Depends(get_db)):
    body.address = ' '.join(body.address.split())
    if len(body.address) < 12 or len(body.address.split()) < 2 or not any(c.isalpha() for c in body.address):
        raise HTTPException(422, 'Enter the full street address and locality of the parking entrance')
    if 'DEMO' in body.name.upper() or len(body.name.strip()) < 3 or len(body.evidence.strip()) < 8:
        raise HTTPException(422, 'Provide a real site name and evidence')
    site = Site(id=uid(), owner=user.id, details=body.model_dump())
    db.add(site)
    commit(db, user, 'apply_site', site.id)
    return {'id': site.id}


@router.post('/sites/{ident}/review')
def review(ident: str, body: Review, user=Depends(account), db=Depends(get_db)):
    if not user.admin:
        raise HTTPException(403, 'Administrator required')
    site = db.get(Site, ident, with_for_update=True)
    if not site or site.owner == user.id or site.status != 'pending':
        raise HTTPException(409, 'Requires an independent review of a pending site')
    if not body.approve:
        site.status = 'declined'
        site.details = {**site.details, 'reason': body.source}
    else:
        if not site.details.get('address') or not body.location_verified:
            raise HTTPException(422, 'Verify the site address and entrance before approval')
        approve_site(db, user, site, body)
    commit(db, user, site.status, ident)
    return {'zone': site.zone}


def approve_site(db, user, site, body):
    at = now()
    if not body.until or not body.until.tzinfo or body.until <= at or len(body.source.strip()) < 5:
        raise HTTPException(422, 'Provide verification evidence and a future expiry')
    a = Application(**site.details)
    hours = dict(kind='always_open') if not a.hours else dict(
        kind='scheduled', weekly={str(i): [a.hours] for i in range(7)})
    dates = dict(verified_at=at, valid_until=body.until, source=body.source)
    record = InventoryRecord(
        zone=dict(name=a.name, lat=a.lat, lon=a.lon, vehicles=[a.vehicle], legal_status='approved',
                  capacity=a.capacity, capacity_source=body.source, **dates),
        evidence_reference=body.source, access='public', hours=hours,
        terms=dict(access='public', restrictions='', **dates, **tariff(a.price),
                   operating_hours=f'{a.hours.start}–{a.hours.end} IST daily' if a.hours else '24 hours'))
    if duplicates(db, record):
        raise HTTPException(409, 'Already listed. Check the existing inventory.')
    site.zone = save_record(db, record, user)['id']
    site.status = 'approved'


def tariff(price):
    return dict(price_kind='paid', amount=price, unit='hour') if price else dict(price_kind='free', amount=None, unit=None)


def owned(db, user, ident):
    site = db.get(Site, ident, with_for_update=True)
    if not site or site.owner != user.id or not site.zone:
        raise HTTPException(404, 'Approved site not found')
    return site


def active(zone):
    return select(Window).where(Window.zone_id == zone, Window.start > (now()-timedelta(hours=1)).isoformat())


@router.post('/sites/{ident}/price')
def price(ident: str, body: Price, user=Depends(account), db=Depends(get_db)):
    site = owned(db, user, ident)
    windows = db.scalars(active(site.zone).with_for_update()).all()
    if any(w.taken for w in windows):
        raise HTTPException(409, 'Wait until confirmed bookings finish before changing the rate')
    t = db.get(ParkingTerms, site.zone)
    if not t:
        raise HTTPException(409, 'Terms require review')
    t.terms = {**t.terms, **tariff(body.price), 'verified_at': now().isoformat(), 'source': 'Registered site operator'}
    site.details = {**site.details, 'price': body.price}
    for w in windows:
        w.charge = rate(db, w) or w.charge
    commit(db, user, 'operator_price', ident+'@'+str(body.price))
    return {}


@router.post('/sites/{ident}/hours')
def offer(ident: str, body: Offer, user=Depends(account), db=Depends(get_db)):
    return publish(owned(db, user, ident).zone, body, user, db)


@router.post('/sites/{ident}/hours/{wid}')
def stock(ident: str, wid: str, body: Stock, user=Depends(account), db=Depends(get_db)):
    site = owned(db, user, ident)
    w = db.get(Window, wid, with_for_update=True)
    if not w or w.zone_id != site.zone or w.start <= now().isoformat() or body.allocation < w.taken:
        raise HTTPException(409, 'Choose a future hour and keep all confirmed spaces')
    w.allocation = body.allocation
    if w.allocation and rate(db, w) != w.charge:
        raise HTTPException(409, 'Check capacity, rate and approval')
    commit(db, user, 'operator_stock', wid+'@'+str(w.allocation))
    return {}


@router.post('/sites/{ident}/checkin/{reference}')
def checkin(ident: str, reference: str, user=Depends(account), db=Depends(get_db)):
    site = owned(db, user, ident)
    r = db.get(Reservation, reference)
    w = db.get(Window, r.window_id) if r else None
    if not w or w.zone_id != site.zone or not (now()-timedelta(hours=1)).isoformat() < w.start <= now().isoformat() or rate(db, w) != w.charge:
        raise HTTPException(409, 'Check the reference and active booking hour')
    if not db.get(ArrivalReceipt, reference):
        db.add(ArrivalReceipt(reference=reference, at=now().isoformat()))
        commit(db, user, 'operator_checkin', reference)
    return {}


@router.get('')
def dashboard(user=Depends(account), db=Depends(get_db)):
    sites = []
    for s in db.scalars(select(Site).where(Site.owner == user.id)):
        hours = []
        if s.zone:
            for w in db.scalars(active(s.zone).order_by(Window.start)):
                tickets = [dict(reference=r.id, arrived=bool(db.get(ArrivalReceipt, r.id)))
                           for r in db.scalars(select(Reservation).where(Reservation.window_id == w.id))]
                hours.append(dict(id=w.id, start=w.start, allocation=w.allocation, taken=w.taken,
                                  valid=rate(db, w)==w.charge, tickets=tickets))
        sites.append(dict(id=s.id, status=s.status, details=s.details, windows=hours))
    pending = [dict(id=s.id, details=s.details, email=db.get(User, s.owner).email)
               for s in db.scalars(select(Site).where(Site.status=='pending', Site.owner!=user.id))] if user.admin else []
    return dict(email=user.email, admin=user.admin, sites=sites, pending=pending)


class BayReport(Input):
    free: list[str] = Field(max_length=1000)
    occupied: list[str] = Field(max_length=1000)
    observed: Literal[True]


def record_bays(ident, body, user, db):
    from .occupancy_feed import Snapshot, store_snapshot
    from pydantic import ValidationError
    site = owned(db,user,ident)
    labels = body.free + body.occupied
    if len(set(labels)) != len(labels):
        raise HTTPException(422,'Duplicate bay labels')
    try:
        snapshot = Snapshot(event_id=uid(),zone_id=site.zone,capacity=len(labels),
                            occupied=len(body.occupied),acquired_at=now(),
                            bays={**dict.fromkeys(body.free,'free'), **dict.fromkeys(body.occupied,'occupied')})
    except ValidationError:
        raise HTTPException(422,'Use distinct bay labels of 1–24 letters, digits, hyphens or underscores')
    return store_snapshot(snapshot,db,'Site staff count','Site-authorized public bay status','staff_bays')


@router.post('/sites/{ident}/bays')
def report(ident:str,body:BayReport,user=Depends(account),db=Depends(get_db)):
    return record_bays(ident,body,user,db)
