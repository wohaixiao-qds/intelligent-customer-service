#!/bin/sh
set -eu

python -m alembic upgrade head
python scripts/bootstrap_enterprise_demo.py
python scripts/seed_demo_knowledge.py

exec python -m uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
