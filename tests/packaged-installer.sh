#!/usr/bin/env bash
# Install into a clean app with only the packaged binary, not a Sail checkout.
set -euo pipefail

runtime=${1:?expected rust or go}
installer=${2:?expected the installed binary}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir "$work/bin" "$work/app" "$work/unrelated"
for command in python python3 php composer cargo rustc go; do
    # shellcheck disable=SC2016 # Expanded when the test executable runs.
    printf '#!/bin/sh\ntouch "$forbidden"\nexit 91\n' > "$work/bin/$command"
    chmod +x "$work/bin/$command"
done
export PATH="$work/bin:$PATH" forbidden="$work/unexpected-command"

case "$runtime" in
    rust) cp Cargo.toml "$work/app/"; printf '[package]\nname = "unrelated"\n' > "$work/unrelated/Cargo.toml" ;;
    go) cp go.mod "$work/app/"; printf 'module example.org/unrelated\n' > "$work/unrelated/go.mod" ;;
    *) exit 2 ;;
esac
cd "$work/unrelated"
if "$installer" install --with=none || [[ -e compose.yaml ]]; then
    echo "Expected the installer to leave a non-Laravel project alone." >&2
    exit 1
fi
cd "$work/app"
"$installer" install --with=none --no-interaction
test "$(cat .sail/runtime)" = "$runtime"
test -x sail
test "$(docker compose config --services)" = laravel.test
docker compose config --format json | jq -e '[.services["laravel.test"].ports[].target] == [8000]' >/dev/null
"$installer" add redis --no-interaction
docker compose config --services | grep -Fx redis
"$installer" publish --no-interaction
test ! -e "$forbidden"
