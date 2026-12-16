#!/bin/bash
# Local review: the site in three phases at once, with fictional demo data.
#   vote phase          http://127.0.0.1:8131
#   registration phase  http://127.0.0.1:8132
#   event phase         http://127.0.0.1:8133   (brackets with results)
# Staff login on any of them: /staff/  user "showcase", password in admin-password.txt.
# Needs: the repo's .venv, a local PostgreSQL (DATABASE_URL user/password below), static/dist
# built once (cd frontend && npm ci && npm run build). Stop with scripts/review_demo/stop.sh.
# Each run recreates the three esports_rev_* databases from scratch.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
PY="$REPO/.venv/bin/python"
PG="${REVIEW_PG:-postgres://postgres:postgres@127.0.0.1:5432}"
"$HERE/stop.sh" >/dev/null 2>&1 || true
cd "$REPO"
export DEMO_ADMIN_PASSWORD="${DEMO_ADMIN_PASSWORD:-$("$PY" -c "import secrets; print(secrets.token_urlsafe(12))")}"
export PYTHONPATH="$HERE:$REPO" DJANGO_SETTINGS_MODULE=review_settings
port=8131
for stage in vote registration event; do
  db="esports_rev_$stage"
  "$PY" - "$PG" "$db" <<'PYEOF'
import sys, psycopg
with psycopg.connect(sys.argv[1] + "/postgres", autocommit=True) as c:
    c.execute(f'DROP DATABASE IF EXISTS "{sys.argv[2]}" WITH (FORCE)')
    c.execute(f'CREATE DATABASE "{sys.argv[2]}"')
PYEOF
  export DATABASE_URL="$PG/$db" REVIEW_STAGE="$stage" REVIEW_BASE="http://127.0.0.1:$port"
  "$PY" manage.py migrate -v0
  for step in vote registration event; do
    "$PY" "$HERE/seed.py" "$step"
    [ "$step" = "$stage" ] && break
  done
  nohup "$PY" manage.py runserver --noreload "127.0.0.1:$port" > "$HERE/$stage.log" 2>&1 &
  echo $! > "$HERE/$stage.pid"
  port=$((port + 1))
done
echo "vote http://127.0.0.1:8131  registration http://127.0.0.1:8132  event http://127.0.0.1:8133"
echo "staff user: showcase  password: $(cat "$HERE/admin-password.txt")"
