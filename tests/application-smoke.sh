#!/usr/bin/env bash
# Run in an installed, disposable official Laravel skeleton.
set -euo pipefail

tests=$(cd "$(dirname "$0")" && pwd)
: "${APP_PORT:?set an unused HTTP port}" "${VITE_PORT:?set an unused Vite port}"
case "$(cat .sail/runtime)" in
    rust)
        ./sail cargo fetch
        ./sail cargo add anyhow
        ./sail cargo update -p anyhow
        ./sail cargo remove anyhow ;;
    go)
        ./sail go mod download
        ./sail go get rsc.io/quote@v1.5.1
        ./sail go get rsc.io/quote@v1.5.2
        ./sail go mod tidy ;;
    *) exit 2 ;;
esac
test -z "$(docker compose ps -aq)"
./sail up -d --wait --wait-timeout 1200
curl -fsS -o /dev/null "http://localhost:$APP_PORT/up"
test "$(cat public/hot)" = "http://localhost:$VITE_PORT"
node "$tests/vite-reload.mjs"
./sail laravel route:list
./sail test

./sail down
scratch=$(mktemp -d)
mv vite.config.ts "$scratch/"
trap 'mv "$scratch/vite.config.ts" vite.config.ts; rmdir "$scratch"' EXIT
./sail up -d --wait --wait-timeout 180
curl -fsS -o /dev/null "http://localhost:$APP_PORT/up"
test ! -f public/hot
if curl -fsS --max-time 2 -o /dev/null "http://localhost:$VITE_PORT/@vite/client"; then
    echo "Vite was unexpectedly reachable in an API-only app" >&2
    exit 1
fi
