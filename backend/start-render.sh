#!/bin/sh
set -eu
cd /app
: "${DATABASE_URL:?Render Postgres is required}"
python -m alembic upgrade head
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-10000}"
