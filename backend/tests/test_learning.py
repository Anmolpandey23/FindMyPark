from datetime import timedelta
from types import SimpleNamespace as NS
from app.db import now, Capacity, Observation, CountEvidence, ExternalCache, Authorization, Zone
from app.learning import patterns, IST
from app.main import prune
from test_safety import register, inventory


def test_hourly_patterns():
    at = now()
    target = at.astimezone(IST) + timedelta(hours=1)
    cap = NS(spaces=20, verified_at=(at-timedelta(days=90)).isoformat())
    proof = NS(data=dict(capacity=20, capacity_verified_at=cap.verified_at))
    rows = [(NS(acquired_at=(target-timedelta(weeks=i)).isoformat(), occupied=n, reliability=1), proof)
            for i, n in enumerate([10, 12, 14, 16], 1)]
    assert patterns(rows[:3]*5, cap, at, lambda t: True)['hours'] == []
    assert patterns(rows, cap, at, lambda t: False)['hours'] == []
    output = patterns(rows + [rows[0]]*10, cap, at, lambda t: True)
    assert output['peak'] == 16
    result = output['hours'][0]
    assert result['free'] == 7 and result['weeks'] == 4 and result['error'] == 4
    rows[0][0].reliability = .5
    assert not patterns(rows, cap, at, lambda t: True)['hours']
    cap.spaces = 19
    assert patterns(rows, cap, at, lambda t: True)['peak'] is None


def test_forecast_endpoint_and_expiry(client):
    zid = inventory(client)
    path = f'/api/v1/parking-zones/{zid}/patterns'
    assert not client.get(path).json()['hours']
    with client.factory() as db:
        cap = db.get(Capacity, zid)
        cap.verified_at = (now()-timedelta(days=60)).isoformat()
        for i in range(1, 5):
            stamp = (now()+timedelta(hours=1)-timedelta(weeks=i)).isoformat()
            obs = Observation(zone_id=zid, occupied=30, acquired_at=stamp, ingested_at=stamp,
                              source='test', license='test', reliability=1)
            db.add(obs)
            db.flush()
            db.add(CountEvidence(observation_id=obs.id, data=dict(capacity=40, capacity_verified_at=cap.verified_at)))
        db.commit()
    assert client.get(path).json()['hours'][0]['free'] == 10
    with client.factory() as db:
        db.query(Authorization).first().valid_until = now().isoformat()
        db.commit()
    assert not client.get(path).json()['hours']


def test_discovery_requires_consent_quorum_and_review(client):
    url = '/api/v1/mobility/discovery'
    consent = '/api/v1/mobility/consent'
    queue = '/api/v1/admin/discovery'
    cell = {'x': 79080, 'y': 21140}
    for i in range(5):
        register(client, f'learning{i}@example.test', administrator=i==4)
        assert client.post(url, json=cell).status_code == 403
        assert client.post(consent, json={'granted': True}).is_success
        assert client.post(url, json={'x': 0, 'y': 0}).status_code == 422
        if i == 4:
            assert client.get(queue).json()['items'] == []
        else:
            assert client.get(queue).status_code == 403
        for _ in range(2):
            assert client.post(url, json=cell).json()['occupancy_changed'] is False
    assert client.get(queue).json()['items'] == [
        dict(name='', lat=21.14, lon=79.08, reason='Repeated possible stops')]
    assert client.post(consent, json={'granted': False}).is_success
    assert client.get(queue).json()['items'] == []
    with client.factory() as db:
        assert db.query(Zone).count() == 0
        cached = db.query(ExternalCache).filter(ExternalCache.key.like('discovery:%'))
        assert cached.count() == 4
        cached.update({'fetched_at': (now()-timedelta(hours=25)).isoformat()})
        prune(db)
        assert cached.count() == 0


def test_trend_has_to_win_before_use():
    from app.learning import predict
    assert predict([1, 2, 3, 4])[2] == 'median'
    assert predict([2, 2, 2, 2, 2, 2, 2])[2] == 'median'
    assert predict([1, 2, 3, 4, 5, 6, 7])[2] == 'trend'


def test_feedback_is_separate_from_counts(client):
    from app.db import Arrival, User
    zid = inventory(client)
    path = f'/api/v1/parking-zones/{zid}/patterns'
    with client.factory() as db:
        for i in range(8):
            u = User(email=f'feedback{i}@example.test', password='unused')
            db.add(u)
            db.flush()
            for week in [1+i%4, 6]:
                db.add(Arrival(user_id=u.id, zone_id=zid, outcome='full',
                               timestamp=(now()-timedelta(weeks=week)).isoformat()))
            db.commit()
            if i == 6:
                assert 'history' not in client.get(path).json()
    data = client.get(path).json()
    assert data['history'] == 'often full' and not data['hours']


def test_recurrent_load_requires_distinct_accounts_and_days():
    from app.learning import repeated_load
    events = [NS(user_id=i, timestamp=(now()-timedelta(days=d)).isoformat(), outcome='parked')
              for d in range(3) for i in range(5)]
    assert repeated_load(events*2) == 5
    assert repeated_load(events[:-1]) is None
    assert repeated_load(events[:5]*10) is None
