"""Independent authoritative pricing and access provenance."""
from alembic import op
from app.db import ParkingTerms
revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade():
    ParkingTerms.__table__.create(op.get_bind(), checkfirst=True)


def downgrade():
    ParkingTerms.__table__.drop(op.get_bind(), checkfirst=True)
