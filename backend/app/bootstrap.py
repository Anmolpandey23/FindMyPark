"""Local administrative role assignment; no default passwords or web promotion."""
import argparse
from sqlalchemy import select
from .db import SessionLocal, User

parser = argparse.ArgumentParser()
parser.add_argument('email')
args = parser.parse_args()
with SessionLocal() as db:
    user = db.scalar(select(User).where(User.email == args.email.lower()))
    if not user:
        raise SystemExit('Register an account first')
    user.admin = True
    db.commit()
    print('Administrator role assigned')
