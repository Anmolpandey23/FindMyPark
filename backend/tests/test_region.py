import asyncio
import pytest
from app import live

worker=live.refresh_region
sample=b"""<osm>
<node id="1" lat="21.25" lon="79.24"><tag k="amenity" v="motorcycle_parking"/></node>
<way id="2"><nd lat="21.05" lon="78.96"/><nd lat="21.06" lon="78.96"/>
<tag k="amenity" v="parking"/><tag k="capacity" v="80"/></way>
<relation id="3"><member><nd lat="21.2" lon="79.15"/></member><tag k="amenity" v="parking"/></relation>
<node id="4" lat="22" lon="79"><tag k="amenity" v="parking"/></node>
</osm>"""


def test_city(client):
    with client.factory() as db:
        live.save_region(db,sample)
        def search(vehicle,radius=30000):
            return asyncio.run(live.parking(db,21.1458,79.0882,radius,vehicle))['items']
        assert len(search('two_wheeler'))==3
        cars=search('car')
        assert len(cars)==2 and not search('car',1000)
        assert all(z['legal_status']=='unverified' and z['capacity'] is None and z['occupancy']['state']=='Unknown' for z in cars)
        with pytest.raises(ValueError):
            live.save_region(db,sample.replace(b'</osm>',b'<remark>timeout</remark></osm>'))
        assert len(search('car'))==2


def test_region_backoff(client,monkeypatch):
    from unittest.mock import AsyncMock
    fetch=AsyncMock(side_effect=live.httpx.ConnectError('offline'))
    monkeypatch.setattr(live.httpx.AsyncClient,'get',fetch)
    with pytest.raises(live.httpx.ConnectError):
        asyncio.run(worker(client.factory))
    asyncio.run(worker(client.factory))
    assert fetch.await_count==1
