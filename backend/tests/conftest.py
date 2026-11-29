import os
import tempfile

# Must run before any zubaan import: settings are read once.
# DB tests need a Postgres you can throw away: set TEST_DATABASE_URL (NEVER the production Supabase URL —
# the tests drop and recreate every table). Without it, only the engine tests run.
os.environ["MOCK"] = "true"
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="zubaan-test-data-")
os.environ["CACHE_DIR"] = tempfile.mkdtemp(prefix="zubaan-test-cache-")
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", "")
os.environ["KEEPALIVE_ENABLED"] = "false"
