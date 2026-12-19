"""Initial schema with PostGIS generated geography and GiST index."""
from alembic import op
from app.db import Base
revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    if bind.dialect.name == 'postgresql':
        op.execute('CREATE EXTENSION IF NOT EXISTS postgis')
    Base.metadata.create_all(bind)
    if bind.dialect.name == 'postgresql':
        op.execute('ALTER TABLE parking_zones ADD COLUMN location geography(Point,4326) GENERATED ALWAYS AS (ST_SetSRID(ST_MakePoint(lon,lat),4326)::geography) STORED')
        op.execute('CREATE INDEX ix_parking_zones_location ON parking_zones USING GIST(location)')
        op.execute('ALTER TABLE parking_zones ADD CONSTRAINT valid_coordinates CHECK (lat BETWEEN -90 AND 90 AND lon BETWEEN -180 AND 180)')


def downgrade():
    Base.metadata.drop_all(op.get_bind())
