"""Reviewed operator-documented facilities, separate from legally eligible bay inventory.

Only fixed curated HTTPS URLs are fetched. No discovered text can authorize a Zone.
"""
import asyncio
import copy
import hashlib
import json
import re
from html.parser import HTMLParser
from pathlib import Path

import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from .db import ExternalCache, SessionLocal, User, get_db, now
from .domain import parse_time
from .security import admin

router = APIRouter(prefix='/api/v1/facilities', tags=['Operator-documented parking'])
FACILITIES = json.loads((Path(__file__).parent / 'data/nagpur_facilities.json').read_text())
INTERVAL = 3600
PRICE_INTERVAL = 900
MAX_BYTES = 2_000_000


class Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self.hidden = max(0, self.hidden - 1)

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def text(html):
    parser = Text()
    parser.feed(html)
    return ' '.join(' '.join(parser.parts).split())


def airport_tariff(content):
    """Parse only the reviewed General Parking table. Never confuse drop-off fees."""
    if content.count('Parking:') != 1:
        raise ValueError('General-parking section changed')
    section = content.split('Parking:', 1)[1].split('Monthly Pass', 1)[0]
    rows = []
    for label in ('Less than 3 hours', '3 hours to less than 6 hours', '6 hours to less than 24 hours', 'For every next 24 hours or part thereof'):
        prefix = r'Additional\s+' if rows else ''
        money = prefix + r'₹\s*(\d+)'
        pattern = re.escape(label) + r'\s+' + money + r'\s+' + money + r'\s+' + money + r'\s+' + prefix + r'(?:₹\s*)?(\d+)'
        matches = re.findall(pattern, section)
        if len(matches) != 1:
            raise ValueError('Tariff layout changed or incomplete')
        values = list(map(int, matches[0]))
        if not all(0 < v <= 100000 for v in values):
            raise ValueError('Invalid tariff amount')
        rows.append({'duration':label, 'car_inr':values[0], 'two_wheeler_inr':values[2], 'additional':bool(rows)})
    return rows


async def fetch_document(client, url):
    # No redirects: a moved document needs review, not a new implicit trusted host.
    async with client.stream('GET', url, headers={'User-Agent':'FindMyPark/0.4 source-check (local pilot)'}) as response:
        if response.status_code != 200 or 'text/html' not in response.headers.get('content-type', ''):
            raise ValueError('Source unavailable, redirected or unexpected content')
        chunks = bytearray()
        async for chunk in response.aiter_bytes():
            chunks.extend(chunk)
            if len(chunks) > MAX_BYTES:
                raise ValueError('Source exceeds safe fetch limit')
        return text(chunks.decode('utf-8', errors='replace'))


async def refresh_one(facility, factory=SessionLocal, client=None, force=False):
    interval = PRICE_INTERVAL if facility['id']=='nagpur-airport-zone-03' else INTERVAL
    key = 'facility:' + facility['id']
    with factory() as db:
        previous = db.get(ExternalCache, key)
        if previous and not force and (now() - parse_time(previous.fetched_at)).total_seconds() < interval:
            return previous.payload
        old = copy.deepcopy(previous.payload) if previous else None
    stamp = now().isoformat()
    result = {'checked_at':stamp, 'status':'unavailable', 'tariff_rows':None, 'occupancy_feed':False}
    own_client = client is None
    if own_client:
        client = httpx.AsyncClient(timeout=httpx.Timeout(12, connect=5), follow_redirects=False)
    try:
        documents = []
        tariffs = None
        for check in facility['checks']:
            content = await fetch_document(client, check['url'])
            if not all(anchor.casefold() in content.casefold() for anchor in check['anchors']):
                raise ValueError('Reviewed parking evidence changed; human review required')
            if check.get('parser') == 'airport_tariff':
                tariffs = airport_tariff(content)
            documents.append({'url':check['url'], 'sha256':hashlib.sha256(content.encode()).hexdigest()})
        result.update(status='source_checked', documents=documents, tariff_rows=tariffs, last_success_at=stamp)
        if tariffs is not None:
            result['tariff_changed'] = tariffs != (old.get('tariff_rows') if old and old.get('tariff_rows') else facility['tariff_rows'])
    except (httpx.HTTPError, ValueError):
        result['status'] = 'review_required_or_source_unavailable'
        result['last_success_at'] = old.get('last_success_at') if old else None
    finally:
        if own_client:
            await client.aclose()
    with factory() as db:
        db.merge(ExternalCache(key=key, payload=result, fetched_at=stamp))
        # Bounded history of changes/failures, not full copies of third-party pages.
        history_key = 'facility-history:' + facility['id']
        record = db.get(ExternalCache, history_key)
        history = list(record.payload.get('items', [])) if record else []
        if not old or old.get('status') != result['status'] or old.get('tariff_rows') != result['tariff_rows']:
            history.append({'at':stamp, 'status':result['status'], 'tariff_rows':result['tariff_rows']})
        db.merge(ExternalCache(key=history_key, payload={'items':history[-100:]}, fetched_at=stamp))
        db.commit()
    return result


async def refresh_all():
    # Sequential bounded requests; small registry only. Not a crawler.
    for facility in FACILITIES:
        await refresh_one(facility)
        await asyncio.sleep(0)


def payload(facility, cached=None, at=None):
    at = at or now()
    item = {k:copy.deepcopy(v) for k,v in facility.items() if k != 'checks'}
    item['review_current'] = at < parse_time(facility['review_due_at'])
    item['source_check'] = cached or {'status':'not_yet_checked', 'checked_at':None, 'occupancy_feed':False}
    item['source_check_stale'] = not cached or (at - parse_time(cached['checked_at'])).total_seconds() > INTERVAL * 2
    item['evidence_status'] = 'operator_documented' if item['review_current'] else 'editorial_review_overdue'
    if cached and cached['status'] != 'source_checked':
        item['evidence_status'] = 'source_needs_review'
    if cached and cached.get('tariff_rows') is not None and cached['status'] == 'source_checked' and not item['source_check_stale'] and item['review_current']:
        item['tariff_rows'] = cached['tariff_rows']
        item['price_note'] = 'Source-checked General Parking slabs. Later rows are additional charges; no free period. Confirm signage. Pick-up/drop-off tariffs differ.'
        item['tariff_as_of'] = cached['checked_at']
    else:
        item['tariff_as_of'] = facility['reviewed_at']
    item['price_currently_confirmed'] = bool(item['review_current'] and cached and cached['status'] == 'source_checked' and not item['source_check_stale'])
    # Retain historical notes, but suppress actionable price claims once review fails/expires.
    if not item['review_current'] or (cached and cached['status'] != 'source_checked') or item['source_check_stale']:
        item['last_reviewed_price_note'] = item['price_note']
        item['price_note'] = 'Current price not confirmed. Open the operator source or contact the facility.'
        item['price_kind'] = 'unknown'
        item['tariff_rows'] = []
    return item


@router.get('')
def facilities(db: Session = Depends(get_db)):
    items = []
    for f in FACILITIES:
        record = db.get(ExternalCache, 'facility:' + f['id'])
        items.append(payload(f, record.payload if record else None))
    return {'items':items, 'total':len(items), 'source_check_interval_seconds':INTERVAL,'airport_price_interval_seconds':PRICE_INTERVAL,
            'scope':'Nagpur city-wide operator-documented directory, not nearby eligible recommendations',
            'warning':'Facility existence is documented by its operator. Exact entrances, legal authorization and parking hours still require review. Vacancy is unknown. Source checks run hourly while the API is running; editorial review is not renewed automatically.'}


@router.post('/{facility_id}/refresh')
async def refresh(facility_id: str, user: User = Depends(admin)):
    facility = next((f for f in FACILITIES if f['id'] == facility_id), None)
    if not facility:
        raise HTTPException(404, 'Unknown curated facility')
    # No force option: an authenticated user cannot turn this endpoint into a crawler.
    return await refresh_one(facility)
