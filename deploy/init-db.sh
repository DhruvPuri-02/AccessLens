#!/bin/sh
set -eu
psql -v ON_ERROR_STOP=1 --username postgres --dbname lens -v password="$APP_PASSWORD" <<'SQL'
CREATE ROLE lens_app LOGIN PASSWORD :'password';
GRANT USAGE, CREATE ON SCHEMA public TO lens_app;
SQL
