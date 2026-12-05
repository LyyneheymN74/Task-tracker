#!/usr/bin/env bash
set -euo pipefail

: "${POSTGRES_USER:?POSTGRES_USER must be set}"
: "${POSTGRES_DB:?POSTGRES_DB must be set}"

migration_args=()

for migration in /migrations/*.sql; do
    if [[ ! -f "$migration" ]]; then
        echo "No SQL migrations found in /migrations" >&2
        exit 1
    fi
    migration_args+=("--file=$migration")
done

psql \
  --username="$POSTGRES_USER" \
  --dbname="$POSTGRES_DB" \
  --set=ON_ERROR_STOP=1 \
  --single-transaction \
  "${migration_args[@]}"
