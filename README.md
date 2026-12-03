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

## Choose an application runtime

If you already use `php artisan sail:install` and `./vendor/bin/sail`, keep using them. The standalone installer is an alternative for **existing Laravel applications**. It uses Python 3 (3.11+ for Rust manifest detection) during installation only. From your application root, point it at a checkout of this repository:

```shell
/path/to/sail/bin/sail install
./sail up -d --wait
./sail laravel route:list
./sail test
```

The installer checks `composer.json` for `laravel/framework`, `Cargo.toml` for `laravel-rust`, and `go.mod` for `go.laravel.com`. If multiple manifests in the current directory match, select one with `install --runtime php`, `install --runtime rust`, or `install --runtime go`. This does not scaffold an application or convert its source code.

- **PHP:** Install the project's Composer dependencies, including `laravel/sail`. On first install, Artisan configures the selected services in Compose, `.env`, and PHPUnit as usual. For example, `install --runtime php --php=8.5 --with=pgsql,redis`. Reinstalling does not reapply those settings. `./sail laravel migrate` runs `artisan migrate`, and `./sail test` runs `artisan test`. Existing `vendor/bin/sail` usage is unchanged.
- **Rust:** `./sail laravel` runs the application via Cargo. Use `./sail cargo …` for the toolchain and `./sail test` for `cargo test`.
- **Go:** `./sail laravel` runs the application via `go run .`. Use `./sail go …` for the toolchain and `./sail test` for `go test ./...`.

The Rust and Go environments target the official PostgreSQL and npm/Vite starter applications. They run the web server, queue worker, and frontend dev server in Docker; no host PHP, Composer, Rust, or Go is needed. The generated Compose file and `.sail/` assets belong to your project and can be committed with `./sail`. Keep `.env` private.

To avoid a port collision, set `APP_PORT` and `VITE_PORT` in the project `.env` or pass them on startup. For example, `APP_PORT=38081 VITE_PORT=35173 ./sail up -d` serves the app at `http://localhost:38081`. `./sail down` stops the project without deleting database or dependency volumes.

### Install without a Sail checkout

The Cargo and Go tools embed the same installer and Docker templates as `bin/sail install`. Run them from your application's root; use `--runtime rust` or `--runtime go` to override detection. Python 3 is still needed for installation. No crates.io release is required.

**Rust:** Install the CLI with Cargo, not `cargo add` (Sail is a development tool, not an application library). Set `SAIL_REPO` to the Git URL and `SAIL_REV` to a commit containing the native installer:

```shell
cargo install --locked --git "$SAIL_REPO" --rev "$SAIL_REV" laravel-sail
sail-install
```

**Go:** Add Sail as a project tool, the equivalent of a Composer development dependency. Set `SAIL_REV` to a commit or version **containing this feature** in `github.com/laravel/sail`:

```shell
go get -tool "github.com/laravel/sail/cmd/sail-install@$SAIL_REV"
go tool sail-install
```

Commit `go.mod` and `go.sum` to pin the tool for the team. To install globally instead, use `go install "github.com/laravel/sail/cmd/sail-install@$SAIL_REV"` and run `sail-install`. To try an unmerged fork, use a Go module `replace` pointing the canonical module at the fork's revision.

### Manage application dependencies

PHP uses `./sail composer install`, `./sail composer require vendor/package`, and `./sail composer update`. Rust and Go expose their native package managers directly, including **before** `./sail up`: Sail runs a temporary container without starting the database or publishing ports. With the app running, it uses the existing container.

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
