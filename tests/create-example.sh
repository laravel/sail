#!/usr/bin/env bash
# Create a reusable official Laravel app with this working copy of Sail installed.
set -euo pipefail

if [[ $# != 2 || ! $1 =~ ^(php|rust|go)$ || -z $2 ]]; then
    echo "Usage: $0 {php|rust|go} EMPTY_DESTINATION" >&2
    exit 2
fi

runtime=$1
sail=$(cd "$(dirname "$0")/.." && pwd -P)
mkdir -p -- "$2"
app=$(cd -- "$2" && pwd -P)
if [[ $app == "$sail" || $app == "$sail/"* ]]; then
    echo "Choose a destination outside the Sail checkout." >&2
    exit 1
fi
shopt -s dotglob nullglob
contents=("$app"/*)
if (( ${#contents[@]} )); then
    echo "Refusing to overwrite nonempty destination: $app" >&2
    exit 1
fi

# Stage downloads before installing the framework package in the final app path.
work=$(mktemp -d "$app/.sail-example.XXXXXXXX")
trap 'rm -rf "$work"' EXIT
mkdir "$work/sail" "$work/app"

# Use working-tree contents of tracked files, not unrelated local files.
(
    cd "$sail"
    git ls-files -z |
        while IFS= read -r -d '' file; do
            if [[ -f $file || -L $file ]]; then printf '%s\0' "$file"; fi
        done | tar -cf - --null -T -
) | tar -xf - -C "$work/sail"

cd "$work/app"
case "$runtime" in
    php) composer create-project laravel/laravel . v13.11.0 --remove-vcs --no-interaction --prefer-dist ;;
    rust|go)
        case "$runtime" in
            rust) ref=53c0ea15446e62fa719844c8b0a7426e72fc8baa ;; # laravel/rust v0.1.3
            go)   ref=37f23314e35af2cbd8ee928cb2bb922aaa2207ce ;; # laravel/go v0.1.1
        esac
        gh api "repos/laravel/$runtime/tarball/$ref" | tar -xz --strip-components=1
        ;;
esac
mkdir -p tools
mv "$work/sail" tools/sail

contents=("$app"/*)
if (( ${#contents[@]} != 1 )) || [[ ${contents[0]} != "$work" ]]; then
    echo "Destination changed during setup; leaving it untouched: $app" >&2
    exit 1
fi
mv -- ./* "$app/"
cd "$app"

launcher=./sail
if [[ $runtime == php ]]; then
    launcher=./vendor/bin/sail
    composer config --json repositories.sail '{"type":"path","url":"tools/sail","options":{"versions":{"laravel/sail":"dev-local"}}}'
    composer require --dev laravel/sail:dev-local --no-interaction
    php_version=$(php -r 'echo PHP_MAJOR_VERSION.".".PHP_MINOR_VERSION;')
    for action in install add publish; do php artisan help "sail:$action"; done
    # Artisan eagerly pulls/builds if it can reach Docker. Only scaffold the example.
    (
        unset DOCKER_CONTEXT
        export DOCKER_HOST=unix:///dev/null
        php artisan sail:install --php="$php_version" --with=pgsql --devcontainer --no-interaction
        php artisan sail:add redis --no-interaction
        php artisan sail:publish --no-interaction
    )
    test -s "docker/$php_version/Dockerfile"
    test -x "$launcher"
elif [[ $runtime == rust ]]; then
    # Rust embeds the app's path. Keep future host builds out of the starter's machine-wide cache, too.
    awk '!/^build-dir = /' .cargo/config.toml > "$work/config.toml"
    mv "$work/config.toml" .cargo/config.toml
    CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$work/target}" bash "$sail/tests/framework-rust.sh" "$app" "$app/tools/sail"
else
    bash "$sail/tests/framework-go.sh" "$app" "$app/tools/sail"
fi

services=$(docker compose config --services)
printf '%s\n' "$services"
for service in laravel.test pgsql redis; do grep -Fxq "$service" <<< "$services"; done

printf '\nReady to use. From any shell:\n  cd %q\n  %s up -d --wait\n' "$app" "$launcher"
if [[ $runtime == php ]]; then printf '  %s artisan migrate\n' "$launcher"; fi
printf '  %s test\n  %s down\n' "$launcher" "$launcher"
