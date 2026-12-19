import os
os.environ['RATE_LIMIT'] = '10000'
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient
from app.db import Base, get_db
from app.main import app, requests


@pytest.fixture
def client(monkeypatch):
    from unittest.mock import AsyncMock
    from app import facilities, live
    monkeypatch.setattr(facilities, "refresh_all", AsyncMock())
    monkeypatch.setattr(live, "refresh_region", AsyncMock())
    monkeypatch.setattr(live, "refresh_known_maps", AsyncMock())
    engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
    with engine.connect() as connection:
        connection.exec_driver_sql('PRAGMA foreign_keys=ON')
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    def override():
        with factory() as db:
            yield db
    app.dependency_overrides[get_db] = override
    requests.clear()
    with TestClient(app) as test_client:
        test_client.factory = factory
        yield test_client
    app.dependency_overrides.clear()
    engine.dispose()
