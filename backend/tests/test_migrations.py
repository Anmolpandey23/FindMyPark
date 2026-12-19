import os
import subprocess
import sys
from sqlalchemy import create_engine, inspect


def test_sqlite_migration_roundtrip(tmp_path):
    database=tmp_path/'migration.db'
    env={**os.environ,'DATABASE_URL':f'sqlite:///{database}'}
    for command in [('upgrade','head'),('downgrade','base'),('upgrade','head')]:
        subprocess.run([sys.executable,'-m','alembic',*command],env=env,check=True,capture_output=True)
    tables=inspect(create_engine(env['DATABASE_URL'])).get_table_names()
    assert 'parking_zones' in tables and 'consent_records' in tables

    assert 'imagery_processing_jobs' in tables and 'parking_pricing' in tables

    assert 'parking_count_evidence' in tables
