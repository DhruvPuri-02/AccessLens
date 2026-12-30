#!/usr/bin/env bash
# Program: AccessLens | Topic: recovery | Approach: encrypted streams and a private test cluster
set -euo pipefail
umask 077
case ${1:-} in
    backup)
        recipient=${LENS_BACKUP_RECIPIENT:?Set the public age recipient}
        [[ "$recipient" == age1* ]] || exit 1
        dest=$(realpath -e "${2:?Supply an existing private backup directory}")
        repo=$(cd "$(dirname "$0")/.." && pwd -P)
        [[ "$dest/" != "$repo/"* && -O "$dest" && $(stat -c %a "$dest") == 700 ]] || {
            echo "Choose an owner-only directory outside the repository" >&2
            exit 1
        }
        part=$(mktemp "$dest/.lens.XXXXXXXX")
        trap 'rm -f -- "$part"' EXIT
        out="$dest/lens-$(date -u +%Y%m%dT%H%M%SZ)-${part##*.}.dump.age"
        docker compose --env-file .env.hosted -f compose.hosted.yaml exec -T db pg_dump -U postgres -Fc lens |
            age -r "$recipient" >"$part"
        ln "$part" "$out"
        printf '%s\n' "$out"
        ;;
    verify)
        # Trusted backups only. Restore on a separate, disposable Linux test host.
        key=${LENS_BACKUP_KEY:?Set path to the private age identity file}
        [[ -f "$key" && -O "$key" && ! -L "$key" && $(stat -c %a "$key") =~ ^(400|600)$ ]] || {
            echo "Use a private, owner-only key file" >&2
            exit 1
        }
        archive=${2:?Supply an encrypted archive}
        work=$(mktemp -d /tmp/lens-restore.XXXXXXXX)
        cleanup() {
            if [[ -f "$work/db/postmaster.pid" ]]; then
                pg_ctl -D "$work/db" -m fast -w stop >/dev/null || return 1
            fi
            rm -rf -- "$work"
        }
        trap cleanup EXIT
        unset PGOPTIONS PGSERVICE PGSERVICEFILE PGHOSTADDR
        export PGHOST=127.0.0.1 PGPORT=55479 PGUSER=restore_test PGDATABASE=postgres
        openssl rand -hex 32 >"$work/password"
        PGPASSWORD=$(cat "$work/password")
        export PGPASSWORD
        initdb -D "$work/db" -U "$PGUSER" --auth-local=reject --auth-host=scram-sha-256 --pwfile="$work/password" >/dev/null
        pg_ctl -D "$work/db" -l "$work/log" -o "-h 127.0.0.1 -p $PGPORT -k ''" -w start >/dev/null
        age -d -i "$key" "$archive" |
            pg_restore --single-transaction --exit-on-error --no-owner --no-privileges -d postgres
        psql -X -v ON_ERROR_STOP=1 -c 'SELECT count(*) AS employees FROM employees' \
            -c 'SELECT count(*) AS controls FROM compliance' -c 'SELECT count(*) AS history FROM events'
        ;;
    *) echo "Use backup DIRECTORY or verify ARCHIVE" >&2; exit 2 ;;
esac
