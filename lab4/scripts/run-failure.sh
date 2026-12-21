#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
tmp=$(mktemp -d)
mkdir -p "$tmp/lab3"
tar --exclude=.runtime --exclude=__pycache__ -C lab3 -cf - . | tar -C "$tmp/lab3" -xf -
ln -s "$(realpath lab2)" "$tmp/lab2"
ln -s "$(realpath lab1)" "$tmp/lab1"
PYTHON="${PYTHON:-python}" node "$tmp/lab3/start.cjs" > "$tmp/server.log" 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true; rm -rf "$tmp"' EXIT
for i in $(seq 1 80); do
 if curl -fs http://127.0.0.1:8000/api/config >/dev/null; then break; fi
 if ! kill -0 "$pid" 2>/dev/null; then cat "$tmp/server.log"; exit 1; fi
 sleep 0.5
done
# Ensure requests are directed to the new isolated deployment.
test "$(node -p "require('$tmp/lab3/.runtime/deployment.json').runId")" = "$(curl -fs http://127.0.0.1:8000/api/config | node -p 'JSON.parse(require("fs").readFileSync(0,"utf8")).dep.runId')"
LAB3_COPY="$tmp/lab3" node lab4/scripts/failure.cjs
