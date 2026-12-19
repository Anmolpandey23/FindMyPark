"""Capacity-bound provenance for fresh measured counts."""
from alembic import op
from app.db import CountEvidence
revision='0008'
down_revision='0007'
branch_labels=None
depends_on=None


def upgrade():
    CountEvidence.__table__.create(op.get_bind(),checkfirst=True)


def downgrade():
    CountEvidence.__table__.drop(op.get_bind(),checkfirst=True)
