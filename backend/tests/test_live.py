from datetime import timedelta
import httpx
import pytest
from app import live
from app.db import ExternalCache, now

XML=b'''<osm><node id="1" lat="21.14" lon="79.08"/><node id="2" lat="21.141" lon="79.08"/><node id="3" lat="21.141" lon="79.081"/><way id="20" timestamp="2026-12-01T00:00:00Z"><nd ref="1"/><nd ref="2"/><nd ref="3"/><nd ref="1"/><tag k="amenity" v="parking"/><tag k="capacity" v="100"/><tag k="fee" v="no"/><tag k="motorcar" v="no"/></way></osm>'''


def test_map_records_never_become_authorizations_or_counted_vacancy():
    records=live.parse_osm_map(XML,now().isoformat())
    assert len(records)==1
    r=records[0]
    assert r['legal_status']=='unverified' and r['authorization'] is None
    assert r['capacity'] is None and 'Unknown' in r['pricing_label']
    assert r['occupancy']['state']=='Unknown' and r['occupancy']['expected_vacant'] is None
    assert r['source_url']=='https://www.openstreetmap.org/way/20'
    assert r['source_updated_at']=='2026-12-01T00:00:00Z'
    assert r['geometry']['type']=='Polygon'
    assert 'car' in r['excluded_vehicles']


def test_no_xml_entities_or_invalid_documents():
    for content in (b'<!DOCTYPE x><osm/>',b'<html/>'):
        with pytest.raises(ValueError):
            live.parse_osm_map(content,now().isoformat())


def test_geocode_returns_real_provider_points_and_deduplicates(client,monkeypatch):
    calls=[]
    async def get(self,url,**kwargs):
        calls.append(kwargs)
        feature={'properties':{'name':'TEST landmark','city':'TEST city','osm_type':'N','osm_id':1},'geometry':{'coordinates':[79.1,21.1]}}
        return httpx.Response(200,json={'features':[feature,feature]},request=httpx.Request('GET',url))
    monkeypatch.setattr(httpx.AsyncClient,'get',get)
    body={'query':'TEST landmark','lat':21.12345,'lon':79.12345}
    first=client.post('/api/v1/geo/search',json=body)
    assert first.status_code==200
    assert len(first.json()['items'])==1
    assert first.json()['items'][0]['lat']==21.1
    assert calls[0]['params']['lat']==21.12
    assert client.post('/api/v1/geo/search',json=body).json()==first.json()
    assert len(calls)==1


def test_discovery_persists_provenance_and_filters_vehicle(client,monkeypatch):
    # Isolate the single-feature OSM fixture from the independent city catalog.
    from app import nagpur_places
    monkeypatch.setattr(nagpur_places,'PLACES',{})
    async def get(self,url,**kwargs):
        return httpx.Response(200,content=XML,request=httpx.Request('GET',url))
    monkeypatch.setattr(httpx.AsyncClient,'get',get)
    body={'lat':21.14,'lon':79.08,'mode':'live','vehicle':'car'}
    result=client.post('/api/v1/discovery/parking',json=body)
    assert result.status_code==200 and result.json()['items']==[]
    body['vehicle']='two_wheeler'
    data=client.post('/api/v1/discovery/parking',json=body).json()
    assert data['items'][0]['legal_status']=='unverified'
    assert client.post('/api/v1/recommendations',json=body).json()['items']==[]
    body['mode']='demo'
    assert client.post('/api/v1/discovery/parking',json=body).status_code==422


def test_source_outage_never_becomes_empty_parking_result(client,monkeypatch):
    async def fail(*args,**kwargs):
        raise httpx.ConnectError('TEST outage')
    monkeypatch.setattr(httpx.AsyncClient,'get',fail)
    response=client.post('/api/v1/discovery/parking',json={'lat':21.14,'lon':79.08})
    assert response.status_code==503
    assert 'does not mean' in response.json()['error']['message']


def test_stale_snapshot_explicitly_marked_on_outage(client,monkeypatch):
    async def fail(*args,**kwargs):
        raise httpx.ConnectError('TEST outage')
    monkeypatch.setattr(httpx.AsyncClient,'get',fail)
    import math
    a=math.floor(21.14/.03)*.03
    b=math.floor(79.08/.03)*.03
    with client.factory() as db:
        db.add(ExternalCache(key=f'osm-map:{a:.2f}:{b:.2f}',payload={'items':[],'bbox':[b,a,b+.03,a+.03],'fetched_at':(now()-timedelta(days=2)).isoformat()},fetched_at=(now()-timedelta(days=2)).isoformat()))
        db.commit()
    response=client.post('/api/v1/discovery/parking',json={'lat':21.14,'lon':79.08})
    assert response.status_code==200 and 'cached' in response.json()['warning']


def test_driving_and_walking_use_distinct_graphs_and_return_geometry(client,monkeypatch):
    urls=[]
    live.route_cache.clear()
    async def get(self,url,**kwargs):
        urls.append(url)
        return httpx.Response(200,json={'code':'Ok','routes':[{'distance':1234,'duration':125,'geometry':{'type':'LineString','coordinates':[[79,21],[79.01,21.01]]}}]},request=httpx.Request('GET',url))
    monkeypatch.setattr(httpx.AsyncClient,'get',get)
    monkeypatch.delenv('OSRM_DRIVING_URL',raising=False)
    monkeypatch.delenv('OSRM_WALKING_URL',raising=False)
    body={'start':{'lat':21,'lon':79},'end':{'lat':21.01,'lon':79.01}}
    for mode in ('driving','walking'):
        data=client.post(f'/api/v1/routes/{mode}',json=body).json()
        assert data['route']['geometry']['type']=='LineString'
        assert data['traffic_adjusted'] is False
    assert '/routed-car/' in urls[0] and '/routed-foot/' in urls[1]
    # Privacy: routes are transient in memory and never stored as DB location history.
    with client.factory() as db:
        assert db.query(ExternalCache).count()==0
    live.route_cache.clear()


def test_malformed_route_rejected(client,monkeypatch):
    live.route_cache.clear()
    async def get(self,url,**kwargs):
        return httpx.Response(200,json={'code':'Ok','routes':[{'distance':100,'duration':20}]},request=httpx.Request('GET',url))
    monkeypatch.setattr(httpx.AsyncClient,'get',get)
    response=client.post('/api/v1/routes/driving',json={'start':{'lat':0,'lon':0},'end':{'lat':.01,'lon':.01}})
    assert response.status_code==503


def test_dense_map_area_shrinks_once_instead_of_unbounded_retries(client,monkeypatch):
    calls=[]
    async def get(self,url,**kwargs):
        calls.append(kwargs['params']['bbox'])
        if len(calls)==1:
            return httpx.Response(400,text='You requested too many nodes (limit is 50000)',request=httpx.Request('GET',url))
        return httpx.Response(200,content=XML,request=httpx.Request('GET',url))
    monkeypatch.setattr(httpx.AsyncClient,'get',get)
    data=client.post('/api/v1/discovery/parking',json={'lat':21.14,'lon':79.08,'vehicle':'two_wheeler'}).json()
    assert len(calls)==2
    bbox=data['coverage_bbox']
    assert bbox[2]-bbox[0] < .02 and bbox[3]-bbox[1] < .02


def test_readable_street_description_never_becomes_official_name_or_live_count():
    xml=b'''<osm><node id="1" lat="21.14" lon="79.08"/><node id="2" lat="21.141" lon="79.08"/><node id="3" lat="21.141" lon="79.081"/><node id="4" lat="21.14" lon="79.0801"/><node id="5" lat="21.141" lon="79.0801"/><way id="1"><nd ref="4"/><nd ref="5"/><tag k="highway" v="residential"/><tag k="name" v="TEST Street"/></way><way id="20"><nd ref="1"/><nd ref="2"/><nd ref="3"/><nd ref="1"/><tag k="amenity" v="parking"/><tag k="capacity" v="100"/><tag k="opening_hours" v="24/7"/><tag k="fee" v="no"/></way></osm>'''
    r=live.parse_osm_map(xml,now().isoformat())[0]
    assert r['name']=='Parking near TEST Street'
    assert r['official_name'] is None and r['name_kind']=='location_description'
    assert r['source_reported_capacity']=='100' and r['capacity'] is None
    assert r['source_reported_hours']=='24/7'
    assert r['source_reported_fee']=='no' and 'Unknown' in r['pricing_label']
    assert r['occupancy']['state']=='Unknown' and r['legal_status']=='unverified'


refresh_worker=live.refresh_known_maps


def test_daily_background_refresh_preserves_original_edit_date_and_new_check(client,monkeypatch):
    import asyncio
    calls=[]
    async def get(self,url,**kwargs):
        calls.append(kwargs)
        return httpx.Response(200,content=XML,request=httpx.Request('GET',url))
    monkeypatch.setattr(httpx.AsyncClient,'get',get)
    stamp=(now()-timedelta(days=2)).isoformat()
    with client.factory() as db:
        db.add(ExternalCache(key='osm-map:21.12:79.08',payload={'items':[],'bbox':[79.08,21.12,79.11,21.15],'fetched_at':stamp,'schema_version':2},fetched_at=stamp))
        db.commit()
    asyncio.run(refresh_worker(client.factory))
    asyncio.run(refresh_worker(client.factory))
    assert len(calls)==1
    with client.factory() as db:
        record=db.get(ExternalCache,'osm-map:21.12:79.08')
        assert record.fetched_at!=stamp
        assert record.payload['items'][0]['source_updated_at']=='2026-12-01T00:00:00Z'
        assert db.get(ExternalCache,'osm-status:21.12:79.08').payload['status']=='checked'


def test_daily_failure_retains_snapshot_and_backs_off(client,monkeypatch):
    import asyncio
    calls=[]
    async def fail(*args,**kwargs):
        calls.append(1)
        raise httpx.ConnectError('TEST outage')
    monkeypatch.setattr(httpx.AsyncClient,'get',fail)
    stamp=(now()-timedelta(days=2)).isoformat()
    with client.factory() as db:
        db.add(ExternalCache(key='osm-map:21.12:79.08',payload={'items':[],'bbox':[79.08,21.12,79.11,21.15],'fetched_at':stamp,'schema_version':2},fetched_at=stamp))
        db.commit()
    asyncio.run(refresh_worker(client.factory))
    asyncio.run(refresh_worker(client.factory))
    assert len(calls)==1
    with client.factory() as db:
        assert db.get(ExternalCache,'osm-map:21.12:79.08').fetched_at==stamp
        health=db.get(ExternalCache,'osm-status:21.12:79.08').payload
        assert health['status']=='refresh_failed' and health['retry_after']


def test_overlapping_cached_area_reports_its_own_refresh_health(client):
    stamp=now().isoformat()
    with client.factory() as db:
        db.add(ExternalCache(key='osm-map:other',payload={'items':[],'bbox':[79.07,21.12,79.09,21.16],'fetched_at':stamp,'schema_version':2},fetched_at=stamp))
        db.add(ExternalCache(key='osm-status:other',payload={'status':'checked','last_success_at':stamp},fetched_at=stamp))
        db.commit()
    response=client.post('/api/v1/discovery/parking',json={'lat':21.14,'lon':79.08})
    assert response.status_code==200
    assert response.json()['map_refresh_status']['status']=='checked'
    assert response.json()['map_checked_at']==stamp
