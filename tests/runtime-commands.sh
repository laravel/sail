#!/usr/bin/env bash
set -eu

sail="$(cd "$(dirname "$0")/.." && pwd)/bin/sail"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"
mkdir .sail

# Expose argument boundaries (including spaces) without needing a Docker daemon.
cat > docker <<'MOCK'
#!/usr/bin/env bash
if [[ "$1:$2" = compose:ps ]]; then
    [[ "$*" = 'compose ps --status running -q laravel.test' ]] || exit 2
    printf '%s' "$running_service"
    exit "$ps_status"
fi
printf '<%s>\n' "$@"
MOCK
chmod +x docker
invoke() {
    env -i PATH="$PATH" HOME="$work" SAIL_DOCKER_BINARY="$work/docker" \
        SAIL_SKIP_CHECKS="${skip_checks-1}" running_service="${running_service-}" ps_status="${ps_status-0}" "$sail" "$@"
}

check() {
    local expected actual
    expected=$(printf '<%s>\n' "${expected_args[@]}")
    actual=$(invoke "$@" </dev/null)
    if [[ "$expected" != "$actual" ]]; then
        printf 'sail %s\nexpected:\n%s\nactual:\n%s\n' "$*" "$expected" "$actual" >&2
        exit 1
    fi
}

app=(compose exec -u sail -T laravel.test)
expected_args=("${app[@]}" php artisan route:list)
check laravel route:list
check art route:list
expected_args=("${app[@]}" php artisan test '--filter=with spaces')
check test '--filter=with spaces'
expected_args=(compose go version)
check go version

# A standalone project's dotenv file is for Compose, not the shell.
printf 'APP_NAME=Laravel Demo\n' > .env
for runtime in rust go; do
    printf '%s\n' "$runtime" > .sail/runtime
    if [[ "$runtime" = rust ]]; then
        cli=(cargo run --locked --)
        tests=(env CARGO_BUILD_JOBS=1 cargo test --locked)
        expected_args=("${app[@]}" cargo fmt --check)
        check cargo fmt --check
        expected_args=(compose go version)
        check go version
    else
        cli=(go run .)
        tests=(go test ./...)
        expected_args=("${app[@]}" go version)
        check go version
        expected_args=(compose cargo --version)
        check cargo --version
    fi
    expected_args=("${app[@]}" "${cli[@]}" route:list '--name=a b')
    check laravel route:list '--name=a b'
    expected_args=("${app[@]}" "${tests[@]}" 'argument with spaces')
    check test 'argument with spaces'
    expected_args=("${app[@]}" npm run build)
    check npm run build
    expected_args=(compose exec -T redis redis-cli PING)
    check redis PING
    expected_args=(compose up -d)
    check up -d

    if [[ "$runtime" = rust ]]; then deps=(cargo add serde --features derive); else deps=(go get example.org/mod@v1.0.0); fi
    expected_args=(compose run --rm --no-deps -u sail -T laravel.test "${deps[@]}")
    skip_checks='' running_service='' check "${deps[@]}"
    expected_args=("${app[@]}" "${deps[@]}")
    skip_checks='' running_service=container-id check "${deps[@]}"
    if skip_checks='' ps_status=3 invoke "${deps[@]}" >/dev/null; then
        echo 'A Compose status failure should not start a package manager.' >&2
        exit 1
    fi
    # A generated launcher has no sibling installer binary.
    checkout_sail=$sail
    cp "$sail" "$work/sail"; sail=$work/sail
    expected_args=(compose run --rm --no-deps -u sail -T laravel.test "${cli[@]}" sail:add redis)
    skip_checks='' running_service='' check add redis
    sail=$checkout_sail
done

printf 'unknown\n' > .sail/runtime
if invoke up > /dev/null 2>&1; then
    echo 'Invalid runtime marker was accepted' >&2
    exit 1
fi

echo 'Runtime command tests passed.'
