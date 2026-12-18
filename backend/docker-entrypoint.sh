#!/bin/sh
set -eu

mkdir -p /data/lms_storage

if [ ! -f /data/ews.db ]; then
  # The current migration chain has a baseline LMS migration with no DDL.
  # Build the baseline, let SQLAlchemy create the LMS tables, then adopt head.
  alembic upgrade 20261204_0004
  python -c 'from app.database import init_db; init_db()'
  alembic stamp head
else
  alembic upgrade head
fi

exec uvicorn app.main:app --host 0.0.0.0 --port 8000
