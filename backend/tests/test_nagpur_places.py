from app import nagpur_places,live
from test_safety import register


def test_named_sites_vehicle_and_sources():
    cars=nagpur_places.nearby(21.1458,79.0882,30000,'car')
    bikes=nagpur_places.nearby(21.1458,79.0882,30000,'two_wheeler')
    assert len({v['id'] for v in bikes})==len(nagpur_places.PLACES)
    assert len(bikes)==len(cars)+3
    assert all(v['legal_status']=='unverified' and v['pricing'] is None and v['capacity'] is None and
               v['occupancy']['state']=='Unknown' and v['source_url'].startswith('https://') for v in bikes)
    assert all('two-wheeler' not in v['name'].lower() for v in cars)
    assert not nagpur_places.nearby(21,79,100,'car')
    assert [v['venue']['booking'] for v in cars if v['venue']['booking']]==[nagpur_places.PARKPLUS]
    for items,amount in [(cars,'₹40'),(bikes,'₹20')]:
        public=[v for v in items if 'Public' in v['venue']['categories']]
        assert len(public)==3 and all(amount in v['pricing_label'] and 'reported' in v['pricing_label'] for v in public)


def test_places_available_in_discovery_only(client,monkeypatch):
    async def empty(*args):
        return {'items':[]}
    monkeypatch.setattr(live,'parking',empty)
    params={'lat':21.1458,'lon':79.0882,'radius_m':30000}
    result=client.post('/api/v1/discovery/parking',json=params).json()['items']
    assert len(result)==8
    assert client.post('/api/v1/recommendations',json=params).json()['items']==[]
    register(client)
    assert client.post('/api/v1/bookings/interest/venue-itwari').json()['requested']
    assert client.get('/api/v1/bookings/mine').json()==[]
