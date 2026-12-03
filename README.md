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

## Contributing

Thank you for considering contributing to Sail! You can read the contribution guide [here](.github/CONTRIBUTING.md).

## Code of Conduct

In order to ensure that the Laravel community is welcoming to all, please review and abide by the [Code of Conduct](https://laravel.com/docs/contributions#code-of-conduct).

## Security Vulnerabilities

Please review [our security policy](https://github.com/laravel/sail/security/policy) on how to report security vulnerabilities.

## License

Laravel Sail is open-sourced software licensed under the [MIT license](LICENSE.md).
