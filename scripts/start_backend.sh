#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -d backend/venv ]; then
  echo "Creating virtualenv..."
  python3 -m venv backend/venv
fi

source backend/venv/bin/activate
pip install -q -r backend/requirements.txt

if [ ! -f backend/.env ] && [ -f backend/.env.example ]; then
  echo "Tip: copy backend/.env.example to backend/.env and add your ANTHROPIC_API_KEY"
fi

echo "Starting backend on http://localhost:8000"
uvicorn backend.main:app --reload --log-level info
