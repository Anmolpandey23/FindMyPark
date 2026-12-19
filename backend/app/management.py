"""Administration without replacing the guest driver session."""
import os
import secrets
import time
from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select, delete
from sqlalchemy.exc import IntegrityError
from .db import User, Session, Zone, Audit, now, get_db, uid
from .security import admin, verify_password, digest, hash_password
from .schemas import Credentials, Input
from pydantic import Field
from .operators import Site, ArrivalReceipt, Review, review
from .bookings import Window, Reservation, rate, commit

router = APIRouter(prefix='/api/v1/admin')
COOKIE = 'fmp_admin'


def initialize(db):
    """Only insert a new account. Never promote or overwrite an existing email."""
    email = os.getenv('FMP_INITIAL_EMAIL', '').strip().lower()
    hashed = os.getenv('FMP_INITIAL_HASH', '')
    if not email or not hashed or db.scalar(select(User.id).where(User.admin.is_(True))):
        return
    user = User(id=uid(), email=email, password=hashed, admin=True)
    db.add(user)
    db.add(Audit(actor=user.id, action='initialize_admin', resource=user.id, timestamp=now().isoformat()))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()


@router.post('/session')
def login(body: Credentials, response: Response, db=Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower(), User.admin.is_(True)))
    if not user or not verify_password(body.password, user.password):
        raise HTTPException(401, 'Invalid administrator credentials')
    token = secrets.token_urlsafe(32)
    db.add(Session(token_hash=digest(token), user_id=user.id, expires=time.time()+28800))
    db.commit()
    response.set_cookie(COOKIE, token, max_age=28800, httponly=True, samesite='strict',
                        secure=os.getenv('COOKIE_SECURE')=='true', path='/api/v1/admin')
    return {'email': user.email}


@router.delete('/session')
def logout(request: Request, response: Response, db=Depends(get_db)):
    db.execute(delete(Session).where(Session.token_hash == digest(request.cookies.get(COOKIE,''))))
    db.commit()
    response.delete_cookie(COOKIE, path='/api/v1/admin')
    return {}


@router.post('/sites/{ident}/review')
def decide(ident: str, body: Review, user=Depends(admin), db=Depends(get_db)):
    return review(ident, body, user, db)


@router.get('/desk')
def desk(user=Depends(admin), db=Depends(get_db)):
    sites = [dict(id=s.id, email=email, status=s.status, details=s.details, zone=s.zone)
             for s,email in db.execute(select(Site,User.email).join(User,Site.owner==User.id))]
    rows = db.execute(select(Reservation,Window,Zone.name,ArrivalReceipt.at)
                      .join(Window, Reservation.window_id==Window.id).join(Zone,Window.zone_id==Zone.id)
                      .outerjoin(ArrivalReceipt,ArrivalReceipt.reference==Reservation.id)
                      .order_by(Window.start.desc()))
    at = now()
    bookings = []
    for r,w,name,arrival in rows:
        status = 'upcoming' if w.start>at.isoformat() else 'finished' if w.start<=(at-timedelta(hours=1)).isoformat() else 'active'
        bookings.append(dict(reference=r.id, name=name, zone=w.zone_id, vehicle=w.vehicle, start=w.start,
                             charge=w.charge, status=status, arrival=arrival,
                             valid=status=='finished' or rate(db,w)==w.charge))
    return dict(email=user.email, sites=sites, bookings=bookings)


@router.post('/reservations/{ident}/{action}')
def manage(ident: str, action: str, user=Depends(admin), db=Depends(get_db)):
    r = db.get(Reservation, ident, with_for_update=True)
    if not r:
        raise HTTPException(404, 'Reservation no longer exists')
    w = db.get(Window, r.window_id, with_for_update=True)
    at = now()
    if action == 'cancel' and w.start > at.isoformat() and w.taken > 0:
        db.delete(r)
        w.taken -= 1
    elif (action == 'checkin' and (at-timedelta(hours=1)).isoformat() < w.start <= at.isoformat()
          and rate(db,w)==w.charge and not db.get(ArrivalReceipt,ident)):
        db.add(ArrivalReceipt(reference=ident, at=at.isoformat()))
    else:
        raise HTTPException(409, 'Action unavailable. Refresh the booking list.')
    commit(db,user,'admin_'+action,ident+':'+w.id)
    return {}


class PasswordChange(Input):
    current: str = Field(max_length=128)
    password: str = Field(min_length=12, max_length=128)


@router.post('/password')
def change(body: PasswordChange, user=Depends(admin), db=Depends(get_db)):
    if not verify_password(body.current,user.password):
        raise HTTPException(403, 'Check your current password')
    user.password=hash_password(body.password)
    db.execute(delete(Session).where(Session.user_id==user.id))
    commit(db,user,'change_admin_password',user.id)
    return {}
