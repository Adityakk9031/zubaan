#!/usr/bin/env bash
# One-time setup against your Supabase project, using backend/.env:
#   1. installs the Python packages (into backend/.venv)
#   2. creates the tables in Supabase
#   3. adds the demo data (Ramesh, Sharma ji, Sunita, Mrs. Gupta) if the DB is empty
#   4. runs the System check: Supabase + Sarvam TTS / STT / LLM, with real calls
# Usage:  cd backend && ./scripts/setup_supabase.sh          (add --reset to wipe and re-seed)
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] || { echo "backend/.env is missing — copy .env.example to .env and fill it in"; exit 1; }
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt
echo "→ creating tables + seeding demo data"
.venv/bin/python -m zubaan.seed ${1:-}
echo "→ checking every connection"
.venv/bin/python -m zubaan.check
