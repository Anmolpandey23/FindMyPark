"""Requires a separate migrated PostGIS database; never silently substitutes SQLite."""
import os
import pytest
from sqlalchemy import create_engine, text


@pytest.mark.skipif(not os.getenv('POSTGIS_TEST_URL'), reason='POSTGIS_TEST_URL not supplied; PostGIS not verified locally')
def test_postgis_generated_geography_and_radius():
    engine=create_engine(os.environ['POSTGIS_TEST_URL'])
    with engine.connect() as connection:
        transaction=connection.begin()
        connection.execute(text("INSERT INTO parking_zones(id,name,mode,lat,lon,vehicles,suspended) VALUES ('postgis-fixture','TEST','demo',21.14,79.08,'[\"car\"]',false)"))
        point=connection.execute(text("SELECT ST_Y(location::geometry), ST_X(location::geometry) FROM parking_zones WHERE id='postgis-fixture'")).one()
        assert point==(21.14,79.08)
        count=connection.scalar(text("SELECT count(*) FROM parking_zones WHERE id='postgis-fixture' AND ST_DWithin(location,ST_SetSRID(ST_MakePoint(79.08,21.14),4326)::geography,10)"))
        assert count==1
        transaction.rollback()
    engine.dispose()
