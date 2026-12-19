import os
from datetime import datetime, timedelta, timezone
import httpx
from .domain import imagery_task

STAC_URL = os.getenv('STAC_URL', 'https://stac.dataspace.copernicus.eu/v1')


async def imagery_search(bbox, days):
    at = datetime.now(timezone.utc)
    async with httpx.AsyncClient(timeout=20, follow_redirects=False) as client:
        response = await client.post(f'{STAC_URL}/search', json={
            'collections': ['sentinel-2-l2a'], 'bbox': bbox, 'limit': 10,
            'datetime': f'{(at-timedelta(days=days)).isoformat()}/{at.isoformat()}'})
        response.raise_for_status()
        body = response.json()
    results = []
    for item in body.get('features', []):
        props = item.get('properties', {})
        # Visible bands are 10m; metadata may not expose gsd consistently.
        resolution = props.get('gsd', 10)
        results.append({'id': item['id'], 'provider': 'Copernicus CDSE',
                        'acquired_at': props.get('datetime') or props.get('start_datetime'),
                        'ingested_at': at.isoformat(), 'bbox': item.get('bbox'),
                        'resolution_m': resolution, 'cloud_percentage': props.get('eo:cloud_cover'),
                        'license': props.get('license', 'Copernicus Sentinel Data Legal Notice'),
                        'license_reference': 'https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice',
                        'raw_reference': next((x['href'] for x in item.get('links', []) if x.get('rel') == 'self'), None),
                        'assessment': imagery_task(resolution, props.get('eo:cloud_cover'))})
    return results


async def route(mode, start, end):
    # A car graph does not become a foot graph by changing the URL profile.
    base = os.getenv('OSRM_DRIVING_URL' if mode == 'driving' else 'OSRM_WALKING_URL')
    if not base:
        return {'status': 'unavailable', 'reason': f'No verified {mode} routing deployment configured', 'route': None}
    coords = f'{start[1]},{start[0]};{end[1]},{end[0]}'
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.get(f'{base}/route/v1/{mode}/{coords}', params={'overview': 'full', 'geometries': 'geojson', 'alternatives': 'true'})
        response.raise_for_status()
        data = response.json()
    if data.get('code') != 'Ok' or not data.get('routes'):
        return {'status': 'unavailable', 'reason': 'Provider returned no route', 'route': None}
    return {'status': 'available', 'provider': 'configured OSRM deployment', 'attribution': '© OpenStreetMap contributors', 'route': data['routes'][0], 'alternatives': data['routes'][1:]}
