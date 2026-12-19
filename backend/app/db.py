"""Persistence shared by production PostgreSQL and explicitly limited local SQLite."""
import os
import uuid
from datetime import datetime, timezone
from sqlalchemy import JSON, Boolean, Float, ForeignKey, Integer, String, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from sqlalchemy import event


def now():
    return datetime.now(timezone.utc)


def uid():
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = 'users'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password: Mapped[str] = mapped_column(String(256))
    admin: Mapped[bool] = mapped_column(Boolean, default=False)


class Session(Base):
    __tablename__ = 'sessions'
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'))
    expires: Mapped[float] = mapped_column(Float)


class Consent(Base):
    __tablename__ = 'consent_records'
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), primary_key=True)
    granted: Mapped[bool] = mapped_column(Boolean)
    updated: Mapped[str] = mapped_column(String(40))
    policy_version: Mapped[str] = mapped_column(String(40), default='mobility-v1')


class Zone(Base):
    __tablename__ = 'parking_zones'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(160))
    mode: Mapped[str] = mapped_column(String(10), index=True)
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    vehicles: Mapped[list] = mapped_column(JSON)
    suspended: Mapped[bool] = mapped_column(Boolean, default=False)


class Authorization(Base):
    __tablename__ = 'parking_authorizations'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    zone_id: Mapped[str] = mapped_column(ForeignKey('parking_zones.id', ondelete='CASCADE'), unique=True)
    status: Mapped[str] = mapped_column(String(24))
    source: Mapped[str] = mapped_column(String(500))
    verified_at: Mapped[str] = mapped_column(String(40))
    valid_until: Mapped[str] = mapped_column(String(40))


class Capacity(Base):
    __tablename__ = 'parking_capacity'
    zone_id: Mapped[str] = mapped_column(ForeignKey('parking_zones.id', ondelete='CASCADE'), primary_key=True)
    spaces: Mapped[int] = mapped_column(Integer)
    source: Mapped[str] = mapped_column(String(500))
    verified_at: Mapped[str] = mapped_column(String(40))


class Observation(Base):
    __tablename__ = 'parking_observations'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    zone_id: Mapped[str] = mapped_column(ForeignKey('parking_zones.id', ondelete='CASCADE'), index=True)
    occupied: Mapped[int] = mapped_column(Integer)
    acquired_at: Mapped[str] = mapped_column(String(40), index=True)
    ingested_at: Mapped[str] = mapped_column(String(40))
    source: Mapped[str] = mapped_column(String(500))
    license: Mapped[str] = mapped_column(String(300))
    reliability: Mapped[float] = mapped_column(Float)


class Mobility(Base):
    __tablename__ = 'mobility_observations'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    timestamp: Mapped[str] = mapped_column(String(40), index=True)
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    accuracy: Mapped[float] = mapped_column(Float)
    classification: Mapped[str] = mapped_column(String(60))


class Feedback(Base):
    __tablename__ = 'user_feedback'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'))
    zone_id: Mapped[str] = mapped_column(ForeignKey('parking_zones.id', ondelete='CASCADE'))
    category: Mapped[str] = mapped_column(String(40))
    message: Mapped[str] = mapped_column(String(1000))
    timestamp: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(30), default='unverified')


class Imagery(Base):
    __tablename__ = 'satellite_imagery'
    id: Mapped[str] = mapped_column(String(200), primary_key=True)
    metadata_json: Mapped[dict] = mapped_column(JSON)


class Audit(Base):
    __tablename__ = 'audit_logs'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    actor: Mapped[str] = mapped_column(String(36))
    action: Mapped[str] = mapped_column(String(80))
    resource: Mapped[str] = mapped_column(String(200))
    timestamp: Mapped[str] = mapped_column(String(40))


DATABASE_URL = os.getenv('DATABASE_URL', 'sqlite:///./findmypark.db')
# Render exposes PostgreSQL URLs without a SQLAlchemy driver suffix. Use the
# psycopg 3 driver already pinned by this service instead of SQLAlchemy's
# default psycopg2 driver.
if DATABASE_URL.startswith('postgres://'):
    DATABASE_URL = 'postgresql+psycopg://' + DATABASE_URL.removeprefix('postgres://')
elif DATABASE_URL.startswith('postgresql://'):
    DATABASE_URL = 'postgresql+psycopg://' + DATABASE_URL.removeprefix('postgresql://')
engine = create_engine(DATABASE_URL, **({'connect_args': {'check_same_thread': False}} if DATABASE_URL.startswith('sqlite') else {}))
if DATABASE_URL.startswith('sqlite'):
    @event.listens_for(engine, 'connect')
    def enable_fk(connection, _):
        connection.execute('PRAGMA foreign_keys=ON')
SessionLocal = sessionmaker(engine, expire_on_commit=False)


def get_db():
    with SessionLocal() as db:
        yield db


class ExternalCache(Base):
    __tablename__ = 'external_cache'
    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    payload: Mapped[dict] = mapped_column(JSON)
    fetched_at: Mapped[str] = mapped_column(String(40))


class ImageryJob(Base):
    __tablename__ = 'imagery_processing_jobs'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    actor: Mapped[str] = mapped_column(ForeignKey('users.id'))
    status: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[str] = mapped_column(String(40))
    result: Mapped[dict] = mapped_column(JSON, default=dict)


class ParkingTerms(Base):
    __tablename__ = 'parking_pricing'
    zone_id: Mapped[str] = mapped_column(ForeignKey('parking_zones.id', ondelete='CASCADE'), primary_key=True)
    terms: Mapped[dict] = mapped_column(JSON)


class ZoneProfile(Base):
    __tablename__ = 'parking_zone_profiles'
    zone_id: Mapped[str] = mapped_column(ForeignKey('parking_zones.id', ondelete='CASCADE'), primary_key=True)
    data: Mapped[dict] = mapped_column(JSON)
    revision: Mapped[int] = mapped_column(Integer, default=1)


class Arrival(Base):
    __tablename__ = 'parking_arrivals'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'))
    zone_id: Mapped[str] = mapped_column(ForeignKey('parking_zones.id'))
    timestamp: Mapped[str] = mapped_column(String(40))
    outcome: Mapped[str] = mapped_column(String(40))


class InventoryChange(Base):
    __tablename__ = 'parking_inventory_changes'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    zone_id: Mapped[str] = mapped_column(ForeignKey('parking_zones.id'))
    actor: Mapped[str] = mapped_column(String(36))
    action: Mapped[str] = mapped_column(String(30))
    timestamp: Mapped[str] = mapped_column(String(40))
    snapshot: Mapped[dict] = mapped_column(JSON)


class MobilityEvidence(Base):
    __tablename__ = 'mobility_event_evidence'
    event_id: Mapped[str] = mapped_column(ForeignKey('mobility_observations.id', ondelete='CASCADE'), primary_key=True)
    zone_id: Mapped[str] = mapped_column(ForeignKey('parking_zones.id'))
    evidence: Mapped[dict] = mapped_column(JSON)


class CommunityOutcome(Base):
    __tablename__ = 'community_parking_outcomes'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'))
    place_id: Mapped[str] = mapped_column(String(100), index=True)
    timestamp: Mapped[str] = mapped_column(String(40))
    outcome: Mapped[str] = mapped_column(String(40))
    source_snapshot: Mapped[dict] = mapped_column(JSON)


class CountEvidence(Base):
    __tablename__ = 'parking_count_evidence'
    observation_id: Mapped[str] = mapped_column(ForeignKey('parking_observations.id', ondelete='CASCADE'), primary_key=True)
    data: Mapped[dict] = mapped_column(JSON)
