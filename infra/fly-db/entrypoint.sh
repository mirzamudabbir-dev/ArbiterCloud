#!/bin/bash
set -e
# Remove ext4 lost+found so Postgres can initialise /data directly
rm -rf /data/lost+found 2>/dev/null || true
exec docker-entrypoint.sh "$@"
