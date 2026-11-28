#!/bin/sh
# Apply migrations, then serve. Seeding of the sandbox bank happens on startup
# when NV_SEED_SANDBOX is true and the tables are empty. Hosts such as Render
# choose the port through $PORT.
set -e
case "$NV_DATABASE_URL" in
  postgres*) alembic upgrade head ;;
esac
exec uvicorn "nairavoice.main:create_app" --factory --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers --forwarded-allow-ips "*"
