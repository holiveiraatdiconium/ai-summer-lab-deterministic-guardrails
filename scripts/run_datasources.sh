#!/usr/bin/env bash
# Launch all three mock data sources in the background on their demo ports.
# Ctrl-C stops them all. Logs go to output/.logs/<source>.log.
set -euo pipefail

cd "$(dirname "$0")/.."

mkdir -p output/.logs

start() {
  local module="$1" port="$2" name="$3"
  echo "[start] $name on :$port"
  uvicorn "$module:app" --port "$port" >"output/.logs/$name.log" 2>&1 &
}

start datasources.telemetryhub.app 8001 telemetryhub
start datasources.fleetstream.app  8002 fleetstream
start datasources.roadsideaux.app  8003 roadsideaux

echo "[start] all sources up. Ctrl-C to stop."
trap 'echo; echo "[stop] shutting down"; kill 0' INT TERM
wait
