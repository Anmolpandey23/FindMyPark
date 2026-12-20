from datetime import timedelta
from app.db import now, User
from app.bookings import IST


def test_operator(client, monkeypatch):
    path = '/api/v1/operators'
    def login(name, admin=False):
        data = dict(email=name+'@example.test', password='test-operator-password')
        result = client.post('/api/v1/auth/register', json=data)
        if admin:
            with client.factory() as db:
                db.get(User, result.json()['id']).admin=True
                db.commit()
        assert client.post(path+'/login',json=data).status_code==200

    assert client.get(path).status_code==401
    client.post('/api/v1/driver-session')
    login('owner')
    data=dict(name='Test lot', lat=21.15, lon=79.08, vehicle='car', capacity=2, price=30,
              hours=None, evidence='test only evidence')
    assert client.post(path+'/sites',json=data).status_code==422
    assert client.post(path+'/sites',json=dict(data,address=' '*15)).status_code==422
    data['address']='Example Road, Test locality, Nagpur'
    site=path+'/sites/'+client.post(path+'/sites',json=data).json()['id']
    review=dict(approve=True, until=(now()+timedelta(days=3)).isoformat(), source='test only review')
    assert client.post(site+'/review', json=review).status_code==403
    login('reviewer',True)
    assert len(client.get(path).json()['pending'])==1
    assert client.get(path).json()['pending'][0]['details']['address']==data['address']
    assert client.post(site+'/review',json=review).status_code==422
    review['location_verified']=True
    zone=client.post(site+'/review',json=review).json()['zone']
    assert client.post(site+'/price',json={'price':50}).status_code==404
    login('owner')
    assert client.post(site+'/price',json={'price':50}).status_code==200
    start=(now().astimezone(IST)+timedelta(hours=2)).replace(minute=0, second=0, microsecond=0)
    offer=dict(start=start.isoformat(), allocation=1, vehicle='car', operator_allotted=True, proof='operator allocation')
    wid=client.post(site+'/hours', json=offer).json()['id']
    hour=site+'/hours/'+wid
    assert client.post(hour,json={'allocation':3}).status_code==409
    base='/api/v1/bookings/'
    assert '50' in client.get(base+'windows/'+zone+'?vehicle=car').json()[0]['charge']
    reserve=base+'reserve/'+wid+'?vehicle=car'
    ref=client.post(reserve).json()['reference']
    assert client.post(reserve).status_code==409
    assert client.post(hour,json={'allocation':0}).status_code==409
    assert client.post(site+'/price',json={'price':70}).status_code==409
    assert client.get(path).json()['sites'][0]['windows'][0]['tickets'][0]['reference']==ref
    assert client.delete(base+'mine/'+ref).status_code==204
    ref=client.post(reserve).json()['reference']
    check=site+'/checkin/'+ref
    assert client.post(check).status_code==409
    monkeypatch.setattr('app.operators.now',lambda:start.astimezone(now().tzinfo))
    assert client.post(check).status_code==200
    assert client.get(path).json()['sites'][0]['windows'][0]['tickets'][0]['arrived']
    client.post(path+'/logout')
    assert client.get(path).status_code==401
    assert client.get(base+'mine').status_code==200


def test_admin_desk(client, monkeypatch):
    from app.management import initialize
    from app.security import hash_password
    from test_bookings import publish
    from sqlalchemy import select
    base='/api/v1/admin'
    creds=dict(email='test-admin@example.test', password='private-test-password')
    monkeypatch.setenv('FMP_INITIAL_EMAIL',creds['email'])
    monkeypatch.setenv('FMP_INITIAL_HASH',hash_password(creds['password']))
    with client.factory() as db:
        initialize(db)
        initialize(db)
        assert len(db.scalars(select(User)).all())==1
    assert client.get(base+'/desk').status_code==401
    zone,url=publish(client)
    client.cookies.clear()
    client.post('/api/v1/driver-session')
    ref=client.post(url).json()['reference']
    path=base+'/reservations/'+ref
    assert client.post(path+'/cancel').status_code==403
    assert client.post(base+'/session',json=creds).status_code==200
    assert client.get(base+'/desk').json()['bookings'][0]['reference']==ref
    assert client.post(path+'/checkin').status_code==409
    assert client.post(path+'/cancel').status_code==200
    assert client.post(path+'/cancel').status_code==404
    assert client.post(url).status_code==201
    client.delete(base+'/session')
    assert client.get(base+'/desk').status_code==403
    assert len(client.get('/api/v1/bookings/mine').json())==1


def test_direct_publish(client):
    from test_safety import register
    from app.operators import Site
    from app.db import Zone
    from sqlalchemy import select
    url='/api/v1/admin/direct'
    start=(now().astimezone(IST)+timedelta(hours=2)).replace(minute=0,second=0,microsecond=0)
    area=dict(name='Test site',lat=21.15,lon=79.08,capacity=3,vehicle='two_wheeler',price=20,
              evidence='isolated test only',hours=None)
    release=dict(start=start.isoformat(),spaces=2,hours=3,committed=True)
    data=dict(area=area,verified=True,until=(now()+timedelta(days=3)).isoformat(),release=release)
    client.post('/api/v1/driver-session')
    assert client.post(url,json=data).status_code==403
    register(client,administrator=True)
    assert client.post(url,json={**data,'release':{**release,'spaces':4}}).status_code==409
    with client.factory() as db:
        assert not db.scalar(select(Site)) and not db.scalar(select(Zone))
    r=client.post(url,json=data)
    assert r.status_code==201,r.text
    path=url+'/'+r.json()['id']
    assert client.post(url,json=data).status_code==409
    assert client.post(path+'/hours',json=release).status_code==409
    assert client.post(path+'/price',json={'price':30}).status_code==200
    base='/api/v1/bookings/'
    offers=base+'windows/'+r.json()['zone']+'?vehicle='
    assert client.get(offers+'car').json()==[]
    rows=client.get(offers+'two_wheeler').json()
    assert len(rows)==3 and '30' in rows[0]['charge']
    wid=rows[0]['id']
    assert client.post(base+'reserve/'+wid+'?vehicle=two_wheeler').status_code==201
    assert client.post(path+'/hours/'+wid,json={'allocation':0}).status_code==409
    assert client.post(path+'/hours/'+wid,json={'allocation':1}).status_code==200
    assert len(client.get(offers+'two_wheeler').json())==2
    assert len(client.get('/api/v1/admin/desk').json()['sites'][0]['windows'])==3
    bay_report=dict(free=['A1','A2'],occupied=['A3'],observed=True)
    assert client.post(path+'/bays',json=bay_report).status_code==200
    payload=client.get('/api/v1/parking-zones/'+r.json()['zone']).json()
    assert payload['counts']['remaining']==2 and payload['counts']['bays']['A3']=='occupied'
    assert client.post(path+'/bays',json={**bay_report,'occupied':['A1']}).status_code==422
