"""Structured permission schedules and explicit arrival outcomes."""
from alembic import op
from app.db import ZoneProfile, Arrival, InventoryChange
revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


def upgrade():
    ZoneProfile.__table__.create(op.get_bind(), checkfirst=True)
    Arrival.__table__.create(op.get_bind(), checkfirst=True)
    InventoryChange.__table__.create(op.get_bind(), checkfirst=True)


def downgrade():
    InventoryChange.__table__.drop(op.get_bind(), checkfirst=True)
    Arrival.__table__.drop(op.get_bind(), checkfirst=True)
    ZoneProfile.__table__.drop(op.get_bind(), checkfirst=True)
