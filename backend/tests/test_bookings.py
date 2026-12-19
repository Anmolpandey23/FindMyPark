from datetime import timedelta
from app.db import now,ParkingTerms,Zone,ExternalCache
from app.bookings import IST
from app import live
from test_safety import register,inventory

base='/api/v1/bookings/'


def publish(client):
    register(client,administrator=True)
    zone=inventory(client)
    with client.factory() as db:
        db.add(ParkingTerms(zone_id=zone,terms=dict(access='public',price_kind='paid',amount=40,
               unit='hour',verified_at=(now()-timedelta(hours=1)).isoformat(),
               valid_until=(now()+timedelta(days=2)).isoformat())))
        db.commit()
    start=(now().astimezone(IST)+timedelta(hours=2)).replace(minute=0,second=0,microsecond=0)
    body={'start':start.isoformat(),'allocation':1,'proof':'Test allocation only','vehicle':'car','operator_allotted':True}
    path=base+'windows/'+zone
    assert client.post(path,json={**body,'allocation':41}).status_code==409
    assert client.post(path,json={**body,'vehicle':'two_wheeler'}).status_code==409
    r=client.post(path,json=body)
    assert r.status_code==201,r.text
    assert client.post(path,json=body).status_code==409
    assert client.get(path+'?vehicle=two_wheeler').json()==[]
    assert client.get(path+'?vehicle=car').json()[0]['remaining']==1
    return zone,base+'reserve/'+r.json()['id']+'?vehicle=car'


def test_reserve_and_cancel(client):
    zone,url=publish(client)
    r=client.post(url)
    assert r.status_code==201,r.text
    ticket=base+'mine/'+r.json()['reference']
    assert len(client.get(base+'mine').json())==1
    assert client.post(url).status_code==409
    original=dict(client.cookies)
    client.cookies.clear()
    register(client,'another@example.test')
    assert client.post(url).status_code==409
    assert client.delete(ticket).status_code==404
    client.cookies.clear()
    client.cookies.update(original)
    assert client.delete(ticket).status_code==204
    assert client.delete(ticket).status_code==404
    assert client.post(url).status_code==201


def test_suspension_blocks_sale(client):
    zone,url=publish(client)
    with client.factory() as db:
        db.get(Zone,zone).suspended=True
        db.commit()
    assert client.post(url).status_code==409


def test_request_only_and_preview(client,monkeypatch):
    zone='osm-way-1'
    with client.factory() as db:
        live.cache(db,live.CITY_KEY,dict(items=[dict(id=zone,name='TEST',lat=21.15,lon=79.08)]))
    register(client,administrator=True)
    for _ in range(2):
        assert client.post(base+'interest/'+zone).json()['requested']
    assert client.get(base+'requests').json()[0]['requests']==1
    assert client.get(base+'windows/'+zone+'?vehicle=car').json()==[]
    assert client.get(base+'mine').json()==[]
    from app import imagery_pipeline
    async def offline(*args):
        raise ValueError()
    monkeypatch.setattr(imagery_pipeline,'sentinel_scene',offline)
    path='/api/v1/parking/'+zone+'/satellite'
    assert client.get(path).status_code==503
    with client.factory() as db:
        assert db.get(ExternalCache,'retry:area:21.15000:79.08000')
    assert client.get('/api/v1/parking/missing/satellite').status_code==404


def test_venue_booking_alert(client, monkeypatch):
    zone, url = publish(client)
    venue = 'venue-glocal'
    path = base + 'interest/' + venue
    assert client.post(path).json()['requested']
    alerts = base + 'alerts?vehicle=car'
    assert not client.get(alerts).json()[0]['offers']
    monkeypatch.setenv('BOOKING_ZONE_LINKS', '{"venue-glocal":"' + zone + '"}')
    assert client.get(alerts).json()[0]['offers'][0]['remaining'] == 1
    assert not client.get(base + 'alerts?vehicle=two_wheeler').json()[0]['offers']
    assert client.post(url).status_code == 201
    assert not client.get(alerts).json()[0]['offers']
    assert client.delete(path).status_code == 204
    assert client.get(alerts).json() == []
