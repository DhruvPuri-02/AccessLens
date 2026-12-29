#!/bin/sh
set -eu
APP_PASSWORD="$(cat /run/secrets/db_app)" psql -v ON_ERROR_STOP=1 --username postgres --dbname lens <<'SQL'
\getenv password APP_PASSWORD
CREATE ROLE lens_app LOGIN PASSWORD :'password';
GRANT USAGE, CREATE ON SCHEMA public TO lens_app;
SQL
