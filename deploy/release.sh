#!/bin/sh
# Program: AccessLens | Topic: delivery | Approach: explicit hosted rollout
set -eu
cd "$(dirname "$0")/.."
if [ ! -f .env.hosted ] || grep -Eq 'REPLACE_|example.org' .env.hosted; then
    echo "Configure .env.hosted using docs/DEPLOYMENT.md first." >&2
    exit 1
fi
for name in db_root db_app db_runtime; do
    [ -s ".secrets/$name" ] || { echo "Missing secret. See docs/DEPLOYMENT.md." >&2; exit 1; }
done
hosted_compose() {
    docker compose --env-file .env.hosted -f compose.hosted.yaml "$@"
}
hosted_compose config -q
hosted_compose build --pull web
hosted_compose up -d --wait --wait-timeout 240
hosted_compose ps
