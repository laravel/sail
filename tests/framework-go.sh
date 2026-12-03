#!/usr/bin/env bash
# Register Sail in the supplied, disposable Laravel Go skeleton and exercise both entry points.
set -euo pipefail

app=$(cd "${1:?expected an application checkout}" && pwd -P)
sail=$(cd "${2:?expected a Sail checkout}" && pwd -P)
cd "$app"
replacement=$sail
if [[ $sail == "$app/"* ]]; then
    replacement="./${sail#"$app/"}" # Also resolves in the app container.
fi

go mod edit "-replace=github.com/laravel/sail=$replacement" -require=github.com/laravel/sail@v0.0.0
go get -tool github.com/laravel/sail/cmd/sail-install@v0.0.0
if ! grep -Fq 'sail.New()' bootstrap/app.go; then
    awk '
        {print}
        /^import \($/ {print "\tsail \"github.com/laravel/sail/laravel\""; imports++}
        /return laravel\.Options\{$/ {print "\t\tPackages: []laravel.Package{sail.New()},"; options++}
        END {if (imports != 1 || options != 1) exit 1}
    ' bootstrap/app.go > bootstrap/app.go.new
    mv bootstrap/app.go.new bootstrap/app.go
    gofmt -w bootstrap/app.go
fi
go mod tidy

scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
go build -o "$scratch/laravel" .
"$scratch/laravel" list > "$scratch/commands"
for action in install add publish; do
    grep -Fq "sail:$action" "$scratch/commands"
    "$scratch/laravel" help "sail:$action"
done

"$scratch/laravel" sail:install --runtime go --with=pgsql --go 1.27 --devcontainer --no-interaction
test "$(cat .sail/runtime)" = go
test -x sail
test -s .devcontainer/devcontainer.json
grep -Fq 'GO_VERSION: "1.27"' .sail/app.yaml
"$scratch/laravel" sail:add redis --no-interaction
grep -Eq '^[[:space:]]+redis:[[:space:]]*$' .sail/services.yaml
"$scratch/laravel" sail:publish --no-interaction
test -s docker/go/Dockerfile
test -s docker/go/database/pgsql/create-testing-database.sql

if "$scratch/laravel" sail:add nonexistent-service --no-interaction; then
    echo "Expected an invalid service to fail" >&2
    exit 1
fi

# These should recognize the framework-created installation, not replace it.
go tool sail-install --runtime go --no-interaction
go tool sail-install add redis --no-interaction
go tool sail-install publish --no-interaction
