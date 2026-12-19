"""Dated context for a known parking point. No user GPS is sent."""
import asyncio
from fastapi import APIRouter, Depends, HTTPException
from starlette.concurrency import run_in_threadpool
from . import imagery_pipeline, live, venues
from .db import Zone, get_db

router=APIRouter(prefix='/api/v1/parking')
lock=asyncio.Lock()


def point(db,ident):
    venue=venues.location(ident)
    if venue:
        return venue
    zone=db.get(Zone,ident)
    if zone and zone.mode=='live':
        return zone.lat,zone.lon,zone.name
    region=live.get_cached(db,live.CITY_KEY,7*86400) or {}
    for item in region.get('items',[]):
        if item['id']==ident:
            return item['lat'],item['lon'],item['name']
    raise HTTPException(404,'Parking location unavailable')


@router.get('/{ident}/satellite')
async def preview(ident:str,db=Depends(get_db)):
    lat,lon,_=point(db,ident)
    if not live.in_region(lat,lon):
        raise HTTPException(404,'Outside Nagpur preview coverage')
    key=f'area:{lat:.5f}:{lon:.5f}'
    image=live.get_cached(db,key,86400)
    if image:
        return image
    if lock.locked() or live.get_cached(db,'retry:'+key,300):
        raise HTTPException(503,'Satellite preview temporarily unavailable')
    async with lock:
        bbox=[lon-.007,lat-.0036,lon+.007,lat+.0036]
        try:
            source,meta=await imagery_pipeline.sentinel_scene(bbox,14)
            data=await run_in_threadpool(imagery_pipeline.process_raster,source,meta,bbox)
            if data['status']!='broad_area_only' or data['width']<140 or data['height']<75:
                raise ValueError('Scene does not cover this area')
            result={k:data[k] for k in ('preview_data_url','acquired_at','resolution_m','provider','license_reference','id')}
        except Exception:
            live.cache(db,'retry:'+key,{'retry':True})
            raise HTTPException(503,'No usable recent satellite scene')
        return live.cache(db,key,result)
