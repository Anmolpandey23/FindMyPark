"""Reviewed operator sites and reservation check-ins."""
from alembic import op
from app.operators import Site, ArrivalReceipt

revision = '0010'
down_revision = '0009'


def upgrade():
    for model in (Site, ArrivalReceipt):
        model.__table__.create(op.get_bind(), checkfirst=True)


def downgrade():
    for model in (ArrivalReceipt, Site):
        model.__table__.drop(op.get_bind(), checkfirst=True)
