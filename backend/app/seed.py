"""Explicit, idempotent fictional demonstration seed; never writes live records."""
from datetime import timedelta
from sqlalchemy import select
from .db import Authorization, Base, Capacity, Observation, SessionLocal, Zone, engine, now


def seed():
    if engine.dialect.name == 'sqlite':
        Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if db.scalar(select(Zone).where(Zone.mode == 'demo')):
            return
        for i, (name, lat, lon, status, capacity, occupied) in enumerate([
            ('DEMO · Orchard Court', 0.006, 0.004, 'approved', 40, 15),
            ('DEMO · Riverside Deck', -.004, .008, 'approved', 24, 22),
            ('DEMO · Unverified Clearing', .002, -.005, 'unverified', 20, 2),
            ('DEMO · Cycle Pavilion', -.006, -.004, 'approved', 30, None),
        ]):
            zone = Zone(id=f'00000000-0000-4000-8000-{i+1:012d}', name=name, lat=lat, lon=lon, mode='demo', vehicles=['two_wheeler'] if i == 3 else ['car', 'two_wheeler'])
            db.add(zone)
            db.flush()
            db.add(Authorization(zone_id=zone.id, status=status, source='SIMULATED fictional authorization', verified_at=now().isoformat(), valid_until=(now()+timedelta(days=365)).isoformat()))
            db.add(Capacity(zone_id=zone.id, spaces=capacity, source='SIMULATED capacity', verified_at=now().isoformat()))
            if occupied is not None:
                for step in range(20):
                    acquired = now()-timedelta(minutes=(19-step)*15)
                    count = occupied if step == 19 else max(0, min(capacity, occupied + (step % 7)-3))
                    db.add(Observation(zone_id=zone.id, occupied=count, acquired_at=acquired.isoformat(), ingested_at=now().isoformat(), source='SIMULATED count', license='Synthetic software demonstration', reliability=.8))
        db.commit()


if __name__ == '__main__':
    seed()
