"""Operator-allotted booking windows and requests."""
from alembic import op
from app.bookings import Window,Reservation,Interest
revision='0009'
down_revision='0008'
branch_labels=None
depends_on=None


def upgrade():
    for table in (Window,Reservation,Interest):
        table.__table__.create(op.get_bind(),checkfirst=True)


def downgrade():
    for table in (Interest,Reservation,Window):
        table.__table__.drop(op.get_bind(),checkfirst=True)
