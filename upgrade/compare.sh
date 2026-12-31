#!/bin/bash
# Use the old and the new version the same way and compare what they did.
#
#   OLD=~/colossus-2.1 OLD_PYTHON=~/venv36/bin/python \
#   NEW=~/colossus-5.2 NEW_PYTHON=~/venv312/bin/python \
#   PG=postgres://me@127.0.0.1:5432 upgrade/compare.sh /tmp/scratch
#
# Both Pythons need freezegun on top of the app's requirements, and PG needs a
# user who may create databases. It replaces the databases colossus_seed,
# colossus_old and colossus_new.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
work=$1
mkdir -p "$work"
for name in seed old new; do
    if [ -e "$work/$name" ]; then echo "$work/$name exists already" >&2; exit 1; fi
done
export PYTHONPATH="$here${PYTHONPATH:+:$PYTHONPATH}" PYTHONDONTWRITEBYTECODE=1

database() {
    psql "$PG/postgres" -qc "drop database if exists $1" -c "create database $1" 2> /dev/null
}

use() {  # use <name> <app> <python> <script> [argument]
    export APP_DIR=$2 HARNESS_MEDIA="$work/$1" DATABASE_URL="$PG/colossus_$1"
    (cd "$2" && "$3" manage.py migrate --settings=harness_settings -v 0)
    "$3" -W ignore "$here/$4" "${@:5}" 2> "$work/$1.log" || { tail -20 "$work/$1.log" >&2; exit 1; }
}

echo "Filling a database with the old version"
database colossus_seed
mkdir "$work/seed"
(use seed "$OLD" "$OLD_PYTHON" seed.py)
pg_dump -Fc "$PG/colossus_seed" > "$work/seed.dump"

for name in old new; do
    database "colossus_$name"
    pg_restore -d "$PG/colossus_$name" --no-owner "$work/seed.dump"
    cp -r "$work/seed" "$work/$name"
done
echo "Using both"
(use old "$OLD" "$OLD_PYTHON" replay.py "$work/old.json") &
old=$!
(use new "$NEW" "$NEW_PYTHON" replay.py "$work/new.json") &
new=$!
wait $old
wait $new
"$NEW_PYTHON" "$here/compare.py" "$work/old.json" "$work/new.json" | tee "$work/differences.txt"
