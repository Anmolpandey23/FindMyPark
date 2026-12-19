import asyncio
from datetime import timedelta
from uuid import uuid4
import httpx
import pytest
from app import tomtom
from app.db import now
from test_safety import inventory, register


def test_provider(client):
    zone=inventory(client)
    remote=str(uuid4())
    current={'emptySpots':0,'available':False,'updatedAt':now().isoformat()}
    def response(request):
        assert request.url.params['parkingAvailability']==remote
        return httpx.Response(200,json={'parkingAvailability':remote,'statuses':[{'current':current}]})
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(response)) as api:
            return await tomtom.pull(api,'test',zone,remote,40,'test only',client.factory)
    assert not asyncio.run(run())['duplicate']
    assert asyncio.run(run())['duplicate']
    assert client.get('/api/v1/parking-zones/'+zone).json()['counts']['remaining']==0
    current.update(emptySpots=4,available=True,updatedAt=now().isoformat())
    asyncio.run(run())
    assert client.get('/api/v1/parking-zones/'+zone).json()['counts']['remaining']==4
    current.update(updatedAt=(now()-timedelta(minutes=5)).isoformat())
    with pytest.raises(ValueError):
        asyncio.run(run())
    current.update(emptySpots=41,updatedAt=now().isoformat())
    with pytest.raises(ValueError):
        asyncio.run(run())


def test_signals(client):
    zone=inventory(client)
    path='/api/v1/mobility/signals'
    consent='/api/v1/mobility/consent'
    body={'zone_id':zone,'state':'parked'}
    for i in range(3):
        client.cookies.clear()
        register(client,f'driver{i}@example.test')
        assert client.post(path,json=body).status_code==403
        client.post(consent,json={'granted':True})
        assert client.post(path,json={**body,'lat':21}).status_code==422
        assert client.post(path,json=body).json()=={'occupancy_changed':False}
        client.post(path,json=body)
        assert client.get(path+'/'+zone).json()['activity']==(['parked'] if i==2 else [])
    client.post(consent,json={'granted':False})
    assert client.get(path+'/'+zone).json()['activity']==[]
    assert client.get('/api/v1/parking-zones/'+zone).json()['counts']['remaining'] is None


def test_pairing_and_revocation(client):
    zone=inventory(client)
    path='/api/v1/mobility/tracker'
    api='/api/v1/mobility/background'
    register(client)
    def pair():
        return client.post(path+'/'+zone)
    assert pair().status_code==403
    client.post('/api/v1/mobility/consent',json={'granted':True})
    def headers():
        return {'Authorization':'Bearer '+pair().json()['token']}
    first=headers()
    auth=headers()
    assert client.post(api,json={'state':'check'},headers=first).status_code==403
    assert client.post(api,json={'state':'check'},headers=auth).json()['site']['id']==zone
    assert client.post(api,json={'state':'parked','lat':21},headers=auth).status_code==422
    assert not client.post(api,json={'state':'parked'},headers=auth).json()['occupancy_changed']
    assert client.delete(path).status_code==204
    assert client.post(api,json={'state':'left'},headers=auth).status_code==403
    auth=headers()
    client.post('/api/v1/mobility/consent',json={'granted':False})
    assert client.post(api,json={'state':'check'},headers=auth).status_code==403


def test_estimate_window_and_dedup(client):
    from app.main import save_signal,zone_payload
    from app.db import Observation,CountEvidence,Capacity,Zone
    from app.counts import evidence_data
    zone=inventory(client)
    at=now()
    with client.factory() as db:
        z=db.get(Zone,zone)
        for i in range(3):
            save_signal(db,str(i),zone,'parked')
        def read():
            return zone_payload(db,z)
        assert read()['driver_activity']['estimate'] is None
        assert read()['driver_activity']['trends'][0]['state']=='parked'
        stamp=(at-timedelta(minutes=4)).isoformat()
        observation=Observation(zone_id=zone,occupied=20,source='test',license='test',reliability=1,acquired_at=stamp,ingested_at=stamp)
        db.add(observation)
        db.flush()
        db.add(CountEvidence(observation_id=observation.id,data=evidence_data(db.get(Capacity,zone),'test')))
        db.commit()
        save_signal(db,'2',zone,'parked')
        assert read()['driver_activity']['estimate']['remaining']==17
        assert read()['counts']['remaining'] is None
        assert read()['availability_state']=='Unknown'
        assert zone_payload(db,z,at+timedelta(minutes=7))['driver_activity']['estimate'] is None
        save_signal(db,'2',zone,'left')
        assert read()['driver_activity']['estimate']['remaining']==18


def test_browser_and_background_share_one_estimate(client):
    from app.db import Observation,CountEvidence,Capacity
    from app.counts import evidence_data
    zone=inventory(client)
    register(client)
    client.post('/api/v1/mobility/consent',json={'granted':True})
    token=client.post('/api/v1/mobility/tracker/'+zone).json()['token']
    def observed(occupied):
        stamp=now().isoformat()
        with client.factory() as db:
            obs=Observation(zone_id=zone,occupied=occupied,source='test',license='test',reliability=1,acquired_at=stamp,ingested_at=stamp)
            db.add(obs)
            db.flush()
            db.add(CountEvidence(observation_id=obs.id,data=evidence_data(db.get(Capacity,zone),'test')))
            db.commit()
    def signal(state):
        assert client.post('/api/v1/mobility/background',json={'state':state},headers={'Authorization':'Bearer '+token}).status_code==200
    def read():
        row=client.get('/api/v1/parking-zones/nearby?lat=21.14&lon=79.08&mode=live').json()['items'][0]
        return row['driver_activity']['estimate'],row['counts']['remaining']
    observed(39)
    signal('parked')
    e,measured=read()
    assert (e['remaining'],e['occupied'],measured)==(0,40,1)
    client.post('/api/v1/mobility/signals',json={'zone_id':zone,'state':'parked'})
    assert read()[0]['remaining']==0
    signal('left')
    assert read()[0]['remaining']==1
    signal('parked')
    observed(40)
    assert read()==(None,0)
    signal('left')
    assert read()[0]['remaining']==1
    client.post('/api/v1/mobility/consent',json={'granted':False})
    assert read()==(None,0)
