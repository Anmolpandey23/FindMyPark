"""Licensed current counts only. Bind each reviewed site to its exact capacity."""
import asyncio
import json
import os
from uuid import UUID, uuid5, NAMESPACE_URL
import httpx
from fastapi import HTTPException
from .db import SessionLocal, now
from .occupancy_feed import Snapshot, store_snapshot

URL='https://api.tomtom.com/search/2/parkingAvailability.json'
health={'state':'not_configured'}


def bindings():
    sites=json.loads(os.getenv('TOMTOM_MEASURED_SITES','[]'))
    if not isinstance(sites,list) or len(sites)>100:
        raise ValueError()
    result={}
    seen=set()
    for site in sites:
        zone=str(UUID(site['zone_id']))
        remote=str(UUID(site['parkingAvailability']))
        capacity=site['capacity']
        if zone in result or remote in seen or type(capacity) is not int or not 0<capacity<=100000:
            raise ValueError()
        result[zone]=(remote,capacity)
        seen.add(remote)
    return result


async def pull(client,key,zone,remote,capacity,license,factory=SessionLocal):
    response=await client.get(URL,params={'key':key,'parkingAvailability':remote})
    response.raise_for_status()
    payload=response.json()
    if payload['parkingAvailability']!=remote or len(payload['statuses'])!=1:
        raise ValueError()
    current=payload['statuses'][0]['current']
    empty=current['emptySpots']
    if type(empty) is not int or not 0<=empty<=capacity or not isinstance(current['updatedAt'],str):
        raise ValueError()
    if 'available' in current and current['available'] is not (empty>0):
        raise ValueError()
    snapshot=Snapshot(event_id=uuid5(NAMESPACE_URL,URL+remote+current['updatedAt']),
                      zone_id=zone,capacity=capacity,occupied=capacity-empty,acquired_at=current['updatedAt'])
    with factory() as db:
        return store_snapshot(snapshot,db,'TomTom Parking Availability',license,'provider_snapshot')


async def loop():
    key=os.getenv('TOMTOM_PARKING_KEY','').strip()
    license=os.getenv('TOMTOM_PARKING_LICENSE','').strip()
    try:
        sites=bindings()
    except (ValueError,KeyError,TypeError,AttributeError):
        health.update(state='invalid_configuration')
        return
    if not key or not license or not sites:
        return
    async with httpx.AsyncClient(timeout=8) as client:
        while True:
            accepted=0
            for zone,(remote,capacity) in sites.items():
                try:
                    await pull(client,key,zone,remote,capacity,license)
                    accepted+=1
                except (httpx.HTTPError,HTTPException,ValueError,TypeError,KeyError,IndexError):
                    # Never expose the query string, which contains the licensed key.
                    continue
            health.update(state='ok' if accepted==len(sites) else 'degraded',
                          checked_at=now().isoformat(),accepted=accepted,configured_sites=len(sites))
            await asyncio.sleep(60)
