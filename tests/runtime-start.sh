#!/usr/bin/env bash
# API-only startup must not need a JS runtime, lockfile, hot file or Vite server.
set -euo pipefail
start=$(cd "$(dirname "$0")/../runtimes/standalone" && pwd)/start
project=$(mktemp -d)
trap 'rm -rf "$project"' EXIT
cd "$project"
mkdir tools public
for tool in node npm; do
    # shellcheck disable=SC2016 # Expanded when the test executable runs.
    printf '#!/bin/sh\necho "Unexpected frontend tool: $0" >&2\nexit 1\n' > "tools/$tool"
done
for tool in go cargo curl; do
    # shellcheck disable=SC2016
    printf '#!/bin/sh\nprintf "%%s %%s\\n" "${0##*/}" "$*" >> calls\n' > "tools/$tool"
done
chmod +x tools/*
export PATH="$PWD/tools:$PATH"
touch Cargo.lock
printf 'APP_KEY="keep this key"\n' > .env
for SAIL_RUNTIME in rust go; do
    export SAIL_RUNTIME
    : > calls
    touch public/hot
    env -u DATABASE_URL bash "$start"
    test ! -f public/hot
    [[ $(wc -l < calls) -eq 1 ]]
    grep -Eq '^(go run \.|cargo run --locked --)$' calls
    : > calls
    DATABASE_URL=postgres://sail@pgsql/laravel bash "$start"
    grep -q ' migrate$' calls
    : > calls
    bash "$start" healthcheck
    grep -q '/up$' calls
    [[ $(wc -l < calls) -eq 1 ]]
done
printf '{}\n' > package.json
for SAIL_RUNTIME in rust go; do
    : > calls
    env -u DATABASE_URL bash "$start"
    bash "$start" healthcheck
    [[ $(wc -l < calls) -eq 2 ]]
    grep -q '/up$' calls
done
for config in vite.config.{ts,mts,cts,js,mjs,cjs}; do
    touch "$config"
    : > calls
    bash "$start" healthcheck
    grep -q '/@vite/client$' calls
    rm "$config"
done
echo 'API and frontend readiness checks passed.'
