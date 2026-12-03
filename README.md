<p align="center"><img width="294" height="69" src="/art/logo.svg" alt="Logo Laravel Sail"></p>

<p align="center">
<a href="https://packagist.org/packages/laravel/sail"><img src="https://img.shields.io/packagist/dt/laravel/sail" alt="Total Downloads"></a>
<a href="https://packagist.org/packages/laravel/sail"><img src="https://img.shields.io/packagist/v/laravel/sail" alt="Latest Stable Version"></a>
<a href="https://packagist.org/packages/laravel/sail"><img src="https://img.shields.io/packagist/l/laravel/sail" alt="License"></a>
</p>

## Introduction

Sail provides a Docker powered local development experience for Laravel that is compatible with macOS, Windows (WSL2), and Linux. Other than Docker, no software or libraries are required to be installed on your local computer before using Sail. Sail's simple CLI means you can start building your Laravel application without any previous Docker experience.

#### Inspiration

Laravel Sail is inspired by and derived from [Vessel](https://github.com/shipping-docker/vessel) by [Chris Fidao](https://github.com/fideloper). If you're looking for a thorough introduction to Docker, check out Chris' course: [Shipping Docker](https://serversforhackers.com/shipping-docker).

## Official Documentation

Documentation for Sail can be found on the [Laravel website](https://laravel.com/docs/sail).

## Set up Sail in an existing Laravel application

All three frameworks expose `sail:install`, `sail:add`, and `sail:publish`. Use your application's own package manager and command runner. Rust and Go do not require PHP, Composer, or Python.

**PHP:** `composer require --dev laravel/sail`. Laravel discovers the service provider. Use the existing Artisan and Composer launcher:

```shell
php artisan sail:install --php=8.5 --with=pgsql
php artisan sail:add redis
php artisan sail:publish
./vendor/bin/sail up -d
./vendor/bin/sail test
```

**Rust:** Add the Sail library with its optional framework integration (use a Git URL and revision containing this feature):

```shell
cargo add laravel-sail --git "$SAIL_REPO" --rev "$SAIL_REV" --features framework
```

Register it on the application builder in `src/app.rs`:

```rust
.with_providers(|providers| {
    providers.add(laravel_sail::SailServiceProvider);
})
```

```shell
cargo run -- sail:install --with=pgsql
cargo run -- sail:add redis
cargo run -- sail:publish
./sail up -d --wait
./sail test
```

**Go:** `go get "github.com/laravel/sail/laravel@$SAIL_REV"`. If testing a fork, apply the module replacement below first and omit `@$SAIL_REV` from `go get`. Import `sail "github.com/laravel/sail/laravel"` in `bootstrap/app.go` and add it to the options returned by `bootstrap.Options()`, retaining any other packages:

```go
Packages: []laravel.Package{sail.New()},
```

```shell
go run . sail:install --with=pgsql
go run . sail:add redis
go run . sail:publish
./sail up -d --wait
./sail test
```

Use `sail:install --with=pgsql,redis` to select services, or `--with=none` for an app that needs no service containers. Rust and Go default to PostgreSQL for compatibility with the official starters. Set `--rust=1.99` or `--go=1.27` to override the compiler version selected from the project. `--devcontainer` also creates an editor configuration.

`sail:add` adds services without replacing your Compose file. `sail:publish` copies editable runtime files into `docker/rust` or `docker/go` and points Compose at them; publishing again keeps your edits. Older standalone projects retain their PostgreSQL data volume and settings. Commit the Compose files, `.sail/`, published assets, and project launcher; keep `.env` private.

For Rust and Go, a Vite application starts its server, queue worker, and browser dev server. An API-only application starts the backend without npm, Vite, `public/hot`, or a frontend readiness check. Provisioning a database container does not enable its driver in the app: configure the matching Cargo feature (e.g. `database-postgres` or `database-mysql`) or import the matching Go driver. Additional services such as Redis can be used as sidecars without changing the app's primary database.

Set `APP_PORT` and `VITE_PORT` to avoid port conflicts. For example, `APP_PORT=38081 VITE_PORT=35173 ./sail up -d` serves the application on `http://localhost:38081`. An API-only install does not publish a Vite port. For Rust and Go, each database has its own port setting (e.g. `FORWARD_PGSQL_PORT` or `FORWARD_MYSQL_PORT`); `FORWARD_REDIS_PORT` controls Redis. `./sail down` keeps the project's data volumes.

### Install before the application can compile

The Rust and Go standalone tools embed the same assets used by their framework packages. They are useful for bootstrapping development without registering a provider. Set `SAIL_REPO` and `SAIL_REV` to a Git URL and revision containing this feature:

```shell
cargo install --locked --git "$SAIL_REPO" --rev "$SAIL_REV" laravel-sail
sail-install
```

Alternatively, in a Go application:

```shell
go get -tool "github.com/laravel/sail/cmd/sail-install@$SAIL_REV"
go tool sail-install
```

Commit `go.mod` and `go.sum` to pin the tool for the team. To install globally from the canonical repository instead, use `go install "github.com/laravel/sail/cmd/sail-install@$SAIL_REV"` and run `sail-install`. To test an unmerged fork, set `SAIL_GO_FORK` (for example `github.com/your-name/sail`) and `SAIL_REV` to its commit, then use:

```shell
version=$(go list -m -f '{{.Version}}' "$SAIL_GO_FORK@$SAIL_REV")
go mod edit "-replace=github.com/laravel/sail=$SAIL_GO_FORK@$version"
go get -tool github.com/laravel/sail/cmd/sail-install
```

From a checkout, `/path/to/sail/bin/sail install` detects the Laravel dependency in `composer.json`, `Cargo.toml`, or `go.mod`. If more than one matches, pass `--runtime php`, `--runtime rust`, or `--runtime go`. Existing PHP `vendor/bin/sail` commands continue to work.

### Manage application dependencies

PHP uses `./vendor/bin/sail composer install`, `./vendor/bin/sail composer require vendor/package`, and `./vendor/bin/sail composer update`. Rust and Go expose their native package managers directly, including **before** `./sail up`: Sail runs a temporary container without starting the database or publishing ports. With the app running, it uses the existing container.

```shell
# Rust: fetch locked dependencies, add a crate, update one crate, remove it
./sail cargo fetch --locked
./sail cargo add serde --features derive
./sail cargo update -p serde
./sail cargo remove serde

# Go: download modules, add or upgrade a package, prune unused dependencies
./sail go mod download
./sail go get github.com/google/uuid@v1.6.0
./sail go get -u github.com/google/uuid
./sail go mod tidy
```

On a Rust checkout without `Cargo.lock`, run `./sail cargo fetch` once to generate it. Go's `mod tidy` follows your source imports: add the import before tidying to retain a dependency, or remove it first to drop the dependency. Manifest and lockfile changes are written to the project on the host.

## Contributing

Thank you for considering contributing to Sail! You can read the contribution guide [here](.github/CONTRIBUTING.md).

## Code of Conduct

In order to ensure that the Laravel community is welcoming to all, please review and abide by the [Code of Conduct](https://laravel.com/docs/contributions#code-of-conduct).

## Security Vulnerabilities

Please review [our security policy](https://github.com/laravel/sail/security/policy) on how to report security vulnerabilities.

## License

Laravel Sail is open-sourced software licensed under the [MIT license](LICENSE.md).
