#!/usr/bin/env bash
set -euo pipefail

: "${POSTGRES_USER:?POSTGRES_USER must be set}"
: "${POSTGRES_DB:?POSTGRES_DB must be set}"
: "${APP_DB_PASSWORD:?APP_DB_PASSWORD must be set}"

psql \
  --username="$POSTGRES_USER" \
  --dbname="$POSTGRES_DB" \
  --set=ON_ERROR_STOP=1 \
  --set=db_name="$POSTGRES_DB" \
  --single-transaction \
  --file=- <<'SQL'
\getenv app_password APP_DB_PASSWORD

CREATE ROLE task_tracker_runtime
    LOGIN
    NOSUPERUSER
    NOCREATEDB
    NOCREATEROLE
    NOREPLICATION
    NOBYPASSRLS;

ALTER ROLE task_tracker_runtime PASSWORD :'app_password';

GRANT CONNECT ON DATABASE :"db_name" TO task_tracker_runtime;
GRANT USAGE ON SCHEMA public TO task_tracker_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE
    ON TABLE public.tasks TO task_tracker_runtime;
GRANT USAGE ON SEQUENCE public.tasks_id_seq TO task_tracker_runtime;
SQL
