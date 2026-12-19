from datetime import timedelta
from types import SimpleNamespace as NS
from uuid import uuid4
import httpx
import pytest
from sqlalchemy import select
from app.db import Authorization, Capacity, Mobility, User, Zone, ZoneProfile, now
from app.domain import estimate, imagery_task, movement
from app.main import app


def register(client, email='driver@example.test', administrator=False):
    credentials = {'email': email, 'password': 'a-long-test-password'}
    assert client.post('/api/v1/auth/register', json=credentials).status_code == 201
    if administrator:
        with client.factory() as db:
            u = db.scalar(select(User).where(User.email == email))
            u.admin = True
            db.commit()
    assert client.post('/api/v1/auth/login', json=credentials).status_code == 200


def inventory(client, status='approved', mode='live', vehicles=None, expired=False):
    at = now()
    with client.factory() as db:
        z = Zone(name='TEST fixture, not live deployment', mode=mode, lat=21.14, lon=79.08, vehicles=vehicles or ['car'])
        db.add(z)
        db.flush()
        db.add(Authorization(zone_id=z.id, status=status, source='TEST authoritative fixture', verified_at=(at-timedelta(days=2)).isoformat(), valid_until=(at+timedelta(days=-1 if expired else 1)).isoformat()))
        db.add(ZoneProfile(zone_id=z.id,data={'evidence_reference':'SIMULATED permission evidence','access':'public','hours':{'kind':'always_open','timezone':'Asia/Kolkata','weekly':{},'exceptions':{}},'deleted':False}))
        db.add(Capacity(zone_id=z.id, spaces=40, source='TEST', verified_at=at.isoformat()))
        db.commit()
        return z.id


def recommendations(client, mode='live', vehicle='car'):
    return client.post('/api/v1/recommendations', json={'lat':21.14,'lon':79.08,'mode':mode,'vehicle':vehicle}).json()['items']


@pytest.mark.parametrize('status,expired,vehicles', [('unverified',False,['car']),('prohibited',False,['car']),('approved',True,['car']),('approved',False,['two_wheeler']),('suspended',False,['car'])])
def test_eligibility(client,status,expired,vehicles):
    inventory(client,status=status,expired=expired,vehicles=vehicles)
    assert recommendations(client) == []


def test_unknown_never_confirmed_and_namespace_separation(client):
    live = inventory(client)
    demo = inventory(client,mode='demo')
    items = recommendations(client)
    assert [x['id'] for x in items] == [live]
    assert items[0]['occupancy']['state'] == 'Unknown'
    assert items[0]['occupancy']['expected_vacant'] is None
    assert recommendations(client,'demo')[0]['id'] == demo
    assert client.get(f'/api/v1/parking-zones/{demo}').status_code == 404


def test_freshness_and_future_data():
    at=now()
    cap=NS(spaces=40)
    def observation(age):
        return NS(occupied=20, acquired_at=(at-timedelta(seconds=age)).isoformat(),reliability=.9,source='TEST',license='TEST')
    fresh=estimate(cap,[observation(0)],at)
    old=estimate(cap,[observation(3000)],at)
    stale=estimate(cap,[observation(7200)],at)
    assert fresh['confidence'] > old['confidence']
    assert stale['state']=='Unknown' and stale['expected_vacant'] is None
    assert estimate(cap,[observation(-30)],at)['state']=='Unknown'
    assert fresh['confidence_kind'] != 'accuracy'


def test_imagery_resolution_and_missing_metadata():
    assert imagery_task(10,10)['allowed_task']=='broad_land_use'
    assert not imagery_task(10,10)['bay_detection_performed']
    assert imagery_task(None,10)['allowed_task'] is None
    assert imagery_task(.2,90)['allowed_task'] is None
    assert imagery_task(.2,10)['status']=='awaiting_validated_model'


def test_mobility_consent_duplicate_revocation_and_ownership(client):
    register(client)
    body={'id':str(uuid4()),'timestamp':now().isoformat(),'lat':21.14,'lon':79.08,'accuracy':10}
    assert client.post('/api/v1/mobility/events',json=body).status_code==403
    assert client.post('/api/v1/mobility/consent',json={'granted':True}).status_code==200
    first=client.post('/api/v1/mobility/events',json=body).json()
    assert first['occupancy_changed'] is False
    assert 'unconfirmed' in first['classification']
    assert client.post('/api/v1/mobility/events',json=body).json()['duplicate'] is True
    register(client,'other@example.test')
    assert client.get('/api/v1/mobility/events').json()['items']==[]
    client.post('/api/v1/auth/login',json={'email':'driver@example.test','password':'a-long-test-password'})
    assert len(client.get('/api/v1/mobility/events').json()['items'])==1
    client.post('/api/v1/mobility/consent',json={'granted':False})
    assert client.get('/api/v1/mobility/events').json()['items']==[]
    with client.factory() as db:
        assert list(db.scalars(select(Mobility)))==[]


def test_gps_drift_jump_and_geofence_cannot_prove_parking():
    at=now()
    previous=NS(lat=21.,lon=79.,timestamp=(at-timedelta(seconds=1)).isoformat(),accuracy=20)
    current=NS(lat=21.00001,lon=79.,timestamp=at.isoformat(),accuracy=20)
    assert 'unconfirmed' in movement(previous,current)
    current.lat=22.
    assert 'impossible' in movement(previous,current)
    current.accuracy=100
    assert 'poor GPS' in movement(previous,current)


@pytest.mark.parametrize('path', ['/api/v1/admin/overview','/api/v1/admin/audit-logs','/api/v1/mobility/events','/api/v1/feedback/my'])
def test_critical_permissions(client,path):
    assert client.get(path).status_code==401
    register(client)
    if '/admin/' in path:
        assert client.get(path).status_code==403


def test_authorized_import_and_count(client):
    register(client,administrator=True)
    at=now()
    payload={'name':'TEST facility','mode':'live','lat':21.14,'lon':79.08,'vehicles':['car'],'legal_status':'approved','source':'TEST official record','verified_at':(at-timedelta(days=1)).isoformat(),'valid_until':(at+timedelta(days=1)).isoformat(),'capacity':40,'capacity_source':'TEST operator capacity'}
    r=client.post('/api/v1/admin/parking-zones',json=payload)
    assert r.status_code==201,r.text
    zone_id=r.json()['id']
    body={'occupied':20,'acquired_at':at.isoformat(),'source':'TEST observed count','license':'TEST permission','reliability':.9}
    assert client.post(f'/api/v1/admin/parking-zones/{zone_id}/observations',json=body).status_code==201
    data=client.get(f'/api/v1/occupancy/{zone_id}').json()
    assert data['expected_vacant'] is not None
    assert 'accuracy' in data['confidence_kind']
    body['occupied']=41
    assert client.post(f'/api/v1/admin/parking-zones/{zone_id}/observations',json=body).status_code==422
    body['occupied']=20
    body['acquired_at']=(now()+timedelta(hours=1)).isoformat()
    assert client.post(f'/api/v1/admin/parking-zones/{zone_id}/observations',json=body).status_code==422
    assert len(client.get('/api/v1/admin/audit-logs').json()['items'])==2


def test_deterministic_ranking_and_radius(client, monkeypatch):
    at = now()
    monkeypatch.setattr('app.main.now', lambda: at)
    inventory(client)
    assert recommendations(client)==recommendations(client)
    assert client.get('/api/v1/parking-zones/nearby?lat=0&lon=0&radius_m=1000').json()['items']==[]
    assert client.get('/api/v1/parking-zones/nearby?lat=100&lon=0').status_code==422


def test_upstream_failures_and_no_fake_traffic(client,monkeypatch):
    register(client,administrator=True)
    async def fail(*args):
        raise httpx.ConnectError('test unavailable')
    monkeypatch.setattr('app.adapters.imagery_search',fail)
    assert client.post('/api/v1/imagery/search',json={'bbox':[79,21,79.1,21.1]}).status_code==503
    monkeypatch.setattr('app.live.public_route',fail)
    r=client.post('/api/v1/routes/driving',json={'start':{'lat':21,'lon':79},'end':{'lat':21.1,'lon':79.1}})
    assert r.status_code==503 and 'unavailable' in r.json()['error']['message'].lower()
    assert client.get('/api/v1/admin/overview').json()['traffic']=='not connected'


def test_imagery_provenance_retained(client,monkeypatch):
    register(client,administrator=True)
    item={'id':'test-scene','provider':'TEST','acquired_at':'2026-01-01T00:00:00Z','resolution_m':10,'license':'TEST','bbox':[79,21,79.1,21.1]}
    async def search(*args):
        return [item]
    monkeypatch.setattr('app.adapters.imagery_search',search)
    assert client.post('/api/v1/imagery/search',json={'bbox':[79,21,79.1,21.1]}).status_code==200
    assert client.get('/api/v1/imagery/test-scene').json()==item


def test_feedback_unverified_and_deduplicated(client):
    zone=inventory(client)
    register(client)
    body={'zone_id':zone,'category':'availability','message':'TEST report'}
    assert client.post('/api/v1/feedback',json=body).json()['status']=='unverified'
    assert client.post('/api/v1/feedback',json=body).status_code==409
    assert client.get(f'/api/v1/occupancy/{zone}').json()['state']=='Unknown'


def test_no_self_promotion_and_csrf_origin(client):
    body={'email':'admin@example.test','password':'long-test-password','admin':True}
    assert client.post('/api/v1/auth/register',json=body).status_code==422
    assert client.post('/api/v1/auth/register',json=body,headers={'Origin':'https://attacker.test'}).status_code==403


def test_retention_purges_old_events(client):
    register(client)
    with client.factory() as db:
        user=db.scalar(select(User))
        db.add(Mobility(id=str(uuid4()),user_id=user.id,timestamp=(now()-timedelta(days=2)).isoformat(),lat=0,lon=0,accuracy=10,classification='TEST'))
        db.commit()
    assert client.get('/api/v1/mobility/events').json()['items']==[]


def test_api_contract():
    contract=app.openapi()
    assert '/api/v1/recommendations' in contract['paths']
    assert '422' in contract['paths']['/api/v1/recommendations']['post']['responses']


def test_access_logs_do_not_retain_location_query():
    import logging
    from app.main import RedactAccessQueries
    record=logging.LogRecord('uvicorn.access',logging.INFO,'test',1,'%s %s %s %s %s',('127.0.0.1','GET','/api/v1/parking-zones/nearby?lat=21.123&lon=79.456','1.1',200),None)
    assert RedactAccessQueries().filter(record)
    assert '21.123' not in record.getMessage() and '79.456' not in record.getMessage()
