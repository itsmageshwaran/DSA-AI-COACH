#!/bin/bash
set -e

echo "Checking database schema..."
poetry run python -m scripts.bootstrap_empty_database

if [ "${DSA_SEED_CURRICULUM:-0}" = "1" ]; then
    echo "Seeding curriculum data..."
    poetry run python scripts/seed_dsa_data.py
fi

if [ "${DSA_SEED_DEMO_USER:-0}" = "1" ]; then
    poetry run python scripts/create_demo_user.py
fi

PORT_NUM="${PORT:-7860}"
echo "Starting FastAPI server on port $PORT_NUM..."
exec poetry run uvicorn src.main:app --host 0.0.0.0 --port "$PORT_NUM"
