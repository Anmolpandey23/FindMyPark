"""Synthetic isolated observations test intake, expiry and zero-count integrity."""
from datetime import timedelta
from types import SimpleNamespace as NS
from uuid import uuid4
from sqlalchemy import select
from app.db import now, Capacity, Observation, CountEvidence, Mobility
from app.counts import measured
from test_safety import inventory, register


def configured(monkeypatch,zone):
    monkeypatch.setenv('OCCUPANCY_FEED_TOKEN','test-secret-'+'a'*40)
    monkeypatch.setenv('OCCUPANCY_FEED_ZONE_IDS',zone)
    monkeypatch.setenv('OCCUPANCY_FEED_SOURCE','TEST isolated operator')
    monkeypatch.setenv('OCCUPANCY_FEED_LICENSE','TEST authorized data-use fixture')
    return {'Authorization':'Bearer '+'test-secret-'+'a'*40}


def body(zone,count=20,age=1):
    return {'event_id':str(uuid4()),'zone_id':zone,'occupied':count,'capacity':40,'acquired_at':(now()-timedelta(seconds=age)).isoformat()}


def test_feed_unconfigured_and_authentication(client,monkeypatch):
    monkeypatch.delenv('OCCUPANCY_FEED_TOKEN',raising=False)
    zone=inventory(client)
    assert client.get('/api/v1/integrations/occupancy/status').json()['state']=='not_configured'
    assert client.post('/api/v1/integrations/occupancy',json=body(zone)).status_code==503
    configured(monkeypatch,zone)
    assert client.post('/api/v1/integrations/occupancy',json=body(zone)).status_code==401
    assert client.get('/api/v1/integrations/occupancy/status').json()['state']=='awaiting_counts'


def test_real_intake_path_full_then_departure_snapshot_idempotence(client,monkeypatch):
    zone=inventory(client)
    headers=configured(monkeypatch,zone)
    full=body(zone,40,age=2)
    url='/api/v1/integrations/occupancy'
    assert client.post(url,json=full,headers=headers).status_code==201
    assert client.post(url,json=full,headers=headers).json()['duplicate']
    changed={**full,'occupied':39}
    assert client.post(url,json=changed,headers=headers).status_code==409
    z=client.get('/api/v1/parking-zones/'+zone).json()
    assert z['counts']['remaining']==0 and z['counts']['occupied']==40 and z['counts']['status']=='fresh'
    assert z['availability_state']=='Likely full'
    assert client.post('/api/v1/recommendations',json={'lat':21.14,'lon':79.08,'availability':'full'}).json()['total']==0
    # A newer independent count, not an unverified user's departure, changes measured vacancy.
    next_count=body(zone,39)
    assert client.post(url,json=next_count,headers=headers).status_code==201
    z=client.get('/api/v1/parking-zones/'+zone).json()
    assert z['counts']['remaining']==1 and z['counts']['occupied']==39
    assert z['counts']['source']=='TEST isolated operator'
    assert client.get('/api/v1/integrations/occupancy/status').json()['state']=='receiving_recent_counts'
    with client.factory() as db:
        assert len(db.scalars(select(Observation)).all())==2
        assert len(db.scalars(select(CountEvidence)).all())==2
        assert db.scalars(select(Mobility)).all()==[]


def test_bad_scope_capacity_time_and_authorization_rejected(client,monkeypatch):
    zone=inventory(client)
    headers=configured(monkeypatch,zone)
    url='/api/v1/integrations/occupancy'
    for changes in [{'occupied':41},{'capacity':41},{'acquired_at':(now()-timedelta(seconds=121)).isoformat()},{'acquired_at':(now()+timedelta(seconds=20)).isoformat()}]:
        assert client.post(url,json={**body(zone),**changes},headers=headers).status_code==422
    assert client.post(url,json=body(str(uuid4())),headers=headers).status_code==403
    unverified=inventory(client,status='unverified')
    headers=configured(monkeypatch,unverified)
    assert client.post(url,json=body(unverified),headers=headers).status_code==409
    expired=inventory(client,expired=True)
    headers=configured(monkeypatch,expired)
    assert client.post(url,json=body(expired),headers=headers).status_code==409


def test_stale_newest_count_does_not_fall_back_and_capacity_edits_invalidate():
    at=now()
    cap=NS(spaces=40,verified_at=at.isoformat())
    obs=NS(id='one',occupied=40,acquired_at=(at-timedelta(seconds=120)).isoformat(),ingested_at=at.isoformat(),source='TEST',reliability=1)
    evidence={'one':NS(data={'capacity':40,'capacity_verified_at':cap.verified_at,'kind':'TEST'})}
    result=measured(cap,[obs],evidence,at)
    assert result['status']=='stale' and result['remaining'] is None
    obs.acquired_at=(at-timedelta(seconds=1)).isoformat()
    assert measured(cap,[obs],evidence,at)['remaining']==0
    cap.spaces=41
    assert measured(cap,[obs],evidence,at)['status']=='capacity_changed'
    assert measured(cap,[obs],{},at)['status']=='unknown'
    cap.spaces=40
    obs.reliability=.5
    assert measured(cap,[obs],evidence,at)['status']=='insufficient_quality'


def test_admin_observation_gets_traceable_snapshot(client):
    zone=inventory(client)
    register(client,administrator=True)
    b={'occupied':0,'acquired_at':now().isoformat(),'source':'TEST field count','license':'TEST','reliability':1}
    assert client.post('/api/v1/admin/parking-zones/'+zone+'/observations',json=b).status_code==201
    z=client.get('/api/v1/parking-zones/'+zone).json()
    assert z['counts']['remaining']==40 and z['counts']['occupied']==0
    assert z['counts']['kind']=='administrator_counted_snapshot'
    with client.factory() as db:
        db.get(Capacity,zone).spaces=50
        db.commit()
    assert client.get('/api/v1/parking-zones/'+zone).json()['counts']['status']=='capacity_changed'


def test_bay_feed(client,monkeypatch):
    zone=inventory(client)
    headers=configured(monkeypatch,zone)
    url='/api/v1/integrations/occupancy'
    bays={f'B{i}':'occupied' if i<20 else 'free' for i in range(40)}
    data={**body(zone),'bays':bays}
    assert client.post(url,json={**data,'occupied':19},headers=headers).status_code==422
    assert client.post(url,json=data,headers=headers).status_code==201
    result=client.get('/api/v1/parking-zones/'+zone).json()
    assert result['counts']['bays']==bays
    assert client.post(url,json=body(zone,21,.1),headers=headers).status_code==201
    assert client.get('/api/v1/parking-zones/'+zone).json()['counts']['bays'] is None


def test_calibration_pause():
    from app.driver_activity import calibrate
    activity=dict(estimate={'remaining':3})
    calibrate(activity,[NS(data=dict(comparison=dict(gps_error=2,unchanged_error=1)))]*5)
    assert activity['validation']['paused'] and activity['estimate'] is None


def test_next_snapshot_scores_gps(client,monkeypatch):
    from app.main import save_signal
    zone=inventory(client)
    headers=configured(monkeypatch,zone)
    url='/api/v1/integrations/occupancy'
    assert client.post(url,json=body(zone,20,10),headers=headers).status_code==201
    with client.factory() as db:
        save_signal(db,'test-user',zone,'parked')
        db.commit()
    assert client.post(url,json=body(zone,21,0),headers=headers).status_code==201
    payload=client.get('/api/v1/parking-zones/'+zone).json()
    assert payload['driver_activity']['validation']==dict(samples=1,gps_mae=0,baseline_mae=1,paused=False)
