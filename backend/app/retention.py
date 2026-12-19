"""Run hourly using the deployment scheduler, even without API activity."""
from .db import SessionLocal
from .main import prune

if __name__ == '__main__':
    with SessionLocal() as db:
        prune(db)
        db.commit()
