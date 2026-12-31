#!/usr/bin/env bash
# Prepares Ubuntu 24.04 or a Claude Code cloud session to run the project
# without Docker: PostGIS, GDAL, Redis, Python packages, a local .env and the
# database. For development only. Safe to run again.
set -euo pipefail

cd "$(dirname "$0")/.."

as_root() { if [ "$(id -u)" -eq 0 ]; then "$@"; else sudo "$@"; fi; }
as_postgres() { as_root su postgres -s /bin/sh -c "$1"; }

echo "== System packages =="
as_root apt-get update -q
postgis=$(apt-cache pkgnames postgresql- | grep -E '^postgresql-[0-9]+-postgis-3$' | sort -V | tail -1)
as_root env DEBIAN_FRONTEND=noninteractive apt-get install -y -q \
  "$postgis" gdal-bin libgdal-dev redis-server python3-venv

echo "== Database and Redis =="
as_root service postgresql start || true
for _ in $(seq 1 30); do pg_isready -q -h localhost && break; sleep 1; done
pg_isready -h localhost
redis-cli ping >/dev/null 2>&1 || redis-server --daemonize yes >/dev/null

# A local-only account. It is a superuser because the tests create their own
# database and switch on PostGIS in it.
as_postgres "psql -tAc \"SELECT 1 FROM pg_roles WHERE rolname='agromet'\"" | grep -q 1 ||
  as_postgres "psql -qc \"CREATE ROLE agromet LOGIN SUPERUSER PASSWORD 'agromet'\""
as_postgres "psql -tAc \"SELECT 1 FROM pg_database WHERE datname='agromet'\"" | grep -q 1 ||
  as_postgres "createdb -O agromet agromet"

echo "== Python packages =="
[ -x backend/.venv/bin/python ] || python3 -m venv backend/.venv
backend/.venv/bin/pip install -q -r backend/requirements-dev.txt

if [ ! -f .env ]; then
  echo "== Local .env =="
  secret=$(python3 -c "import secrets; print(secrets.token_urlsafe(50))")
  sed -e "s|^DJANGO_SECRET_KEY=.*|DJANGO_SECRET_KEY=$secret|" \
      -e "s|@db:5432|@localhost:5432|" \
      -e "s|//redis:6379|//localhost:6379|" .env.example > .env
fi

echo "== Migrations =="
(cd backend && .venv/bin/python manage.py migrate -v0)

echo
echo "Ready. Set up the demo with: cd backend && .venv/bin/python manage.py setup_demo"
echo "Run the checks with:         cd backend && .venv/bin/python check.py"
