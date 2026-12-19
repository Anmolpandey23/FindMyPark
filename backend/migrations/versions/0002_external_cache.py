"""Persist independently sourced map snapshots and source timestamps."""
from alembic import op
from app.db import ExternalCache
revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade():
    ExternalCache.__table__.create(op.get_bind(),checkfirst=True)


def downgrade():
    ExternalCache.__table__.drop(op.get_bind(),checkfirst=True)
