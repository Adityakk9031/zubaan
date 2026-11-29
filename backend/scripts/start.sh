#!/usr/bin/env bash
# Render start command. Seeds demo data once if SEED_DEMO=true, then serves the API on $PORT.
set -euo pipefail
cd "$(dirname "$0")/.."
# Don't let a bad DATABASE_URL stop the server: it starts anyway and /health/deep explains the problem.
python -c "from zubaan import db; db.init()" || echo "!! database init failed — open /health/deep?token=... for details"
if [ "${SEED_DEMO:-false}" = "true" ]; then python -m zubaan.seed || echo "!! demo seed skipped (database not ready)"; fi
exec uvicorn zubaan.api:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers --forwarded-allow-ips='*'
