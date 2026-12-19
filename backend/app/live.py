"""Real map records, deliberately separate from authoritative parking inventory.

Public endpoints support bounded local development. Configure dedicated providers
for deployment; none of these shared servers supplies live occupancy or an SLA.
"""
import asyncio
import hashlib
import math
import os
import time
from datetime import timedelta
import xml.etree.ElementTree as ET
import httpx
from sqlalchemy import select
from .db import ExternalCache, SessionLocal, now
from .domain import distance_m, parse_time

UA = {'User-Agent': os.getenv('PROVIDER_USER_AGENT', 'FindMyPark-local/0.2 (http://localhost:3000)')}
locks = {name: asyncio.Lock() for name in ('geocode','parking','route')}
last_request = {}
route_cache = {}


async def throttle(name):
    delay = 1.1-(time.monotonic()-last_request.get(name,0))
    if delay > 0:
        await asyncio.sleep(delay)
    last_request[name] = time.monotonic()


def get_cached(db,key,seconds):
    record=db.get(ExternalCache,key)
    if record and (now()-parse_time(record.fetched_at)).total_seconds() < seconds:
        return record.payload
    return None


def cache(db,key,payload):
    db.merge(ExternalCache(key=key,payload=payload,fetched_at=now().isoformat()))
    db.commit()
    return payload


async def geocode(db,query,lat,lon):
    key='geocode:'+hashlib.sha256(f'{query.casefold()}:{round(lat,2)}:{round(lon,2)}'.encode()).hexdigest()
    cached=get_cached(db,key,86400)
    if cached is not None:
        return cached
    async with locks['geocode']:
        cached=get_cached(db,key,86400)
        if cached is not None:
            return cached
        await throttle('geocode')
        async with httpx.AsyncClient(timeout=20,headers=UA) as client:
            r=await client.get(os.getenv('GEOCODER_URL','https://photon.komoot.io/api/'),params={'q':query,'lat':round(lat,2),'lon':round(lon,2),'limit':6})
            r.raise_for_status()
            body=r.json()
        items=[]
        seen=set()
        for feature in body.get('features',[]):
            p=feature['properties']
            coords=feature['geometry']['coordinates']
            identity=(p.get('osm_type'),p.get('osm_id'))
            if identity in seen:
                continue
            seen.add(identity)
            items.append({'name':p.get('name') or p.get('street') or query,'label':', '.join(dict.fromkeys(str(p[k]) for k in ('name','street','city','state','country') if p.get(k))),
                          'lat':coords[1],'lon':coords[0],'source':'Photon / OpenStreetMap','osm_id':p.get('osm_id')})
        return cache(db,key,{'items':items,'provider':'Photon / OpenStreetMap','fetched_at':now().isoformat(),'attribution':'© OpenStreetMap contributors · ODbL'})


def parse_osm_map(content,fetched_at):
    if len(content)>20_000_000 or b'<!DOCTYPE' in content.upper():
        raise ValueError('Unsupported or oversized map document')
    try:
        root=ET.fromstring(content)
    except ET.ParseError as exc:
        raise ValueError('Invalid map XML') from exc
    if root.tag!='osm' or root.find('remark') is not None:
        raise ValueError('Invalid OSM map response')
    nodes={e.get('id'):(float(e.get('lat')),float(e.get('lon'))) for e in root.findall('node')}
    roads=[]
    for road in root.findall('way'):
        tags={t.get('k'):t.get('v') for t in road.findall('tag')}
        if tags.get('highway') and tags.get('name'):
            road_points=[nodes[n.get('ref')] for n in road.findall('nd') if n.get('ref') in nodes]
            roads.append((tags['name'],road_points))
    def nearest_street(location):
        best=None
        best_distance=100.0
        lat,lon=location
        for name,line in roads:
            for start,end in zip(line,line[1:]):
                scale=math.cos(math.radians(lat))
                ax,ay=(start[1]-lon)*scale,start[0]-lat
                bx,by=(end[1]-lon)*scale,end[0]-lat
                dx,dy=bx-ax,by-ay
                t=max(0,min(1,-(ax*dx+ay*dy)/(dx*dx+dy*dy))) if dx or dy else 0
                metres=math.hypot(ax+t*dx,ay+t*dy)*111195
                if metres<best_distance:
                    best,best_distance=name,metres
        return best
    items=[]
    for e in root:
        if e.tag not in ('node','way','relation') or not (e.get('id') or '').isdigit():
            continue
        tags={t.get('k'):t.get('v') for t in e.findall('tag')}
        if tags.get('amenity') not in ('parking','motorcycle_parking'):
            continue
        points=[nodes[n.get('ref')] for n in e.findall('nd') if n.get('ref') in nodes]
        if e.tag=='relation':
            points=[(float(n.get('lat')),float(n.get('lon'))) for n in e.findall('member/nd') if n.get('lat') and n.get('lon')]
        elif e.findall('nd[@lat]'):
            points=[(float(n.get('lat')),float(n.get('lon'))) for n in e.findall('nd')]
        if e.tag=='node':
            location=nodes[e.get('id')]
        elif points:
            location=(sum(p[0] for p in points)/len(points),sum(p[1] for p in points)/len(points))
        else:
            continue
        if e.tag=='relation':
            points=[]
        if tags.get('access') in ('no','private'):
            access='Private / restricted according to OSM'
        else:
            access=tags.get('access','Not independently verified')
        vehicles=['two_wheeler'] if tags.get('amenity')=='motorcycle_parking' else []
        if tags.get('motorcar') in ('yes','designated'):
            vehicles.append('car')
        if tags.get('motorcycle') in ('yes','designated') and 'two_wheeler' not in vehicles:
            vehicles.append('two_wheeler')
        official_name=tags.get('name') or tags.get('name:en') or tags.get('name:mr')
        street=tags.get('addr:street') or nearest_street(location)
        name=official_name or (f"Parking near {street}" if street else f"Parking managed by {tags['operator']}" if tags.get('operator') else f"Parking area {tags.get('ref') or e.get('id')[-4:]}")
        items.append({'id':f'osm-{e.tag}-{e.get("id")}','name':name,
                      'official_name':official_name,'name_kind':'source_name' if official_name else 'location_description','nearby_street':street,
                      'source_reported_capacity':tags.get('capacity'),'source_reported_fee':tags.get('fee'),
                      'source_reported_hours':tags.get('opening_hours'),'source_reported_operator':tags.get('operator'),
                      'mode':'live','label':'OPENSTREETMAP RECORD','lat':location[0],'lon':location[1],
                      'vehicles':vehicles,'excluded_vehicles':[k for k,v in [('car',tags.get('motorcar')),('two_wheeler',tags.get('motorcycle'))] if v=='no'],
                      'vehicle_compatibility':'OSM-tagged; unverified' if vehicles else 'Unknown',
                      'legal_status':'unverified','authorization':None,'capacity':None,'capacity_source':None,
                      'pricing_label':'Unknown — no verified tariff','operating_hours':tags.get('opening_hours','Unknown; confirm on arrival'),
                      'access':access,'source':'OpenStreetMap','source_url':f'https://www.openstreetmap.org/{e.tag}/{e.get("id")}',
                      'source_updated_at':e.get('timestamp'),'fetched_at':fetched_at,'license':'ODbL',
                      'location_kind':'mapped point or approximate polygon centre',
                      'occupancy':{'state':'Unknown','expected_occupied':None,'expected_vacant':None,'vacancy_probability':None,'confidence':None,
                                   'last_observation':None,'source_breakdown':[],'model_version':'none','confidence_kind':'No occupancy feed'},
                      'geometry':{'type':'Polygon','coordinates':[[[p[1],p[0]] for p in points]]} if len(points)>=4 and points[0]==points[-1] else None})
    return items


async def refresh_map_snapshot(db,key,bbox,lat,lon):
    health_key='osm-status:'+key.removeprefix('osm-map:')
    checked_at=now()
    try:
        await throttle('parking')
        async with httpx.AsyncClient(timeout=30,headers=UA) as client:
            endpoint=os.getenv('OSM_MAP_URL','https://www.openstreetmap.org/api/0.6/map')
            r=await client.get(endpoint,params={'bbox':','.join(f'{x:.5f}' for x in bbox)})
            if r.status_code==400 and 'too many nodes' in r.text.lower():
                await throttle('parking')
                x,y=round(lon,2),round(lat,2)
                bbox=[x-.0075,y-.0075,x+.0075,y+.0075]
                r=await client.get(endpoint,params={'bbox':','.join(f'{v:.5f}' for v in bbox)})
            r.raise_for_status()
        stamp=now().isoformat()
        payload=cache(db,key,{'items':parse_osm_map(r.content,stamp),'fetched_at':stamp,'bbox':bbox,'schema_version':2})
        cache(db,health_key,{'status':'checked','last_attempt_at':stamp,'last_success_at':stamp,'retry_after':None})
        return payload
    except (httpx.HTTPError,ValueError,ET.ParseError):
        previous=db.get(ExternalCache,health_key)
        cache(db,health_key,{'status':'refresh_failed','last_attempt_at':checked_at.isoformat(),
                            'last_success_at':previous.payload.get('last_success_at') if previous else None,
                            'retry_after':(now()+timedelta(hours=1)).isoformat()})
        raise


async def refresh_known_maps(factory=SessionLocal):
    """Hourly sweep refreshes up to 12 existing map areas due for a daily check."""
    with factory() as db:
        records=db.scalars(select(ExternalCache).where(ExternalCache.key.like('osm-map:%')).order_by(ExternalCache.fetched_at)).all()
        processed=0
        for record in records:
            if processed>=12:
                break
            if record.payload.get('schema_version')==2 and (now()-parse_time(record.fetched_at)).total_seconds()<86400:
                continue
            bbox=record.payload.get('bbox',[])
            if len(bbox)!=4:
                continue
            health=db.get(ExternalCache,'osm-status:'+record.key.removeprefix('osm-map:'))
            if health and health.payload.get('retry_after') and parse_time(health.payload['retry_after'])>now():
                continue
            processed+=1
            try:
                async with locks['parking']:
                    await refresh_map_snapshot(db,record.key,bbox,(bbox[1]+bbox[3])/2,(bbox[0]+bbox[2])/2)
            except (httpx.HTTPError,ValueError,ET.ParseError):
                continue


async def parking(db,lat,lon,radius,vehicle):
    if in_region(lat,lon):
        region=get_cached(db,CITY_KEY,7*86400)
        if region:
            stale=(now()-parse_time(region['fetched_at'])).total_seconds()>=86400
            return map_results(db,region,CITY_KEY,lat,lon,radius,vehicle,
                               'City snapshot overdue for refresh.' if stale else None)
    # Quantized ~3km cell; provider sees an area, never a user's raw GPS reading.
    a=math.floor(lat/.03)*.03
    b=math.floor(lon/.03)*.03
    key=f'osm-map:{a:.2f}:{b:.2f}'
    payload_key=key
    payload=get_cached(db,key,86400)
    if payload is not None:
        bb=payload.get('bbox',[])
        if len(bb)!=4 or not(bb[0]<=lon<=bb[2] and bb[1]<=lat<=bb[3]):
            payload=None
    if payload is None:
        for record in db.scalars(select(ExternalCache).where(ExternalCache.key.like('osm-map:%'))):
            bb=record.payload.get('bbox',[])
            if len(bb)==4 and bb[0]<=lon<=bb[2] and bb[1]<=lat<=bb[3] and (now()-parse_time(record.fetched_at)).total_seconds()<86400:
                payload=record.payload
                payload_key=record.key
                break
    warning=None
    health=db.get(ExternalCache,'osm-status:'+key.removeprefix('osm-map:'))
    if payload is None and health and health.payload.get('retry_after') and parse_time(health.payload['retry_after'])>now():
        payload=get_cached(db,key,7*86400)
        if payload is not None:
            warning='Map refresh failed; showing the last map snapshot. A scheduled retry is pending. Occupancy is not supplied by this source.'
        else:
            raise ValueError('Map provider unavailable; scheduled retry pending')
    if payload is None:
        async with locks['parking']:
            payload=get_cached(db,key,86400)
            if payload is not None:
                bb=payload.get('bbox',[])
                if len(bb)!=4 or not(bb[0]<=lon<=bb[2] and bb[1]<=lat<=bb[3]):
                    payload=None
            if payload is None:
                bbox=[b,a,min(180,b+.03),min(90,a+.03)]
                try:
                    payload=await refresh_map_snapshot(db,key,bbox,lat,lon)
                except (httpx.HTTPError,ValueError,ET.ParseError):
                    payload=get_cached(db,key,7*86400)
                    if payload is None:
                        raise
                    warning='Provider unavailable; showing a cached map snapshot. Availability remains unknown.'
    return map_results(db,payload,payload_key,lat,lon,radius,vehicle,warning)


def map_results(db,payload,payload_key,lat,lon,radius,vehicle,warning):
    items=[]
    for z in payload['items']:
        if z.get('name') == 'Unnamed mapped parking':
            z = {**z, 'name': 'Mapped parking · ' + z['id'].replace('osm-', 'OSM ')}
        d=distance_m(lat,lon,z['lat'],z['lon'])
        if d<=radius and vehicle not in z.get('excluded_vehicles',[]) and (not z['vehicles'] or vehicle in z['vehicles']):
            items.append({**z,'distance_m':round(d),'map_checked_at':payload['fetched_at'],'map_refresh_due_at':(parse_time(payload['fetched_at'])+timedelta(days=1)).isoformat()})
    snapshot_health=db.get(ExternalCache,'osm-status:'+payload_key.removeprefix('osm-map:'))
    return {'items':sorted(items,key=lambda z:(z['distance_m'],z['id'])),'fetched_at':payload['fetched_at'],'coverage_bbox':payload['bbox'],
            'coverage':'Nagpur region · community map, incomplete coverage. Daily map checks do not measure vacancies.' if payload_key==CITY_KEY else 'Partial coverage: a bounded map snapshot near your search. It is not an exhaustive city inventory.',
            'map_checked_at':payload['fetched_at'],'map_refresh_due_at':(parse_time(payload['fetched_at'])+timedelta(days=1)).isoformat(),
            'map_refresh_status':snapshot_health.payload if snapshot_health else None,
            'warning':warning,'attribution':'© OpenStreetMap contributors · ODbL','occupancy_feed':'not connected'}


async def public_route(db,mode,start,end):
    key='route:'+hashlib.sha256(f'{mode}:{start}:{end}'.encode()).hexdigest()
    for old_key in list(route_cache):
        if time.monotonic()-route_cache[old_key][0]>600:
            del route_cache[old_key]
    if key in route_cache:
        return route_cache[key][1]
    env='OSRM_DRIVING_URL' if mode=='driving' else 'OSRM_WALKING_URL'
    base=os.getenv(env) or ('https://routing.openstreetmap.de/routed-car' if mode=='driving' else 'https://routing.openstreetmap.de/routed-foot')
    coords=f'{start[1]},{start[0]};{end[1]},{end[0]}'
    async with locks['route']:
        await throttle('route')
        async with httpx.AsyncClient(timeout=20,headers=UA) as client:
            r=await client.get(f'{base}/route/v1/{"driving" if mode=="driving" else "foot"}/{coords}',params={'overview':'full','geometries':'geojson','steps':'true','alternatives':'false'})
            r.raise_for_status()
            data=r.json()
    if data.get('code')!='Ok' or not data.get('routes'):
        return {'status':'unavailable','reason':'No navigable route returned by provider','route':None}
    route=data['routes'][0]
    if not isinstance(route.get('distance'),(int,float)) or not isinstance(route.get('duration'),(int,float)) or route.get('geometry',{}).get('type')!='LineString':
        raise ValueError('Invalid route response')
    payload={'status':'available','route':route,'provider':'OSRM / OpenStreetMap','calculated_at':now().isoformat(),
                         'traffic_adjusted':False,'attribution':'© OpenStreetMap contributors · routing by OSRM/FOSSGIS',
                         'warning':'Route time is a model estimate, not live traffic. Check signs, access and parking permission on arrival.'}
    if len(route_cache)>=100:
        route_cache.pop(next(iter(route_cache)))
    route_cache[key]=(time.monotonic(),payload)
    return payload

CITY = [78.9, 21.0, 79.3, 21.3]
CITY_KEY = 'nagpur-region-v1'
CITY_QUERY = '[out:xml][timeout:25];nwr["amenity"~"^(parking|motorcycle_parking)$"](21.0,78.9,21.3,79.3);out meta geom;'
CITY_URL = os.getenv('NAGPUR_OVERPASS_URL','https://maps.mail.ru/osm/tools/overpass/api/interpreter')
city_lock = asyncio.Lock()


def in_region(lat,lon):
    return CITY[0]<=lon<=CITY[2] and CITY[1]<=lat<=CITY[3]


def save_region(db,content):
    checked=now().isoformat()
    items=[z for z in parse_osm_map(content,checked) if in_region(z['lat'],z['lon'])]
    if not items:
        raise ValueError('No usable city records')
    # Preserve local street descriptions only for matching, unchanged OSM features.
    streets={}
    for record in db.scalars(select(ExternalCache).where(ExternalCache.key.like('osm-map:%'))):
        for z in record.payload.get('items',[]):
            if z.get('nearby_street'):
                streets[z['id'],z.get('source_updated_at')]=z['nearby_street']
    for z in items:
        street=streets.get((z['id'],z['source_updated_at']))
        if street and not z['official_name'] and not z['nearby_street']:
            z.update(name=f'Parking near {street}',nearby_street=street)
    return cache(db,CITY_KEY,dict(items=items,bbox=CITY,fetched_at=checked))


async def refresh_region(factory=SessionLocal):
    async with city_lock:
        with factory() as db:
            if get_cached(db,CITY_KEY,86400) or get_cached(db,'region-failure',3600):
                return
            try:
                async with httpx.AsyncClient(timeout=40,headers=UA) as client:
                    response=await client.get(CITY_URL,params={'data':CITY_QUERY})
                    response.raise_for_status()
                    save_region(db,response.content)
            except (httpx.HTTPError,ValueError,TypeError,KeyError):
                cache(db,'region-failure',{'failed_at':now().isoformat()})
                raise
