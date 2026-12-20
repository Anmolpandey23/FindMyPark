from datetime import timedelta

import pytest

from app.db import now, ZoneProfile, Authorization
from app.bookings import IST
from sqlalchemy import select
from test_safety import register, inventory

path = '/api/v1/admin/lanes'
payload = dict(action='review', revision=1, review=dict(
    district='Sadar', street='Fixture Street', evidence='Test survey only', signs=True,
    clearance=True, emergency=True, entrances=True, pedestrians=True))


def find(client, **kw):
    return client.post('/api/v1/recommendations', json=dict(
        {'lat': 21.14, 'lon': 79.08, 'lane': 'All lanes'}, **kw)).json()['items']


def test_review(client):
    zid = inventory(client)
    url = path+'/'+zid
    assert not find(client)
    assert client.post(url, json=payload).status_code in (401, 403)
    register(client, administrator=True)
    for field in ('signs', 'clearance', 'emergency', 'entrances', 'pedestrians'):
        bad = dict(payload, review={**payload['review'], field: False})
        assert client.post(url, json=bad).status_code == 422
    assert client.post(url, json=payload).status_code == 200
    assert client.post(url, json=payload).status_code == 409
    assert find(client, lane='Sadar')[0]['lane']['street'] == 'Fixture Street'
    assert not find(client, lane='Dharampeth')
    assert not find(client, vehicle='two_wheeler')
    assert not find(client, price='free')
    assert not find(client, availability='likely_available')
    assert client.post('/api/v1/feedback', json=dict(zone_id=zid,category='obstruction',
                                                     message='Blocked entrance')).status_code == 201
    assert client.get(path).json()[0]['reports'][0]['category'] == 'obstruction'
    assert client.post(url, json=dict(action='withdraw', revision=2)).status_code == 200
    assert not find(client)


@pytest.mark.parametrize('change', ['expired', 'suspended', 'closed', 'stale'])
def test_lapse(client, change):
    register(client, administrator=True)
    zid = inventory(client)
    assert client.post(path+'/'+zid, json=payload).status_code == 200
    with client.factory() as db:
        a = db.scalar(select(Authorization).where(Authorization.zone_id == zid))
        p = db.get(ZoneProfile, zid)
        past = (now()-timedelta(minutes=1)).isoformat()
        if change == 'expired':
            a.valid_until = past
        elif change == 'suspended':
            a.status = 'suspended'
        elif change == 'closed':
            p.data = dict(p.data, hours={'kind':'scheduled','timezone':'Asia/Kolkata','weekly':{},'exceptions':{}})
        else:
            p.data = dict(p.data, lane=dict(p.data['lane'], expires=past))
        db.commit()
    assert not find(client)


def test_survey(client):
    register(client, administrator=True)
    url = path+'/'+inventory(client)
    assert client.post(url, json=payload).status_code == 200
    t = now().astimezone(IST)-timedelta(hours=1)
    s = dict(before=(t-timedelta(days=7)).isoformat(),after=t.isoformat(),vehicles_before=10,
             vehicles_after=12,seconds_before=[120,60,180],seconds_after=[100,80],reference='Test only')
    def submit(**kw):
        return client.post(url,json=dict(revision=2,action='survey',survey=dict(s,**kw)))
    assert submit(seconds_before=[]).status_code == 422
    assert submit(after=(t-timedelta(days=1)).isoformat()).status_code == 422
    assert submit().status_code == 200
    result=client.get(path).json()[0]['lane']['survey']
    assert result['fewer_cars']==-2 and result['median_before']==120 and result['median_after']==90
    assert 'survey' not in find(client)[0]['lane']
