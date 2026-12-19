"""Persist raster processing outcomes separately from catalogue metadata."""
from alembic import op
from app.db import ImageryJob
revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade():
    ImageryJob.__table__.create(op.get_bind(), checkfirst=True)


def downgrade():
    ImageryJob.__table__.drop(op.get_bind(), checkfirst=True)
