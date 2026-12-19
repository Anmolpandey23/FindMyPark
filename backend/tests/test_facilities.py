import asyncio
import copy
from datetime import timedelta
import httpx
from app import facilities
from app.db import now
from test_safety import register


def sample_table(car=70):
    return f'''<html>Zone 03 General Parking Area Parking:
    <ul><li>Less than 3 hours</li><li>₹ {car}</li><li>₹ 160</li><li>₹ 50</li><li>₹ 50</li></ul>
    <ul><li>3 hours to less than 6 hours</li><li>Additional ₹ 70</li><li>Additional ₹ 390</li><li>Additional ₹ 50</li><li>Additional ₹ 50</li></ul>
    <ul><li>6 hours to less than 24 hours</li><li>Additional ₹ 170</li><li>Additional ₹ 950</li><li>Additional ₹ 60</li><li>Additional ₹ 130</li></ul>
    <ul><li>For every next 24 hours or part thereof</li><li>Additional ₹ 500</li><li>Additional ₹ 1440</li><li>Additional ₹ 140</li><li>Additional 430</li></ul>Monthly Pass</html>'''


def test_directory_never_becomes_legal_or_vacant_inventory(client):
    b=client.get('/api/v1/facilities').json()
    assert b['total']==5 and len({f['id'] for f in b['items']})==5
    assert all(not f['recommendation_eligible'] and not f['entrance_verified'] and f['occupancy']=='Unknown' for f in b['items'])
    assert all(f['price_kind']=='unknown' for f in b['items'])
    assert client.post('/api/v1/recommendations',json={'lat':21.14,'lon':79.08}).json()['total']==0
    hotel=next(f for f in b['items'] if f['id']=='le-meridien-nagpur-parking')
    assert hotel['access']=='hotel_guests_only'
    assert 'not free public' in hotel['last_reviewed_price_note']


def test_source_refresh_tariff_change_failure_and_cooldown(client):
    f=facilities.FACILITIES[0]
    calls=[]
    def handler(request):
        calls.append(str(request.url))
        return httpx.Response(200,headers={'content-type':'text/html'},text=sample_table(80))
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as remote:
            result=await facilities.refresh_one(f,client.factory,remote)
            assert result['status']=='source_checked' and result['tariff_changed']
            assert result['tariff_rows'][0]['car_inr']==80
            again=await facilities.refresh_one(f,client.factory,remote)
            assert again==result and len(calls)==1
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r:httpx.Response(503))) as remote:
            failed=await facilities.refresh_one(f,client.factory,remote,force=True)
            assert failed['status']=='review_required_or_source_unavailable'
            assert failed['tariff_rows'] is None and failed['last_success_at']
            assert facilities.payload(f,failed)['tariff_rows']==[]
    asyncio.run(run())


def test_parser_rejects_dropoff_incomplete_and_duplicate_tables():
    import pytest
    for content in ['Premium Pick-up ₹360',facilities.text(sample_table()).replace('₹ 50','unknown'),facilities.text(sample_table())+' Parking: extra']:
        with pytest.raises(ValueError):
            facilities.airport_tariff(content)
    rows=facilities.airport_tariff(facilities.text(sample_table()))
    assert rows[0]['additional'] is False and rows[1]['additional'] is True
    assert rows[-1]['two_wheeler_inr']==140


def test_review_expiry_and_stale_checks_do_not_reapprove(client):
    f=copy.deepcopy(facilities.FACILITIES[0])
    cache={'status':'source_checked','checked_at':now().isoformat(),'tariff_rows':f['tariff_rows']}
    f['review_due_at']=(now()-timedelta(seconds=1)).isoformat()
    result=facilities.payload(f,cache)
    assert result['evidence_status']=='editorial_review_overdue' and result['price_kind']=='unknown'
    cache['checked_at']=(now()-timedelta(hours=3)).isoformat()
    assert facilities.payload(f,cache)['source_check_stale']
    assert not facilities.payload(f,cache)['recommendation_eligible']


def test_refresh_requires_admin_and_fixed_registry(client):
    assert client.post('/api/v1/facilities/nagpur-airport-zone-03/refresh').status_code==401
    register(client,administrator=True)
    assert client.post('/api/v1/facilities/unknown/refresh').status_code==404


def test_fetch_rejects_redirects_and_oversized_documents():
    import pytest
    async def run():
        for response in [httpx.Response(302,headers={'location':'https://untrusted.invalid'}),httpx.Response(200,headers={'content-type':'text/html'},content=b'x'*(facilities.MAX_BYTES+1))]:
            async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r:response)) as remote:
                with pytest.raises(ValueError):
                    await facilities.fetch_document(remote,'https://configured.example/')
    asyncio.run(run())


def test_missing_evidence_anchor_never_confirms_facility(client):
    f=facilities.FACILITIES[1]
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r:httpx.Response(200,headers={'content-type':'text/html'},text='<h1>Unrelated retail home page</h1>'))) as remote:
            result=await facilities.refresh_one(f,client.factory,remote)
            assert result['status']=='review_required_or_source_unavailable'
            assert facilities.payload(f,result)['evidence_status']=='source_needs_review'
    asyncio.run(run())


def test_operator_rates_in_discovery(client,monkeypatch):
    from app import venues,live
    f=facilities.FACILITIES[0]
    monkeypatch.setitem(f,'review_due_at',(now()+timedelta(days=1)).isoformat())
    with client.factory() as db:
        check={'status':'source_checked','checked_at':now().isoformat(),
               'tariff_rows':facilities.airport_tariff(facilities.text(sample_table(80)))}
        live.cache(db,'facility:'+f['id'],check)
        def read(vehicle):
            return venues.nearby(db,21.14,79.08,30000,vehicle)[0]
        assert read('car')['venue']['rates'][0]['amount']==80
        assert read('two_wheeler')['venue']['rates'][0]['amount']==50
        assert read('car')['legal_status']=='unverified'
        assert not venues.nearby(db,21.14,79.08,500,'car')
        live.cache(db,'facility:'+f['id'],{**check,'checked_at':(now()-timedelta(minutes=20)).isoformat()})
        assert read('car')['pricing'] is None
        live.cache(db,'facility:'+f['id'],{**check,'status':'review_required_or_source_unavailable'})
        assert not venues.nearby(db,21.14,79.08,30000,'car')
