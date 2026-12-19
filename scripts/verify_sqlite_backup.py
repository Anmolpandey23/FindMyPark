"""Verify a temporary backup/restore of the local SQLite database, without exporting it.

Usage: python3 scripts/verify_sqlite_backup.py backend/findmypark.db
This does not validate PostgreSQL/PostGIS backups or production recovery objectives.
"""
import json
import sqlite3
import sys
import tempfile
from pathlib import Path

source=Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory(prefix='findmypark-backup-check-') as folder:
    backup=Path(folder)/'backup.sqlite'
    restored=Path(folder)/'restored.sqlite'
    with sqlite3.connect(source.as_uri()+'?mode=ro',uri=True) as original, sqlite3.connect(backup) as target:
        original.backup(target)
    with sqlite3.connect(backup) as saved, sqlite3.connect(restored) as target:
        saved.backup(target)
    with sqlite3.connect(restored) as db:
        integrity=db.execute('PRAGMA integrity_check').fetchall()
        foreign_keys=db.execute('PRAGMA foreign_key_check').fetchall()
        tables=db.execute("SELECT count(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
        assert integrity==[('ok',)] and not foreign_keys
    print(json.dumps({'scope':'local SQLite only','backup_restore_integrity':'ok','foreign_key_violations':0,'restored_tables':tables,'temporary_copies_removed':True},indent=2))
