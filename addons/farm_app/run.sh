#!/bin/sh
set -e

mkdir -p /data
export FARM_DATA_DIR="/data"

# Inside a Home Assistant OS Add-on, read /data/options.json and use Supervisor API automatically.
if [ -f /data/options.json ]; then
  if [ -z "${ADMIN_USER}" ]; then
    ADMIN_USER="$(jq -r '.admin_user // "admin"' /data/options.json)"
    export ADMIN_USER
  fi
  if [ -z "${ADMIN_PASSWORD}" ]; then
    ADMIN_PASSWORD="$(jq -r '.admin_password // "changeme123"' /data/options.json)"
    export ADMIN_PASSWORD
  fi
  if [ -z "${POLL_INTERVAL_S}" ]; then
    POLL_INTERVAL_S="$(jq -r '.poll_interval_s // 5' /data/options.json)"
    export POLL_INTERVAL_S
  fi
fi

exec uvicorn app.main:app --host 0.0.0.0 --port 8099
