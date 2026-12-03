#!/usr/bin/env bash
# Wire Sail into a disposable Laravel Rust skeleton, leaving it ready for the Docker tests.
set -euo pipefail

app=$(cd "${1:?expected an application checkout}" && pwd -P)
sail=$(cd "${2:?expected a Sail checkout}" && pwd -P)
cd "$app"

cargo add --path "$sail" --features framework
if ! grep -Fq 'providers.add(laravel_sail::SailServiceProvider);' src/app.rs; then
    awk '
        { print }
        /^    Application::configure\(\)$/ {
            print "        .with_providers(|providers| {"
            print "            providers.add(laravel_sail::SailServiceProvider);"
            print "        })"
            inserted++
        }
        END { if (inserted != 1) exit 1 }
    ' src/app.rs > src/app.rs.sail-test
    mv src/app.rs.sail-test src/app.rs
fi

laravel() { cargo run --locked --quiet -- "$@"; }
commands=$(laravel list)
for action in install add publish; do
    grep -Fq "sail:$action" <<< "$commands"
    laravel help "sail:$action"
done

laravel sail:install --runtime rust --with=pgsql --rust 1.99 --devcontainer --no-interaction
test "$(cat .sail/runtime)" = rust
test -x sail
test -s .devcontainer/devcontainer.json
grep -Fq 'RUST_VERSION: "1.99"' .sail/app.yaml
laravel sail:add redis --no-interaction
grep -Eq '^[[:space:]]+redis:[[:space:]]*$' .sail/services.yaml
laravel sail:publish --no-interaction
cmp .sail/Dockerfile docker/rust/Dockerfile
test -s docker/rust/database/pgsql/create-testing-database.sql

if laravel sail:add nonexistent-service --no-interaction; then
    echo "Expected an invalid service to fail" >&2
    exit 1
fi
if laravel sail:install --runtime go; then
    echo "Expected the Rust command to reject --runtime go" >&2
    exit 1
fi
