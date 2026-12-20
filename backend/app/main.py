import os
import asyncio
import logging
import secrets
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager, suppress
from datetime import timedelta
from typing import Literal
import httpx
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DB
from . import lanes, management, operators, nagpur_places, venues, bookings, parking_preview, adapters, live, imagery_pipeline, inventory, sources, facilities, occupancy_feed, tomtom
from .db import Audit, Authorization, Base, Capacity, Consent, Feedback, Imagery, ImageryJob, ParkingTerms, ZoneProfile, CountEvidence, Arrival, CommunityOutcome, ExternalCache, Mobility, MobilityEvidence, Observation, Session, SessionLocal, User, Zone, engine, get_db, now
from .domain import distance_m, estimate, legal, movement, parse_time
from .schemas import Input, ArrivalInput, TermsInput, RasterSearch, PlaceSearch, ConsentInput, CountInput, Credentials, Event, FeedbackInput, ImagerySearch, Recommend, RouteInput, ZoneInput
from .inventory_policy import eligibility, open_at, current_terms
from .driver_activity import group_signals, summarize, calibrate
from .counts import measured, evidence_data
from .security import admin, current_user, digest, hash_password, verify_password


@asynccontextmanager
async def lifespan(app):
    # PostgreSQL schemas are always managed by Alembic, never create_all.
    if engine.dialect.name == 'sqlite':
        Base.metadata.create_all(engine)
    with SessionLocal() as db:
        management.initialize(db)
    async def retention_loop():
        while True:
            await asyncio.sleep(300)
            try:
                await run_in_threadpool(retention_sweep)
            except Exception:
                logging.getLogger(__name__).exception('Scheduled retention sweep failed; retrying on next interval')
    await run_in_threadpool(retention_sweep)
    async def source_loop():
        while True:
            try:
                await live.refresh_region()
            except Exception:
                logging.getLogger(__name__).exception('Nagpur map refresh failed')
            try:
                await facilities.refresh_all()
            except Exception:
                logging.getLogger(__name__).exception("Facility source checks failed")
            try:
                await live.refresh_known_maps()
            except Exception:
                logging.getLogger(__name__).exception("Daily map refresh failed")
            await asyncio.sleep(facilities.PRICE_INTERVAL)
    task = asyncio.create_task(retention_loop())
    # Secondary API processes still enforce retention but must not double poll.
    pollers = [] if os.getenv("DISABLE_PROVIDER_POLLING") == "1" else [
        asyncio.create_task(tomtom.loop()), asyncio.create_task(source_loop())]
    try:
        yield
    finally:
        for worker in pollers:
            worker.cancel()
            with suppress(asyncio.CancelledError):
                await worker
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


def retention_sweep():
    with SessionLocal() as db:
        prune(db)
        db.execute(delete(Session).where(Session.expires <= time.time()))
        db.execute(delete(Arrival).where(Arrival.timestamp < (now()-timedelta(days=30)).isoformat()))
        db.execute(delete(CommunityOutcome).where(CommunityOutcome.timestamp < (now()-timedelta(days=30)).isoformat()))
        db.commit()


class RedactAccessQueries(logging.Filter):
    """Search query strings may contain precise coordinates; never log them."""
    def filter(self, record):
        if isinstance(record.args, tuple) and len(record.args) == 5:
            args = list(record.args)
            args[2] = str(args[2]).split('?')[0]
            record.args = tuple(args)
        return True


logging.getLogger('uvicorn.access').addFilter(RedactAccessQueries())


app = FastAPI(title='FindMYPark', version='0.1.0', lifespan=lifespan)
app.include_router(inventory.router)
app.include_router(sources.router)
app.include_router(facilities.router)
app.include_router(occupancy_feed.router)
app.include_router(bookings.router)
app.include_router(operators.router)
app.include_router(management.router)
app.include_router(lanes.router)
app.include_router(parking_preview.router)
requests = defaultdict(deque)
raster_lock = asyncio.Lock()


@app.middleware('http')
async def guard(request: Request, call_next):
    try:
        length = int(request.headers.get('content-length', '0'))
    except ValueError:
        return JSONResponse({'error': {'code': 400, 'message': 'Invalid Content-Length'}}, 400)
    if length < 0 or length > 65536:
        return JSONResponse({'error': {'code': 413, 'message': 'Request too large'}}, 413)
    if request.method not in ('GET', 'HEAD', 'OPTIONS'):
        origin = request.headers.get('origin')
        if origin and origin not in os.getenv('APP_ORIGIN', 'http://localhost:3000,http://127.0.0.1:3000').split(','):
            return JSONResponse({'error': {'code': 403, 'message': 'Origin not permitted'}}, 403)
    if request.method in ('POST', 'PUT', 'PATCH'):
        raw = bytearray()
        async for chunk in request.stream():
            raw.extend(chunk)
            if len(raw) > 65536:
                return JSONResponse({'error': {'code': 413, 'message': 'Request too large'}}, 413)
        request._body = bytes(raw)
    key = request.client.host if request.client else 'unknown'
    bucket = requests[key]
    at = time.monotonic()
    while bucket and bucket[0] < at-60:
        bucket.popleft()
    if len(bucket) >= int(os.getenv('RATE_LIMIT', '120')):
        return JSONResponse({'error': {'code': 429, 'message': 'Rate limit exceeded'}}, 429)
    bucket.append(at)
    # Bound keys; production multi-worker installations require a shared limiter.
    if len(requests) > 10000:
        for k in list(requests):
            if not requests[k] or requests[k][-1] < at-60:
                del requests[k]
    response = await call_next(request)
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Cache-Control'] = 'no-store'
    return response


@app.exception_handler(HTTPException)
async def error_handler(request, exc):
    return JSONResponse({'error': {'code': exc.status_code, 'message': exc.detail}}, exc.status_code)


@app.exception_handler(RequestValidationError)
async def validation_handler(request, exc):
    # Do not echo credentials or raw location in validation errors.
    return JSONResponse({'error': {'code': 422, 'message': 'Invalid request', 'fields': [str(e['loc']) for e in exc.errors()]}}, 422)


def audit(db, actor, action, resource):
    db.add(Audit(actor=actor.id, action=action, resource=resource, timestamp=now().isoformat()))


def zone_payload(db, zone, at=None, signals=None):
    at = at or now()
    auth = db.scalar(select(Authorization).where(Authorization.zone_id == zone.id))
    capacity = db.get(Capacity, zone.id)
    observations = db.scalars(select(Observation).where(Observation.zone_id == zone.id)).all()
    observations.sort(key=lambda o:(parse_time(o.acquired_at),parse_time(o.ingested_at),o.id),reverse=True)
    measured_evidence = {e.observation_id:e for e in db.scalars(select(CountEvidence).where(
        CountEvidence.observation_id.in_([o.id for o in observations[:100]])))}
    counts = measured(capacity,observations,{k:v for k,v in measured_evidence.items() if v},at)
    terms_record = db.get(ParkingTerms, zone.id)
    terms = current_terms(terms_record.terms if terms_record else None, at)
    profile_record = db.get(ZoneProfile, zone.id)
    profile = profile_record.data if profile_record else None
    pricing_label = 'Unknown — no verified tariff'
    if terms and terms['price_kind'] == 'free':
        pricing_label = 'Verified free · ' + terms['access'].replace('_', ' ')
    elif terms and terms['price_kind'] == 'paid':
        pricing_label = f"INR {terms['amount']:g} / {terms['unit']} · {terms['access'].replace('_', ' ')}"
    restricted = bool(terms and terms['access'] in ('private', 'reserved', 'restricted', 'prohibited'))
    eligible = bool(auth and legal(zone, auth, zone.vehicles[0], at) and not restricted)
    activity=None
    if zone.mode=='live':
        can_estimate=eligible and eligibility(zone,auth,profile,zone.vehicles[0],at)[0]
        baseline=next((o for o in observations if o.acquired_at==counts['observed_at']),None)
        activity=summarize((signals if signals is not None else group_signals(db,at))[zone.id],counts if can_estimate else None,baseline)
        calibrate(activity,[measured_evidence.get(o.id) for o in observations[:100]
                            if capacity and o.id in measured_evidence and measured_evidence[o.id].data.get('capacity_verified_at')==capacity.verified_at])
        if can_estimate and baseline and counts['status']=='fresh':
            counts['bays']=measured_evidence[baseline.id].data.get('bays')
            if counts['bays']:
                activity['estimate']=None
    return {'driver_activity':activity,'id': zone.id, 'name': zone.name, 'mode': zone.mode, 'label': 'SIMULATED' if zone.mode == 'demo' else 'LIVE INVENTORY',
            'lat': zone.lat, 'lon': zone.lon, 'vehicles': zone.vehicles,
            'legal_status': terms['access'] if restricted else 'approved' if eligible else (auth.status if auth and auth.status != 'approved' else 'unverified_or_expired'),
            'authorization': {'source': auth.source, 'valid_until': auth.valid_until, 'verified_at': auth.verified_at} if auth else None,
            'evidence_reference': profile.get('evidence_reference') if profile else None,
            'access': profile.get('access', 'unknown') if profile else 'unknown',
            'opening_hours': profile.get('hours') if profile else None,
            'open_now': open_at(profile.get('hours'), at) if profile else None,
            'updated_at': profile.get('updated_at') if profile else None,
            'archived': bool(profile and profile.get('deleted')),
            'capacity': capacity.spaces if capacity else None, 'capacity_source': capacity.source if capacity else None,
            'pricing': terms, 'pricing_label': pricing_label, 'operating_hours': terms['operating_hours'] if terms else 'Unknown',
            'counts': counts,
            'availability_state': ('Likely full' if counts['remaining']==0 else 'Limited availability' if counts['remaining']/counts['capacity']<=.2 else 'Likely available') if counts['status']=='fresh' else 'Unknown',
            'occupancy': estimate(capacity, observations, at)}


@app.get('/api/v1/health')
def health(db: DB = Depends(get_db)):
    db.execute(text('SELECT 1'))
    return {'status': 'ok', 'database': db.bind.dialect.name, 'pilot_ready': False}


@app.post('/api/v1/driver-session')
def driver_session(request: Request, response: Response, db: DB = Depends(get_db)):
    """Reuse a valid session or allocate a private, unprivileged browser identity."""
    response.headers['Cache-Control'] = 'no-store'
    name = os.getenv('SESSION_COOKIE_NAME', 'fmp_session')
    token = request.cookies.get(name)
    session = db.get(Session, digest(token)) if token else None
    if session and session.expires > time.time():
        user = db.get(User, session.user_id)
        if user:
            return {'admin': user.admin, 'guest': user.password == '!'}
    user = User(email=f'{secrets.token_hex(24)}@guest.invalid', password='!', admin=False)
    db.add(user)
    db.flush()
    token = secrets.token_urlsafe(32)
    lifetime = 90*86400
    db.add(Session(token_hash=digest(token), user_id=user.id, expires=time.time()+lifetime))
    db.commit()
    response.set_cookie(name, token, httponly=True, secure=os.getenv('COOKIE_SECURE','false')=='true',
                        samesite='strict', max_age=lifetime)
    return {'admin': False, 'guest': True}


@app.post('/api/v1/auth/register', status_code=201)
def register(body: Credentials, db: DB = Depends(get_db)):
    if body.email.lower().endswith('@guest.invalid') or body.email.lower() == 'demo@findmypark.example':
        raise HTTPException(409, 'Reserved preview address')
    user = User(email=body.email.lower(), password=hash_password(body.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'Account cannot be registered')
    return {'id': user.id, 'email': user.email}


@app.post('/api/v1/auth/login')
def login(body: Credentials, response: Response, request: Request, db: DB = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if not user or user.password == '!' or not verify_password(body.password, user.password):
        raise HTTPException(401, 'Invalid credentials')
    token = secrets.token_urlsafe(32)
    db.add(Session(token_hash=digest(token), user_id=user.id, expires=time.time()+86400))
    db.commit()
    response.set_cookie(os.getenv('SESSION_COOKIE_NAME', 'fmp_session'), token, httponly=True, secure=os.getenv('COOKIE_SECURE', 'false') == 'true', samesite='strict', max_age=86400)
    return {'id': user.id, 'email': user.email, 'admin': user.admin}


@app.get('/api/v1/auth/me')
def me(user: User = Depends(current_user)):
    return {'id': user.id, 'email': user.email, 'admin': user.admin}


@app.post('/api/v1/auth/logout', status_code=204)
def logout(request: Request, response: Response, db: DB = Depends(get_db)):
    token = request.cookies.get(os.getenv('SESSION_COOKIE_NAME', 'fmp_session'))
    if token:
        session=db.get(Session,digest(token))
        if session:
            db.execute(delete(ExternalCache).where(ExternalCache.key=='tracker:'+session.user_id))
        db.execute(delete(Session).where(Session.token_hash == digest(token)))
        db.commit()
    response.delete_cookie(os.getenv('SESSION_COOKIE_NAME', 'fmp_session'))


@app.get('/api/v1/parking-zones')
def zones(mode: Literal['live', 'demo'] = 'live', limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0), db: DB = Depends(get_db)):
    query = select(Zone).where(Zone.mode == mode).order_by(Zone.id).offset(offset).limit(limit)
    return {'items': [zone_payload(db, z) for z in db.scalars(query)], 'mode': mode, 'limit': limit, 'offset': offset}


@app.get('/api/v1/parking-zones/nearby')
def nearby(lat: float = Query(ge=-90, le=90), lon: float = Query(ge=-180, le=180), radius_m: float = Query(5000, gt=0, le=50000), mode: Literal['live', 'demo'] = 'live', db: DB = Depends(get_db)):
    if db.bind.dialect.name == 'postgresql':
        rows = db.execute(text('SELECT id FROM parking_zones WHERE mode=:mode AND ST_DWithin(location, ST_SetSRID(ST_MakePoint(:lon,:lat),4326)::geography,:radius)'), {'mode': mode, 'lat': lat, 'lon': lon, 'radius': radius_m})
        candidates = [db.get(Zone, r.id) for r in rows]
    else:
        candidates = db.scalars(select(Zone).where(Zone.mode == mode)).all()
    results = []
    at=now()
    signals=group_signals(db,at)
    for zone in candidates:
        distance = distance_m(lat, lon, zone.lat, zone.lon)
        if distance <= radius_m:
            results.append({**zone_payload(db, zone,at,signals), 'distance_m': round(distance)})
    return {'items': sorted(results, key=lambda z: (z['distance_m'], z['id'])), 'distance_kind': 'straight-line; not route distance'}


@app.get('/api/v1/parking-zones/{zone_id}')
def detail(zone_id: str, mode: Literal['live', 'demo'] = 'live', db: DB = Depends(get_db)):
    zone = db.get(Zone, zone_id)
    if not zone or zone.mode != mode:
        raise HTTPException(404, 'Zone not found in this data namespace')
    return zone_payload(db, zone)


@app.get('/api/v1/occupancy/{zone_id}')
def occupancy(zone_id: str, mode: Literal['live', 'demo'] = 'live', db: DB = Depends(get_db)):
    return detail(zone_id, mode, db)['occupancy']


@app.post('/api/v1/recommendations')
async def recommend(body: Recommend, db: DB = Depends(get_db)):
    at = now()
    candidates = db.scalars(select(Zone).where(Zone.mode == body.mode)).all()
    results = []
    for zone in candidates:
        auth = db.scalar(select(Authorization).where(Authorization.zone_id == zone.id))
        terms_record = db.get(ParkingTerms, zone.id)
        if terms_record and terms_record.terms['valid_until'] > at.isoformat() and terms_record.terms['access'] in ('private', 'reserved', 'restricted', 'prohibited'):
            continue
        profile_record = db.get(ZoneProfile, zone.id)
        allowed, eligibility_reason = eligibility(zone, auth, profile_record.data if profile_record else None, body.vehicle, at, body.customer)
        if not allowed:
            continue
        lane = lanes.lane_info(profile_record, at)
        if body.lane and (body.mode != 'live' or not lane or profile_record.data.get('access') != 'public'
                          or body.lane not in ('All lanes', lane['district'])):
            continue
        distance = distance_m(body.lat, body.lon, zone.lat, zone.lon)
        if distance > body.radius_m:
            continue
        payload = zone_payload(db, zone, at)
        if lane:
            payload['lane'] = lane
        terms = payload['pricing']
        if body.price != 'any' and (terms['price_kind'] if terms else 'unknown') != body.price:
            continue
        if body.access != 'any' and payload['access'] != body.access:
            continue
        if body.mode=='live' and payload['counts']['status']=='fresh' and payload['counts']['remaining']==0:
            continue
        occ = payload['occupancy']
        state_filter = {'likely_available':'Likely available','limited':'Limited availability','full':'Likely full','unknown':'Unknown'}
        if body.availability != 'any' and (payload['availability_state'] if body.mode=='live' else occ['state']) != state_filter[body.availability]:
            continue
        # Unknown vacancy contributes nothing; it never becomes an available space.
        score = .4*(occ['vacancy_probability'] or 0) + .3*(occ['confidence'] or 0) + .3*(1-distance/body.radius_m)
        results.append({**payload, 'score': round(score, 6), 'distance_m': round(distance),
                        'reason': [eligibility_reason, 'Vehicle compatible', 'Straight-line distance used; route and tariff not scored',
                                   'Availability unknown' if occ['state'] == 'Unknown' else 'Uncalibrated counted-observation baseline']})
    results.sort(key=lambda r: (r['distance_m'], r['id']) if body.sort != 'recommendation' else (-r['score'], r['id']))
    candidate_count = len(results)
    route_limited = body.walking_limit_m is not None or body.sort == 'route_convenience'
    route_failures = 0
    if route_limited:
        evaluated = []
        for item in results[:5]:
            try:
                walking = await live.public_route(db, 'walking', [item['lat'], item['lon']], [body.lat, body.lon])
                if walking['status'] != 'available':
                    route_failures += 1
                    continue
                item['walking_distance_m'] = walking['route']['distance']
                item['walking_duration_s'] = walking['route']['duration']
                if body.walking_limit_m is not None and item['walking_distance_m'] > body.walking_limit_m:
                    continue
                if body.sort == 'route_convenience':
                    driving = await live.public_route(db, 'driving', [body.lat, body.lon], [item['lat'], item['lon']])
                    if driving['status'] != 'available':
                        route_failures += 1
                        continue
                    item['driving_distance_m'] = driving['route']['distance']
                    item['driving_duration_s'] = driving['route']['duration']
                item['reason'].append('Actual routing-provider walking distance used; no live traffic')
                evaluated.append(item)
            except (httpx.HTTPError, ValueError, KeyError, TypeError):
                route_failures += 1
        results = evaluated
        if body.sort == 'route_convenience':
            results.sort(key=lambda r: (r['walking_duration_s']+r['driving_duration_s'],r['id']))
    returned = results[:50]
    return {'items': returned, 'total': len(returned), 'eligible_before_route_filter': candidate_count, 'mode': body.mode,
            'message': None if returned else 'No verified compatible parking found for the selected access, hours and filters',
            'route_failures': route_failures,
            'coverage': 'Route filters evaluate at most the 5 nearest eligible records; unavailable routes are excluded.' if route_limited else None,
            'weights': {'vacancy': .4, 'evidence': .3, 'straight_line_distance': .3}, 'ranking_version': 'stage-a-v2'}


@app.post('/api/v1/admin/parking-zones', status_code=201)
def create_zone(body: ZoneInput, user: User = Depends(admin), db: DB = Depends(get_db)):
    zone = Zone(name=body.name, lat=body.lat, lon=body.lon, mode=body.mode, vehicles=body.vehicles)
    db.add(zone)
    db.flush()
    db.add(Authorization(zone_id=zone.id, status=body.legal_status, source=body.source,
                         verified_at=body.verified_at.astimezone(now().tzinfo).isoformat(), valid_until=body.valid_until.astimezone(now().tzinfo).isoformat()))
    if body.capacity is not None:
        db.add(Capacity(zone_id=zone.id, spaces=body.capacity, source=body.capacity_source, verified_at=body.verified_at.isoformat()))
    audit(db, user, 'create_zone', zone.id)
    db.commit()
    return zone_payload(db, zone)


@app.post('/api/v1/admin/parking-zones/{zone_id}/observations', status_code=201)
def count(zone_id: str, body: CountInput, user: User = Depends(admin), db: DB = Depends(get_db)):
    zone = db.get(Zone, zone_id)
    capacity = db.get(Capacity, zone_id)
    if not zone:
        raise HTTPException(404, 'Zone not found')
    if not capacity or body.occupied > capacity.spaces:
        raise HTTPException(422, 'Count requires verified capacity and must not exceed it')
    observation = Observation(zone_id=zone_id, occupied=body.occupied, acquired_at=body.acquired_at.astimezone(now().tzinfo).isoformat(),
                              ingested_at=now().isoformat(), source=body.source, license=body.license, reliability=body.reliability)
    db.add(observation)
    db.flush()
    db.add(CountEvidence(observation_id=observation.id,data=evidence_data(capacity,'administrator_counted_snapshot')))
    audit(db, user, 'record_count', zone_id)
    db.commit()
    return {'id': observation.id, 'evidence_kind': 'administrator-supplied counted observation'}


@app.get('/api/v1/mobility/consent')
def consent_status(user: User = Depends(current_user), db: DB = Depends(get_db)):
    consent = db.get(Consent, user.id)
    return {'granted': bool(consent and consent.granted), 'retention_hours': 24}


@app.post('/api/v1/mobility/consent')
def consent(body: ConsentInput, user: User = Depends(current_user), db: DB = Depends(get_db)):
    record = db.get(Consent, user.id)
    if not record:
        record = Consent(user_id=user.id)
        db.add(record)
    record.granted = body.granted
    record.updated = now().isoformat()
    if not body.granted:
        db.execute(delete(ExternalCache).where(ExternalCache.key.in_(['signal:'+user.id,'tracker:'+user.id,'discovery:'+user.id,'bayvote:'+user.id])))
        db.execute(delete(Mobility).where(Mobility.user_id == user.id))
    audit(db, user, 'grant_consent' if body.granted else 'revoke_consent', user.id)
    db.commit()
    return {'granted': body.granted, 'retention_hours': 24, 'raw_events_deleted': not body.granted}


def prune(db):
    for prefix, days in [('bayvote:%', 1), ('baygrid:%', 30)]:
        db.execute(delete(ExternalCache).where(ExternalCache.key.like(prefix),
                   ExternalCache.fetched_at <= (now()-timedelta(days=days)).isoformat()))
    db.execute(delete(ExternalCache).where(ExternalCache.key.like('discovery:%'),
               ExternalCache.fetched_at <= (now()-timedelta(hours=24)).isoformat()))
    db.execute(delete(ExternalCache).where(ExternalCache.key.like('tracker:%'),ExternalCache.fetched_at<(now()-timedelta(hours=8)).isoformat()))
    cutoff=(now()-timedelta(minutes=10)).isoformat()
    db.execute(delete(ExternalCache).where(ExternalCache.key.like('signal:%'),ExternalCache.fetched_at<cutoff))
    for row in db.scalars(select(ExternalCache).where(ExternalCache.key.like('signal:%'))):
        events=row.payload.get('transitions',[])
        if events and events[0]['at']<=cutoff:
            # Avoid overwriting a concurrent arrival while deleting expired history.
            from sqlalchemy import update
            payload={**row.payload,'transitions':[e for e in events if e['at']>cutoff]}
            db.execute(update(ExternalCache).where(ExternalCache.key==row.key,
                       ExternalCache.fetched_at==row.fetched_at).values(payload=payload))
    db.execute(delete(Mobility).where(Mobility.timestamp < (now()-timedelta(hours=24)).isoformat()))


@app.post('/api/v1/mobility/events', status_code=201)
def event(body: Event, user: User = Depends(current_user), db: DB = Depends(get_db)):
    consent_record = db.get(Consent, user.id)
    if not consent_record or not consent_record.granted:
        raise HTTPException(403, 'Explicit mobility consent required')
    prune(db)
    existing = db.get(Mobility, str(body.id))
    if existing:
        if existing.user_id != user.id:
            raise HTTPException(409, 'Event ID conflict')
        return {'id': existing.id, 'duplicate': True, 'classification': existing.classification}
    previous = db.scalar(select(Mobility).where(Mobility.user_id == user.id).order_by(Mobility.timestamp.desc()))
    record = Mobility(id=str(body.id), user_id=user.id, timestamp=body.timestamp.astimezone(now().tzinfo).isoformat(),
                      lat=body.lat, lon=body.lon, accuracy=body.accuracy, classification='pending')
    record.classification = movement(previous, record)
    zone = db.get(Zone, str(body.zone_id)) if body.zone_id else None
    if body.zone_id and (not zone or zone.mode != 'live'):
        raise HTTPException(422, 'Movement context must reference a real inventory record, not a fictional or community-map ID')
    db.add(record)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'Concurrent duplicate event; retry safely')
    if zone:
        distance = distance_m(record.lat, record.lon, zone.lat, zone.lon)
        stationary_seconds = 0
        kind = 'outside_point_geofence_unconfirmed'
        if record.accuracy > 30 or 'uncertain movement' in record.classification:
            kind = 'uncertain_poor_accuracy'
        elif distance <= 60:
            kind = 'near_parking_point_unconfirmed'
            recent = db.scalars(select(Mobility).where(Mobility.user_id == user.id, Mobility.id != record.id, Mobility.timestamp >= (body.timestamp-timedelta(minutes=10)).astimezone(now().tzinfo).isoformat(), Mobility.timestamp < record.timestamp).order_by(Mobility.timestamp.desc())).all()
            last_time = body.timestamp
            for point in recent:
                evidence = db.get(MobilityEvidence, point.id)
                if not evidence or evidence.zone_id != zone.id or point.accuracy > 30 or distance_m(point.lat,point.lon,record.lat,record.lon) > 30 or (last_time-parse_time(point.timestamp)).total_seconds() > 120:
                    break
                stationary_seconds = (body.timestamp-parse_time(point.timestamp)).total_seconds()
                last_time = parse_time(point.timestamp)
            if stationary_seconds >= 180:
                kind = 'possible_parking_arrival_unconfirmed'
        elif previous and previous.accuracy <= 30 and distance > 120 and distance_m(previous.lat,previous.lon,zone.lat,zone.lon) <= 60:
            kind = 'possible_geofence_departure_unconfirmed'
        db.add(MobilityEvidence(event_id=record.id, zone_id=zone.id, evidence={'classification':kind,'stationary_seconds':stationary_seconds,'distance_to_zone_point_m':round(distance),'accuracy_m':record.accuracy,'geofence_kind':'60 m around inventory point, not a mapped parking bay','occupancy_changed':False}))
        record.classification += '; ' + kind
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'Concurrent duplicate event; retry safely')
    return {'id': record.id, 'classification': record.classification, 'occupancy_changed': False}


@app.get('/api/v1/mobility/events')
def events(user: User = Depends(current_user), db: DB = Depends(get_db)):
    prune(db)
    db.commit()
    return {'items': [{'id': e.id, 'timestamp': e.timestamp, 'classification': e.classification} for e in db.scalars(
        select(Mobility).where(Mobility.user_id == user.id).order_by(Mobility.timestamp.desc()).limit(100))]}


@app.delete('/api/v1/mobility/events', status_code=204)
def delete_events(user: User = Depends(current_user), db: DB = Depends(get_db)):
    db.execute(delete(ExternalCache).where(ExternalCache.key.in_(['signal:'+user.id,'tracker:'+user.id,'discovery:'+user.id,'bayvote:'+user.id])))
    db.execute(delete(Mobility).where(Mobility.user_id == user.id))
    db.commit()


@app.post('/api/v1/feedback', status_code=201)
def feedback(body: FeedbackInput, user: User = Depends(current_user), db: DB = Depends(get_db)):
    if not db.get(Zone, str(body.zone_id)):
        raise HTTPException(404, 'Zone not found')
    recent = db.scalar(select(Feedback).where(Feedback.user_id == user.id, Feedback.zone_id == str(body.zone_id),
        Feedback.category == body.category, Feedback.timestamp > (now()-timedelta(minutes=10)).isoformat()))
    if recent:
        raise HTTPException(409, 'Similar report already received recently')
    report = Feedback(user_id=user.id, zone_id=str(body.zone_id), category=body.category, message=body.message, timestamp=now().isoformat())
    db.add(report)
    db.commit()
    return {'id': report.id, 'status': 'unverified', 'message': 'Report stored for review; availability unchanged'}


@app.get('/api/v1/feedback/my')
def my_feedback(user: User = Depends(current_user), db: DB = Depends(get_db)):
    return {'items': [{'id': f.id, 'zone_id': f.zone_id, 'category': f.category, 'message': f.message, 'status': f.status} for f in db.scalars(select(Feedback).where(Feedback.user_id == user.id).limit(100))]}


@app.get('/api/v1/admin/overview')
def overview(user: User = Depends(admin), db: DB = Depends(get_db)):
    return {'live_zones': db.scalar(select(func.count()).select_from(Zone).where(Zone.mode == 'live')),
            'demo_zones': db.scalar(select(func.count()).select_from(Zone).where(Zone.mode == 'demo')),
            'model_status': 'Uncalibrated baseline only; no field accuracy established',
            'routing': {'driving': 'configured endpoint' if os.getenv('OSRM_DRIVING_URL') else 'FOSSGIS public car service', 'walking': 'configured endpoint' if os.getenv('OSRM_WALKING_URL') else 'FOSSGIS public foot service'},
            'traffic': 'not connected', 'pilot_ready': False}


@app.get('/api/v1/admin/audit-logs')
def logs(user: User = Depends(admin), db: DB = Depends(get_db)):
    return {'items': [{'action': a.action, 'resource': a.resource, 'timestamp': a.timestamp} for a in db.scalars(select(Audit).order_by(Audit.timestamp.desc()).limit(100))]}


@app.get('/api/v1/imagery/providers')
def providers():
    return {'items': [{'name': 'Copernicus CDSE STAC', 'status': 'adapter implemented; catalogue access only',
                       'resolution_m': 10, 'individual_bays_supported': False, 'raster_processing': 'catalogue metadata only'},
                      {'name': 'Earth Search / Copernicus Sentinel-2', 'status': 'real raster retrieval verified', 'resolution_m': 10, 'individual_bays_supported': False, 'raster_processing': 'bounded RGB COG AOI, provenance, quality checks and preview'},
                      {'name': 'Licensed local high-resolution GeoTIFF', 'status': 'operator CLI available; no real licensed input or trained model supplied', 'individual_bays_supported': False, 'raster_processing': 'ONNX visual candidate interface; no model configured by default'}]}


@app.post('/api/v1/imagery/search')
async def imagery(body: ImagerySearch, user: User = Depends(admin), db: DB = Depends(get_db)):
    try:
        items = await adapters.imagery_search(body.bbox, body.days)
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        raise HTTPException(503, 'Imagery catalogue unavailable or invalid; no synthetic fallback')
    for item in items:
        db.merge(Imagery(id=item['id'], metadata_json=item))
    audit(db, user, 'imagery_search', 'CDSE catalogue')
    db.commit()
    return {'items': items, 'raster_downloaded': False}


@app.post('/api/v1/imagery/process', status_code=201)
async def process_imagery(body: RasterSearch, user: User = Depends(admin), db: DB = Depends(get_db)):
    if raster_lock.locked():
        raise HTTPException(429, 'A raster job is already running; retry later')
    job = ImageryJob(actor=user.id, status='running', created_at=now().isoformat(), result={})
    db.add(job)
    db.commit()
    await raster_lock.acquire()
    try:
        source, metadata = await imagery_pipeline.sentinel_scene(body.bbox, body.days)
        result = await run_in_threadpool(imagery_pipeline.process_raster, source, metadata, body.bbox)
        job.status = result['status']
        job.result = result
    except Exception:
        logging.getLogger(__name__).exception('Raster processing failed for job %s', job.id)
        job.status = 'failed'
        job.result = {'reason': 'Imagery unavailable, invalid, or processing failed. No parking or vacancy result generated.'}
    finally:
        raster_lock.release()
    audit(db, user, 'imagery_process', job.id)
    db.commit()
    return {'id': job.id, 'status': job.status, 'result': job.result}


@app.get('/api/v1/imagery/jobs')
def imagery_jobs(user: User = Depends(admin), db: DB = Depends(get_db)):
    return {'items': [{'id': j.id, 'status': j.status, 'created_at': j.created_at} for j in db.scalars(select(ImageryJob).order_by(ImageryJob.created_at.desc()).limit(30))]}


@app.get('/api/v1/imagery/jobs/{job_id}')
def imagery_job(job_id: str, user: User = Depends(admin), db: DB = Depends(get_db)):
    job = db.get(ImageryJob, job_id)
    if not job:
        raise HTTPException(404, 'Imagery job not found')
    return {'id': job.id, 'status': job.status, 'created_at': job.created_at, 'result': job.result}


@app.get('/api/v1/imagery/candidates')
def imagery_candidates(user: User = Depends(admin), db: DB = Depends(get_db)):
    features = []
    for job in db.scalars(select(ImageryJob).where(ImageryJob.status == 'processed_visual_candidates').order_by(ImageryJob.created_at.desc()).limit(30)):
        for feature in job.result.get('candidates', []):
            features.append({**feature, 'properties': {**feature['properties'], 'job_id': job.id, 'acquired_at': job.result['acquired_at']}})
    return {'type': 'FeatureCollection', 'features': features, 'recommendation_eligible': False}


@app.get('/api/v1/imagery/{image_id}')
def imagery_detail(image_id: str, user: User = Depends(admin), db: DB = Depends(get_db)):
    record = db.get(Imagery, image_id)
    if not record:
        raise HTTPException(404, 'Imagery metadata not found')
    return record.metadata_json


@app.post('/api/v1/routes/{mode}')
async def routes(mode: Literal['driving', 'walking'], body: RouteInput, db: DB = Depends(get_db)):
    try:
        return await live.public_route(db,mode,[body.start.lat,body.start.lon],[body.end.lat,body.end.lon])
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        raise HTTPException(503, 'Road directions are temporarily unavailable. Please try again.')


@app.post('/api/v1/geo/search')
async def place_search(body: 'PlaceSearch', db: DB = Depends(get_db)):
    try:
        return await live.geocode(db,body.query,body.lat,body.lon)
    except (httpx.HTTPError,ValueError,KeyError,TypeError):
        raise HTTPException(503,'Destination search provider unavailable. Retry or use current location / coordinates.')


@app.post('/api/v1/discovery/parking')
async def discover_parking(body: Recommend, db: DB = Depends(get_db)):
    if body.mode != 'live':
        raise HTTPException(422,'Live discovery cannot be used for fictional demo records')
    try:
        result=await live.parking(db,body.lat,body.lon,body.radius_m,body.vehicle)
        result['items'].extend(venues.nearby(db,body.lat,body.lon,body.radius_m,body.vehicle))
        result['items'].extend(nagpur_places.nearby(body.lat,body.lon,body.radius_m,body.vehicle))
        result['items'].sort(key=lambda z:z['distance_m'])
        groups=group_signals(db,now())
        for item in result['items']:
            if item['name'].startswith('Parking area ') and not item.get('official_name'):
                item['name']='Unnamed parking · '+format(item['lat'],'.4f')+', '+format(item['lon'],'.4f')
            item['driver_activity']=summarize(groups[item['id']])
        return result
    except (httpx.HTTPError,ValueError,KeyError,TypeError):
        raise HTTPException(503,'Map source unavailable and no cached coverage exists here. This does not mean there is no parking.')


@app.put('/api/v1/admin/parking-zones/{zone_id}/terms')
def set_terms(zone_id: str, body: TermsInput, user: User = Depends(admin), db: DB = Depends(get_db)):
    zone = db.get(Zone, zone_id)
    if not zone or zone.mode != 'live':
        raise HTTPException(404, 'Live zone not found')
    db.merge(ParkingTerms(zone_id=zone_id, terms={**body.model_dump(mode='json'), 'verified_at': body.verified_at.astimezone(now().tzinfo).isoformat(), 'valid_until': body.valid_until.astimezone(now().tzinfo).isoformat()}))
    audit(db, user, 'verify_pricing_access', zone_id)
    db.commit()
    return zone_payload(db, zone)


@app.post('/api/v1/parking-zones/{zone_id}/arrivals', status_code=201)
def arrival(zone_id: str, body: ArrivalInput, user: User = Depends(current_user), db: DB = Depends(get_db)):
    zone = db.get(Zone, zone_id)
    if not zone:
        mapped = None
        for snapshot in db.scalars(select(ExternalCache).where(ExternalCache.key.like('osm-map:%'))):
            mapped = next((item for item in snapshot.payload.get('items',[]) if item.get('id') == zone_id), None)
            if mapped:
                break
        if not mapped:
            raise HTTPException(404, 'Known parking map record not found')
        previous = db.scalar(select(CommunityOutcome).where(CommunityOutcome.user_id == user.id, CommunityOutcome.place_id == zone_id).order_by(CommunityOutcome.timestamp.desc()))
        if previous and previous.outcome == body.outcome and parse_time(previous.timestamp) > now()-timedelta(minutes=5):
            return {'id':previous.id,'duplicate':True,'occupancy_changed':False}
        if body.outcome == 'left':
            parked = db.scalar(select(CommunityOutcome).where(CommunityOutcome.user_id == user.id, CommunityOutcome.place_id == zone_id, CommunityOutcome.outcome.in_(['parked','left'])).order_by(CommunityOutcome.timestamp.desc()))
            if not parked or parked.outcome != 'parked':
                raise HTTPException(409,'Confirm your parking report before departure')
        report = CommunityOutcome(user_id=user.id,place_id=zone_id,outcome=body.outcome,timestamp=now().isoformat(),source_snapshot={k:mapped.get(k) for k in ['id','name','lat','lon','source','source_url','source_updated_at','license']})
        db.add(report)
        db.commit()
        return {'id':report.id,'verification_status':'unverified_community_map_report','occupancy_changed':False,'message':'Your report was recorded against the community map record. Parking permission and total vacancy remain unverified.'}
    recent = db.scalar(select(Arrival).where(Arrival.user_id == user.id, Arrival.zone_id == zone_id, Arrival.timestamp > (now()-timedelta(minutes=5)).isoformat()).order_by(Arrival.timestamp.desc()))
    if recent and recent.outcome == body.outcome:
        return {'id': recent.id, 'duplicate': True, 'occupancy_changed': False}
    if body.outcome == 'left':
        previous = db.scalar(select(Arrival).where(Arrival.user_id == user.id, Arrival.zone_id == zone_id, Arrival.outcome.in_(['parked','left'])).order_by(Arrival.timestamp.desc()))
        if not previous or previous.outcome != 'parked':
            raise HTTPException(409, 'No active self-reported parking session exists here. Confirm parking before reporting departure.')
    event = Arrival(user_id=user.id, zone_id=zone_id, outcome=body.outcome, timestamp=now().isoformat())
    db.add(event)
    db.commit()
    return {'id': event.id, 'outcome': event.outcome, 'verification_status': 'user_reported_unverified', 'occupancy_changed': False,
            'message': 'Your outcome was recorded. It does not establish a measured vacant or occupied bay.'}


@app.get('/api/v1/parking-zones/{zone_id}/community-signals')
def community_signals(zone_id: str, db: DB = Depends(get_db)):
    zone = db.get(Zone, zone_id)
    if not zone:
        raise HTTPException(404, 'Parking record not found')
    events = db.scalars(select(Arrival).where(Arrival.zone_id == zone_id, Arrival.timestamp > (now()-timedelta(minutes=30)).isoformat()).order_by(Arrival.timestamp.desc())).all()
    latest = {}
    for event in events:
        if event.user_id not in latest:
            latest[event.user_id] = event
    # Do not expose individual users or exact movement times. Suppress small cohorts.
    return {'window_minutes': 30, 'privacy_threshold': 3, 'counts': {outcome: sum(e.outcome == outcome for e in latest.values()) for outcome in ['parked','left','full','inaccessible']} if len(latest) >= 3 else None,
            'evidence_kind': 'unverified voluntary reports; not total occupancy', 'availability': 'Unknown', 'capacity_changed': False}


@app.get('/api/v1/parking-session')
def parking_session(user: User = Depends(current_user), db: DB = Depends(get_db)):
    events = db.scalars(select(Arrival).where(Arrival.user_id == user.id, Arrival.timestamp > (now()-timedelta(days=30)).isoformat(), Arrival.outcome.in_(['parked','left'])).order_by(Arrival.timestamp.desc())).all()
    latest = {}
    for event in events:
        latest.setdefault(event.zone_id, event)
    community = db.scalars(select(CommunityOutcome).where(CommunityOutcome.user_id == user.id, CommunityOutcome.timestamp > (now()-timedelta(days=30)).isoformat(), CommunityOutcome.outcome.in_(['parked','left'])).order_by(CommunityOutcome.timestamp.desc())).all()
    community_latest = {}
    for event in community:
        community_latest.setdefault(event.place_id,event)
    return {'items':[{'zone_id':event.zone_id,'name':db.get(Zone,event.zone_id).name,'reported_at':event.timestamp,'status':'self_reported_parked','evidence_kind':'user confirmation, not independently verified bay occupancy'} for event in latest.values() if event.outcome == 'parked'] + [{'zone_id':event.place_id,'name':event.source_snapshot.get('name',event.place_id),'reported_at':event.timestamp,'status':'self_reported_parked_unverified_place','evidence_kind':'user report; map permission and bay occupancy unverified'} for event in community_latest.values() if event.outcome == 'parked']}


@app.get('/api/v1/integrations/tomtom/status')
def provider_status():
    return dict(tomtom.health)


class DriverSignal(Input):
    zone_id: str
    state: Literal['parked','left']


@app.post('/api/v1/mobility/signals')
def record_signal(body:DriverSignal,user:User=Depends(current_user),db:DB=Depends(get_db)):
    permission=db.get(Consent,user.id)
    if not permission or not permission.granted:
        raise HTTPException(403,'Movement consent required')
    region=live.get_cached(db,live.CITY_KEY,7*86400)
    zone=db.get(Zone,body.zone_id)
    if not ((zone and zone.mode=='live') or (region and any(z['id']==body.zone_id for z in region['items']))):
        raise HTTPException(422,'Unknown parking area')
    # One recent signal per account, no route or coordinates.
    save_signal(db,user.id,body.zone_id,body.state)
    return {'occupancy_changed':False}


@app.get('/api/v1/mobility/signals/{zone_id}')
def signal_summary(zone_id:str,db:DB=Depends(get_db)):
    cutoff=(now()-timedelta(minutes=10)).isoformat()
    rows=db.scalars(select(ExternalCache).where(ExternalCache.key.like('signal:%'),ExternalCache.fetched_at>cutoff))
    states=[row.payload['state'] for row in rows if row.payload['zone_id']==zone_id]
    return {'activity':[state for state in ('parked','left') if states.count(state)>=3]}


def save_signal(db,user_id,zone_id,state):
    key='signal:'+user_id
    old=live.get_cached(db,key,600)
    stamp=now().isoformat()
    if old and old['zone_id']==zone_id and old['state']==state:
        return
    # Retain only transitions for the selected area and the short estimate window.
    cutoff=(now()-timedelta(minutes=10)).isoformat()
    history=old.get('transitions',[]) if old and old['zone_id']==zone_id else []
    transitions=[t for t in history if t['at']>cutoff]
    transitions.append({'state':state,'at':stamp})
    data={'zone_id':zone_id,'state':state,'transitions':transitions}
    live.cache(db,key,data)


@app.post('/api/v1/mobility/tracker/{zone_id}')
def pair_tracker(zone_id:str,user:User=Depends(current_user),db:DB=Depends(get_db)):
    consent=db.get(Consent,user.id)
    if not consent or not consent.granted:
        raise HTTPException(403,'Enable mobility consent in Privacy first')
    zone=db.get(Zone,zone_id)
    if zone and zone.mode=='live':
        site=dict(id=zone.id,lat=zone.lat,lon=zone.lon,name=zone.name)
    else:
        region=live.get_cached(db,live.CITY_KEY,7*86400)
        site=next((z for z in (region or {}).get('items',[]) if z['id']==zone_id),None)
        if not site:
            raise HTTPException(422,'Unknown area')
    token=user.id+'.'+secrets.token_urlsafe(32)
    live.cache(db,'tracker:'+user.id,{'hash':digest(token),'site':{k:site[k] for k in ('id','lat','lon','name')}})
    return {'token':token}


@app.delete('/api/v1/mobility/tracker',status_code=204)
def stop_tracker(user:User=Depends(current_user),db:DB=Depends(get_db)):
    db.execute(delete(ExternalCache).where(ExternalCache.key=='tracker:'+user.id))
    db.commit()


class TrackerUpdate(Input):
    state: Literal['check','parked','left','stop']


@app.post('/api/v1/mobility/background')
def tracker_update(body:TrackerUpdate,request:Request,db:DB=Depends(get_db)):
    token=request.headers.get('authorization','').removeprefix('Bearer ')
    uid=token.partition('.')[0]
    key='tracker:'+uid
    pairing=live.get_cached(db,key,8*3600) if len(uid)==36 else None
    consent=db.get(Consent,uid) if pairing else None
    if not pairing or not secrets.compare_digest(pairing['hash'],digest(token)) or not consent or not consent.granted:
        raise HTTPException(403,'Pairing expired or revoked')
    site=pairing['site']
    if body.state=='stop':
        db.execute(delete(ExternalCache).where(ExternalCache.key==key))
        db.commit()
    elif body.state!='check':
        save_signal(db,uid,site['id'],body.state)
    return {'site':site,'occupancy_changed':False}


class DiscoveryCell(Input):
    y: int
    x: int


@app.post('/api/v1/mobility/discovery')
def discovery_cell(body: DiscoveryCell, user: User = Depends(current_user), db: DB = Depends(get_db)):
    permission = db.get(Consent, user.id)
    if not permission or not permission.granted:
        raise HTTPException(403, 'Movement consent required')
    if not (21000 <= body.y <= 21300 and 78900 <= body.x <= 79300):
        raise HTTPException(422, 'Outside the Nagpur discovery region')
    live.cache(db, 'discovery:' + user.id, body.model_dump())
    return {'recorded': True, 'occupancy_changed': False}


@app.get('/api/v1/admin/discovery')
def discovery_queue(user: User = Depends(admin), db: DB = Depends(get_db)):
    from .learning import review
    return {'items': review(db, now())}


@app.get('/api/v1/parking-zones/{zone_id}/patterns')
def parking_patterns(zone_id: str, response: Response, db: DB = Depends(get_db)):
    from .learning import insights
    response.headers['Cache-Control'] = 'no-store'
    return insights(db, zone_id, now())


class BaySignal(Input):
    zone_id: str
    state: Literal['parked', 'left']
    x: int | None = None
    y: int | None = None


@app.post('/api/v1/mobility/bays')
def bay_signal(body: BaySignal, user: User = Depends(current_user), db: DB = Depends(get_db)):
    from .bays import submit
    if not body.zone_id.startswith('osm-way-') or not body.zone_id[8:].isdigit() or len(body.zone_id) > 32:
        raise HTTPException(422, 'Mapped parking polygon required')
    return submit(db, user.id, body, now())


@app.get('/api/v1/parking-zones/{zone_id}/bays')
def bay_map(zone_id: str, response: Response, db: DB = Depends(get_db)):
    from .bays import learned
    response.headers['Cache-Control'] = 'no-store'
    return {'items': learned(db, zone_id, now())}
