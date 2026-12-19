"""Voluntary reports for real community map records; never legal approvals."""
from alembic import op
from app.db import CommunityOutcome
revision='0007'
down_revision='0006'
branch_labels=None
depends_on=None


def upgrade():
    CommunityOutcome.__table__.create(op.get_bind(),checkfirst=True)


def downgrade():
    CommunityOutcome.__table__.drop(op.get_bind(),checkfirst=True)
