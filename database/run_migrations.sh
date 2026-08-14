#!/usr/bin/env bash
# Runs all .sql files in ./migrations against the local docker-compose postgres,
# in filename order. Requires `psql` on PATH.
set -euo pipefail

HOST="${PGHOST:-localhost}"
PORT="${PGPORT:-5432}"
USER="${PGUSER:-trustlens}"
DB="${PGDATABASE:-trustlens}"
export PGPASSWORD="${PGPASSWORD:-trustlens}"

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/migrations"

for f in "$DIR"/*.sql; do
  echo "Applying $f ..."
  psql -h "$HOST" -p "$PORT" -U "$USER" -d "$DB" -f "$f"
done

echo "Migrations complete."
