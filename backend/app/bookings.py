"""Operator-allotted hour windows, independent of measured vacancies."""
import json
import os
from datetime import datetime,timedelta,timezone
from typing import Literal
from fastapi import APIRouter,Depends,HTTPException
from pydantic import Field
from sqlalchemy import String,Integer,ForeignKey,UniqueConstraint,select,update,func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped,mapped_column
from .db import Base,Zone,Audit,Authorization,ParkingTerms,ZoneProfile,Capacity,get_db,now,uid
from .domain import parse_time
from .inventory_policy import eligibility,current_terms
from .security import current_user,admin
from .schemas import Input
from .parking_preview import point

router=APIRouter(prefix='/api/v1/bookings')
IST=timezone(timedelta(hours=5,minutes=30))


class Window(Base):
    __tablename__='booking_windows'
    __table_args__=(UniqueConstraint('zone_id','start'),)
    id:Mapped[str]=mapped_column(String(36),primary_key=True,default=uid)
    zone_id:Mapped[str]=mapped_column(ForeignKey('parking_zones.id'))
    start:Mapped[str]=mapped_column(String(40))
    vehicle:Mapped[str]=mapped_column(String(20))
    allocation:Mapped[int]=mapped_column(Integer)
    taken:Mapped[int]=mapped_column(Integer,default=0)
    proof:Mapped[str]=mapped_column(String(500))
    charge:Mapped[str]=mapped_column(String(60))


class Reservation(Base):
    __tablename__='parking_reservations'
    __table_args__=(UniqueConstraint('user_id','start'),)
    id:Mapped[str]=mapped_column(String(36),primary_key=True,default=uid)
    window_id:Mapped[str]=mapped_column(ForeignKey('booking_windows.id'))
    user_id:Mapped[str]=mapped_column(ForeignKey('users.id'))
    start:Mapped[str]=mapped_column(String(40))


class Interest(Base):
    __tablename__='booking_requests'
    user_id:Mapped[str]=mapped_column(ForeignKey('users.id'),primary_key=True)
    zone_id:Mapped[str]=mapped_column(String(80),primary_key=True)
    name:Mapped[str]=mapped_column(String(180))


class Offer(Input):
    start:datetime
    allocation:int=Field(ge=1,le=10000)
    vehicle:Literal['car','two_wheeler']
    proof:str=Field(min_length=8,max_length=500)
    operator_allotted:Literal[True]


def rate(db,w):
    z=db.get(Zone,w.zone_id)
    profile=db.get(ZoneProfile,w.zone_id)
    cap=db.get(Capacity,w.zone_id)
    terms=db.get(ParkingTerms,w.zone_id)
    start=parse_time(w.start)
    end=start+timedelta(hours=1)
    if not z or z.mode!='live' or not profile or not cap or not cap.source or cap.spaces<w.allocation or not terms:
        return None
    t=current_terms(terms.terms,now())
    if not t or t['access']!='public' or parse_time(t['valid_until'])<end:
        return None
    auth=db.scalar(select(Authorization).where(Authorization.zone_id==z.id))
    if not auth or parse_time(auth.valid_until)<end or not auth.source:
        return None
    if not all(eligibility(z,auth,profile.data,w.vehicle,start+timedelta(minutes=m))[0] for m in range(60)):
        return None
    if t['price_kind']=='free':
        return 'Free'
    if t['price_kind']=='paid' and t['unit'] in ('entry','hour'):
        return f"₹{t['amount']:g} · pay on arrival"
    return None


def commit(db,user,action,resource):
    db.add(Audit(actor=user.id,action=action,resource=resource,timestamp=now().isoformat()))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409,'This hour is already allocated or booked')


@router.post('/windows/{zone_id}',status_code=201)
def publish(zone_id:str,body:Offer,user=Depends(admin),db=Depends(get_db)):
    w = stage_window(db, zone_id, body)
    commit(db,user,"publish_hour",w.id)
    return {"id":w.id}


def stage_window(db, zone_id, body):
    if not body.start.tzinfo or body.start.astimezone(IST).time()!=datetime.min.time().replace(hour=body.start.astimezone(IST).hour) or not now()<body.start<now()+timedelta(days=30):
        raise HTTPException(422,'Choose a future whole hour in India within 30 days')
    w=Window(id=uid(),zone_id=zone_id,start=body.start.astimezone(timezone.utc).isoformat(),
             vehicle=body.vehicle,proof=body.proof,allocation=body.allocation)
    w.charge=rate(db,w)
    if not w.charge:
        raise HTTPException(409,'Verify public access, capacity, pricing and permission for the full hour')
    db.add(w)
    return w


@router.get('/windows/{zone_id}')
def offers(zone_id:str,vehicle:Literal['car','two_wheeler'],db=Depends(get_db)):
    # Only operator-reviewed IDs may link a directory listing to allocated stock.
    if zone_id.startswith(('venue-', 'osm-')):
        zone_id = json.loads(os.getenv('BOOKING_ZONE_LINKS', '{}')).get(zone_id)
        if not zone_id:
            return []
    rows=db.scalars(select(Window).where(Window.zone_id==zone_id,Window.vehicle==vehicle,
                    Window.start>now().isoformat(),Window.taken<Window.allocation).order_by(Window.start))
    return [{'id':w.id,'start':w.start,'remaining':w.allocation-w.taken,'charge':w.charge,
             'restrictions':db.get(ParkingTerms,zone_id).terms.get('restrictions','')}
            for w in rows if rate(db,w)==w.charge]


@router.post('/reserve/{ident}',status_code=201)
def reserve(ident:str,vehicle:Literal['car','two_wheeler'],user=Depends(current_user),db=Depends(get_db)):
    w=db.get(Window,ident,with_for_update=True)
    if not w or vehicle!=w.vehicle or rate(db,w)!=w.charge:
        raise HTTPException(409,'Offer no longer valid for this vehicle')
    changed=db.execute(update(Window).where(Window.id==ident,Window.start>now().isoformat(),
                     Window.taken<Window.allocation).values(taken=Window.taken+1))
    if changed.rowcount!=1:
        raise HTTPException(409,'Hour sold out or expired')
    booking=Reservation(id=uid(),window_id=ident,user_id=user.id,start=w.start)
    db.add(booking)
    commit(db,user,'reserve',booking.id+':'+ident)
    return {'reference':booking.id}


@router.get('/mine')
def mine(user=Depends(current_user),db=Depends(get_db)):
    rows=db.execute(select(Reservation,Window,Zone).join(Window,Reservation.window_id==Window.id)
                    .join(Zone,Window.zone_id==Zone.id).where(Reservation.user_id==user.id,
                    Reservation.start>(now()-timedelta(hours=1)).isoformat()).order_by(Reservation.start))
    return [{'reference':r.id,'name':z.name,'start':w.start,'charge':w.charge,'vehicle':w.vehicle,
             'valid':rate(db,w)==w.charge} for r,w,z in rows]


@router.delete('/mine/{ident}',status_code=204)
def cancel(ident:str,user=Depends(current_user),db=Depends(get_db)):
    from sqlalchemy import delete
    r=db.get(Reservation,ident)
    if not r or r.user_id!=user.id:
        raise HTTPException(404,'Reservation not found')
    window_id=r.window_id
    if db.execute(delete(Reservation).where(Reservation.id==ident,Reservation.start>now().isoformat())).rowcount!=1:
        raise HTTPException(409,'Cancellation unavailable after start')
    db.execute(update(Window).where(Window.id==window_id).values(taken=Window.taken-1))
    commit(db,user,'cancel',ident+':'+window_id)


@router.post('/interest/{zone_id}')
def interest(zone_id:str,user=Depends(current_user),db=Depends(get_db)):
    _,_,name=point(db,zone_id)
    if not db.get(Interest,(user.id,zone_id)):
        db.add(Interest(user_id=user.id,zone_id=zone_id,name=name[:180]))
        commit(db,user,'booking_interest',zone_id)
    return {'requested':True}


@router.get('/requests')
def requests(user=Depends(admin),db=Depends(get_db)):
    return [dict(zone_id=i,name=n,requests=c) for i,n,c in db.execute(
        select(Interest.zone_id,Interest.name,func.count()).group_by(Interest.zone_id,Interest.name))]


@router.get('/alerts')
def alerts(vehicle:Literal['car','two_wheeler'],user=Depends(current_user),db=Depends(get_db)):
    watches = db.scalars(select(Interest).where(Interest.user_id == user.id)).all()
    return [dict(id=w.zone_id, name=w.name, offers=offers(w.zone_id, vehicle, db)) for w in watches]


@router.delete('/interest/{zone_id}', status_code=204)
def unsubscribe(zone_id:str,user=Depends(current_user),db=Depends(get_db)):
    record = db.get(Interest, (user.id, zone_id))
    if record:
        db.delete(record)
        commit(db,user,'stop_booking_alert',zone_id)
