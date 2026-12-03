#!/usr/bin/env bash
# Only docker compose config (no daemon or builds) and jq are used by the tests.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd -P)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export COMPOSE_PROJECT_NAME=catalogtest
# Mimic a native package extracted into a disposable directory with spaces.
bundle="$work/asset bundle"
mkdir -p "$bundle/bin" "$bundle/runtimes"
cp "$root/bin/sail" "$root/bin/sail-runtime" "$bundle/bin/"
cp -R "$root/runtimes/standalone" "$bundle/runtimes/"
cp -R "$root/stubs" "$root/database" "$bundle/"
run() { bash "$bundle/bin/sail-runtime" "$runtime" "$@"; }
reject() { if "$@"; then printf 'Expected failure: %s\n' "$*" >&2; exit 1; fi; }
config() { docker compose config --format json > "$work/model"; }
expect() { jq -e "$1" "$work/model" >/dev/null || { printf 'Failed assertion: %s\n' "$1" >&2; jq . "$work/model" >&2; exit 1; }; }
project() {
    runtime=$1
    mkdir "$work/$2"; cd -P "$work/$2"
    if [[ $runtime == go ]]; then printf 'module example.com/app\n\ngo 1.26\n\ntoolchain go1.27.1\n' > go.mod
    else printf '[package]\nname = "app"\nrust-version = "1.99.2"\n' > Cargo.toml; fi
}

for runtime in rust go; do
    project "$runtime" "new $runtime"
    printf '{}\n' > package.json
    touch vite.config.mts
    printf 'DB_USERNAME=foreign\nDB_PASSWORD=foreign\nDB_DATABASE=foreign\n' > .env
    cp .env "$work/original.env"
    run install --with none --runtime "$runtime" --devcontainer -n
    config
    expect '(.services|keys) == ["laravel.test"] and (.services["laravel.test"].environment|has("DATABASE_URL")|not)'
    expect '.services["laravel.test"].healthcheck.test == ["CMD","bash",".sail/start","healthcheck"]'
    expect '.services["laravel.test"].command == ["bash",".sail/start"]'
    expect '(.services["laravel.test"].ports | map(.target) | sort) == [5173,8000]'
    expect ".services[\"laravel.test\"].build.context == \"$(pwd -P)/.sail\""
    if [[ $runtime == go ]]; then expect '.services["laravel.test"].build.args.GO_VERSION == "1.27.1"'
    else expect '.services["laravel.test"].build.args.RUST_VERSION == "1.99.2"'; fi
    jq -e '.workspaceFolder == "/app" and .remoteUser == "sail"' .devcontainer/devcontainer.json >/dev/null
    cmp .env "$work/original.env"; cmp sail "$bundle/bin/sail"
    printf '\nx-annotated: &annotation {"a:b": ["nested", "with spaces"]}\nx-user: *annotation\n' >> compose.yaml
    cp compose.yaml "$work/custom-compose"
    # This file is a user override, not a generator write target.
    printf 'services:\n  laravel.test:\n    labels: { owned-by: user }\n' > compose.override.yaml
    run add mysql,pgsql,mariadb,mongodb,redis,valkey,memcached,meilisearch,typesense,rustfs,mailpit,mailtrap-local,rabbitmq,selenium,soketi
    config
    expect '(.services|length)==16 and (.services["laravel.test"].depends_on|length)==15'
    expect '.services["laravel.test"].environment.DATABASE_URL == "mysql://sail:password@mysql:3306/laravel"'
    expect '.services.pgsql.environment.POSTGRES_USER == "postgres" and .services.pgsql.environment.POSTGRES_DB == "laravel"'
    expect '.services.mysql.environment.MYSQL_USER == "sail" and .services.mysql.environment.MYSQL_PASSWORD == "password"'
    expect '(.services.mongodb.volumes|map(.source)|sort) == ["sail-mongodb","sail-mongodb-config"]'
    expect '.services["laravel.test"].labels["owned-by"] == "user"'
    expect '(.services|[.[]|(.ports // [])[]|.published]|length) == (.services|[.[]|(.ports // [])[]|.published]|unique|length)'
    expect '(.services|[.[]|(.ports // [])[]|.host_ip]|unique) == ["127.0.0.1"]'
    for sql in mysql mariadb pgsql; do
        path=$(jq -r ".services.$sql.volumes[]|select(.type==\"bind\")|.source" "$work/model")
        [[ -f $path ]] && [[ $path == "$(pwd -P)/.sail/database/"* ]]
        if [[ $sql == pgsql ]]; then grep -Fq 'CREATE DATABASE laravel_test' "$path"
        elif [[ $runtime == go ]]; then grep -Fq 'laravel\_test\_%' "$path"
        else grep -Fq 'laravel\_%' "$path"; fi
    done
    printf 'services:\n  redis:\n    labels: { owned-by: user }\n' > .sail/services.local.yaml
    run add --with=redis,mongodb
    printf '\n# custom asset\n' >> .sail/start
    run publish
    config
    expect ".services[\"laravel.test\"].build.context == \"$(pwd -P)/docker/$runtime\""
    expect ".services[\"laravel.test\"].healthcheck.test[2] == \"docker/$runtime/start\""
    expect '.services.redis.labels["owned-by"] == "user"'
    cmp ".sail/start" "docker/$runtime/start"
    expect ".services.mysql.volumes|any(.source == \"$(pwd -P)/docker/$runtime/database/mysql/create-testing-database.sh\")"
    printf '\n# another customization\n' >> "docker/$runtime/Dockerfile"
    run publish; run install; run add mysql
    grep -q 'another customization' "docker/$runtime/Dockerfile"
    cmp compose.yaml "$work/custom-compose"; cmp .env "$work/original.env"
    if grep -F -r "$bundle" compose.yaml .sail docker; then exit 1; fi
done

project go defaults
printf '{}\n' > package.json # No Vite config: an API app can still use Node tooling.
run install --go=1.27 --no-interaction
config
expect '(.services|keys) == ["laravel.test","pgsql"] and .services["laravel.test"].environment.DATABASE_URL == "postgres://postgres:local@pgsql:5432/laravel"'
expect '.services["laravel.test"].build.args.GO_VERSION == "1.27"'
expect '(.services["laravel.test"].ports | map(.target)) == [8000]'
mkdir -p docker/go
printf 'my file\n' > docker/go/start
reject run publish
[[ ! -e docker/go/Dockerfile && $(<docker/go/start) == "my file" ]]
rm docker/go/start
run publish; run add mailpit,mariadb; config
expect '.services["laravel.test"].command == ["bash","docker/go/start"] and .services.mailpit.image != null'
test -x docker/go/database/mariadb/create-testing-database.sh
printf '\n# owned by user now\n' >> .sail/services.yaml
reject run add redis
! grep -q 'redis:' .sail/services.yaml
grep -q 'owned by user now' .sail/services.yaml

project rust conflicts
printf '# foreign\n' > docker-compose.yml
reject run install; test ! -e .sail; rm docker-compose.yml
ln -s missing-file sail; reject run install; [[ -L sail ]]; rm sail
mkdir -p .devcontainer; printf 'my file\n' > .devcontainer/devcontainer.json
reject run install --devcontainer; test ! -e .sail; test ! -e compose.yaml
reject run install --with='redis,../../tmp'; reject run install --with=none,pgsql
reject run install '--rust=1.99:bad'; reject run install --runtime go
run install --with=none; ln -s "$work" docker; reject run publish
test ! -e "$work/rust/Dockerfile"

project go edited
run install --with=none
printf 'services:\n  redis: {image: "redis:7", command: ["redis-server", "--port", "16379"]}\n' > compose.override.yaml
run add redis,mailpit
config
expect '.services.redis.image == "redis:7" and .services.redis.command[-1] == "16379" and .services.mailpit.image != null'
# If even the links to the generated files were removed, the generator must
# report the problem and leave no partial files after Compose checks fail.
printf 'services: {laravel.test: {image: busybox}}\n' > compose.yaml
cp .sail/catalog "$work/previous"
reject run add pgsql
cmp .sail/catalog "$work/previous"
test ! -e .sail/database

project go legacy
mkdir .sail
printf 'go\n' > .sail/runtime
cp "$bundle/bin/sail" sail; chmod +x sail
cp "$bundle"/runtimes/standalone/{start,Dockerfile,vite.mjs} .sail/
cat > compose.yml <<'YAML'
x-settings: &settings { image: busybox, labels: { user: retained } }
services:
    laravel.test:
        <<: *settings
        build: .sail
        environment: { DATABASE_URL: "postgres://legacy@pgsql/keep" }
    pgsql: { image: postgres, volumes: ["old:/var/lib/postgresql"] }
volumes: { old: {} }
YAML
cp compose.yml "$work/legacy-original"
run install; run add redis,pgsql; run add redis
config
expect '.services.pgsql.volumes[0].source == "old" and .services["laravel.test"].environment.DATABASE_URL == "postgres://legacy@pgsql/keep"'
expect '.services["laravel.test"].labels.user == "retained" and .services.redis.image == "redis:alpine"'
run publish; run publish; config
expect ".services[\"laravel.test\"].build.context == \"$(pwd -P)/docker/go\""
cmp compose.yml "$work/legacy-original"
printf 'Service catalog tests passed.\n'
