"""Keep uncertain geofence evidence separate from counted occupancy."""
from alembic import op
from app.db import MobilityEvidence
revision='0006'
down_revision='0005'
branch_labels=None
depends_on=None


def upgrade():
    MobilityEvidence.__table__.create(op.get_bind(),checkfirst=True)


def downgrade():
    MobilityEvidence.__table__.drop(op.get_bind(),checkfirst=True)
