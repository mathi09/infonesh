#!/bin/sh
# Back up the database, the manuscript storage and the edited configuration of the Compose stack.
#
#   docker/backup.sh /var/backups/manuscript-readiness
#
# KEEP_DAYS (default 7) removes older backups. Keep it shorter than RETENTION_DAYS in backend/.env:
# backups hold encrypted copies of manuscripts, so a manuscript deleted in the system stays in the
# backups until they are removed. The encryption key is NOT in these files: keep it somewhere else.
set -eu
DEST=${1:?Usage: backup.sh /path/to/backup-folder}
KEEP_DAYS=${KEEP_DAYS:-7}
PROJECT=manuscript-readiness
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
cd "$(dirname "$0")"
umask 077
mkdir -p "$DEST"
DEST=$(cd "$DEST" && pwd)

docker compose exec -T db pg_dump -U readiness -Fc readiness > "$DEST/db-$STAMP.dump"
for vol in storage config; do
  docker run --rm -v "${PROJECT}_${vol}:/data:ro" -v "$DEST:/backup" alpine:3 \
    tar czf "/backup/${vol}-$STAMP.tgz" -C /data .
done

find "$DEST" -maxdepth 1 -type f \( -name 'db-*.dump' -o -name 'storage-*.tgz' -o -name 'config-*.tgz' \) \
  -mtime +"$KEEP_DAYS" -delete
echo "Backup written to $DEST (db, storage and config, $STAMP)."
