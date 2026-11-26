#!/bin/sh
set -eu

secret_file="${REDIS_PASSWORD_FILE:-/run/secrets/redis_password}"
if [ ! -r "$secret_file" ]; then
  echo "Redis password secret file is unavailable" >&2
  exit 1
fi

password="$(cat "$secret_file")"
if [ -z "$password" ]; then
  echo "Redis password secret file is empty" >&2
  exit 1
fi

umask 077
acl_file="/tmp/expensepilot-redis-users.acl"
# Celery uses Redis Pub/Sub for worker control/events in addition to queues.
# Redis ACL channels are separate from key patterns, so explicitly authorize
# channel access while retaining password authentication for the default user.
printf 'user default on >%s ~* &* +@all\n' "$password" > "$acl_file"
unset password
exec redis-server \
  --aclfile "$acl_file" \
  --appendonly yes \
  --appendfsync everysec \
  --save 900 1 \
  --save 300 10 \
  --save 60 10000 \
  --maxmemory 384mb \
  --maxmemory-policy noeviction
