# Using Sail with Laravel PHP, Rust, and Go

Each runtime uses its own package manager. Once installed, Sail runs the application in Docker. Rust and Go do not require PHP, Composer, or Python.

## PHP

In an existing Laravel application, Composer discovers the Sail provider automatically:

```shell
composer require --dev laravel/sail
php artisan sail:install
./vendor/bin/sail up -d
./vendor/bin/sail artisan migrate
./vendor/bin/sail test
```

Use `php artisan sail:add redis` to add Redis and `php artisan sail:publish` to customize the Docker files. Existing PHP applications do not need a runtime marker or a new launcher.

## Rust

Until a registry release exists, install from a Git repository and revision containing the feature. Set `SAIL_REPO` to its Git URL and `SAIL_REV` to its commit or branch:

```shell
cargo add laravel-sail --git "$SAIL_REPO" --rev "$SAIL_REV" --features framework
```

Register the provider on the application builder in `src/app.rs`:

```rust
.with_providers(|providers| {
    providers.add(laravel_sail::SailServiceProvider);
})
```

```shell
cargo run -- sail:install --with=pgsql
cargo run -- sail:add redis
./sail up -d --wait
./sail test
```

Use `./sail cargo fetch`, `./sail cargo add <crate>`, or `./sail cargo update` to manage dependencies. They work before `sail up`: Sail starts a temporary container without publishing ports or starting PostgreSQL.

## Go

In an existing Laravel Go application, install the integration:

```shell
go get "github.com/laravel/sail/laravel@$SAIL_REV"
```

To try an unmerged fork, use its module path (for example `github.com/your-name/sail`) and revision to replace the canonical module **instead**:

```shell
version=$(go list -m -f '{{.Version}}' "$SAIL_GO_FORK@$SAIL_REV")
go mod edit "-replace=github.com/laravel/sail=$SAIL_GO_FORK@$version"
go get github.com/laravel/sail/laravel
```

Import `sail "github.com/laravel/sail/laravel"` in `bootstrap/app.go` and add `sail.New()` to the existing `laravel.Options.Packages` list:

```go
Packages: []laravel.Package{sail.New()},
```

```shell
go run . sail:install --with=pgsql
go run . sail:add redis
./sail up -d --wait
./sail test
```

Use `./sail go mod download`, `./sail go get <module>@<version>`, and `./sail go mod tidy` before or after startup. Commit `go.mod` and `go.sum`.

## Configuring Rust and Go environments

- **Services:** `sail:install` and `sail:add` offer a service choice in an interactive terminal. For scripts, pass `--with=pgsql,redis` or `--with=none`. Without an explicit selection, unattended installs default to PostgreSQL. Adding a container does not install a database driver: enable the corresponding Rust feature (e.g. `database-mysql`) or register the Go driver in the app.
- **Compiler:** Sail reads `rust-version` from `Cargo.toml` or the Go version from `go.mod`. Override it on first install with `--rust=1.99` or `--go=1.27`. Add `--devcontainer` for an editor configuration.
- **Ports:** Set `APP_PORT` and `VITE_PORT` in `.env`, or run `APP_PORT=38081 VITE_PORT=35173 ./sail up -d`. Set `FORWARD_PGSQL_PORT`, `FORWARD_MYSQL_PORT`, or `FORWARD_REDIS_PORT` to avoid collisions between sidecars. API-only installs do not publish a Vite port. Apps with `package.json` and a Vite config start the dev server and queue worker alongside the backend.
- **Customization:** Use `sail:add` for new services and `.sail/services.local.yaml` for sidecar overrides on new installs. `sail:publish` points Compose at editable assets in `docker/rust` or `docker/go`; publishing again leaves edits intact. Commit the Compose files, generated assets, and `./sail`, but not `.env`. `./sail down` keeps the project's volumes.

## Bootstrapping before the app can compile

Run `/path/to/sail/bin/sail install` in the application root. The checkout launcher detects the framework dependency in `composer.json`, `Cargo.toml`, or `go.mod`. Use `--runtime php|rust|go` if more than one matches.

Without a Sail checkout, use `cargo install --locked --git "$SAIL_REPO" --rev "$SAIL_REV" laravel-sail` followed by `sail-install`, or `go get -tool "github.com/laravel/sail/cmd/sail-install@$SAIL_REV"` followed by `go tool sail-install`. For a Go fork, apply the module replacement above and omit `@$SAIL_REV` from `go get`. These tools support `install`, `add`, and `publish` without registering a framework provider.

## Trying a change to Sail itself

From a Sail Git checkout, create an example in a new or empty directory **outside** the repository:

```shell
bash tests/create-example.sh php  ../sail-examples/php
bash tests/create-example.sh rust ../sail-examples/rust
bash tests/create-example.sh go   ../sail-examples/go
```

Each command uses a pinned official Laravel starter, installs the local Sail sources under `tools/sail`, and exercises command discovery, `install`, `add`, and `publish`. The example remains usable after the command exits. Use the host toolchain for the selected language (PHP and Composer, Cargo, or Go), Git, and Docker Compose; the Rust and Go examples also use the GitHub CLI to download the starter. From the example directory, run `./sail up -d --wait` and `./sail test` (PHP: `./vendor/bin/sail`). Set different app, Vite, and forwarded service ports if you run examples simultaneously.
