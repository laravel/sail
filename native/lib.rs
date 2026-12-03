//! Laravel Sail's installer and optional Laravel for Rust service provider.
//!
//! Enable `framework` on your `laravel-sail` dependency, then register
//! `laravel_sail::SailServiceProvider` in `src/app.rs`:
//!
//! ```no_run
//! # #[cfg(feature = "framework")]
//! laravel::Application::configure()
//!     .with_providers(|providers| {
//!         providers.add(laravel_sail::SailServiceProvider);
//!     });
//! ```

use clap::{Args, Parser, Subcommand};
use std::{env, ffi::OsString, fs, io, os::unix::fs::PermissionsExt, path::Path, process::Command};

#[cfg(feature = "framework")]
mod provider;
#[cfg(feature = "framework")]
pub use provider::SailServiceProvider;

const ASSETS: &[(&str, &[u8])] = include!(concat!(env!("OUT_DIR"), "/assets.rs"));

#[derive(Parser)]
#[command(
    name = "sail-install",
    version,
    about = "Manage Sail in a Laravel for Rust application (default command: install)"
)]
struct Cli {
    /// Do not prompt; install and add default to pgsql when services are omitted.
    #[arg(long, short = 'n', global = true)]
    no_interaction: bool,
    #[command(subcommand)]
    action: Action,
}

#[derive(Subcommand)]
enum Action {
    /// Install Sail's Docker development environment.
    Install(Install),
    /// Add services to an existing Sail installation.
    Add(Add),
    /// Publish the Sail Docker files for customization.
    Publish(Runtime),
}

#[derive(Args)]
struct Install {
    #[command(flatten)]
    runtime: Runtime,
    /// Comma-separated services to install, or none. Omit to choose interactively (pgsql without a terminal).
    #[arg(long, value_name = "SERVICES")]
    with: Option<String>,
    /// Rust toolchain version to use in the container.
    #[arg(long, value_name = "VERSION")]
    rust: Option<String>,
    /// Generate a development container configuration.
    #[arg(long)]
    devcontainer: bool,
}

#[derive(Args)]
struct Runtime {
    /// Compatibility with earlier installers; this package targets Rust.
    #[arg(long, value_parser = ["rust"], hide = true)]
    runtime: Option<String>,
}

#[derive(Args)]
struct Add {
    #[command(flatten)]
    runtime: Runtime,
    /// Comma-separated services to add, or none.
    #[arg(long, value_name = "SERVICES")]
    with: Option<String>,
    /// Services to add, separated by commas or spaces. Omit to choose interactively (pgsql without a terminal).
    #[arg(value_name = "SERVICES")]
    services: Vec<String>,
}

/// Run the standalone installer in the current application directory.
#[doc(hidden)]
pub fn run_cli() -> io::Result<u8> {
    let mut args: Vec<OsString> = env::args_os().collect();
    let first = args
        .iter()
        .skip(1)
        .find(|arg| !matches!(arg.to_str(), Some("-n" | "--no-interaction")));
    if first.is_none_or(|first| {
        first.to_string_lossy().starts_with('-')
            && !matches!(first.to_str(), Some("--help" | "-h" | "--version" | "-V"))
    }) {
        args.insert(1, "install".into());
    }

    let cli = Cli::parse_from(args);
    cli.action.run(&env::current_dir()?, cli.no_interaction)
}

impl Action {
    fn run(self, app: &Path, no_interaction: bool) -> io::Result<u8> {
        let bundle = stage_bundle()?;
        let mut engine = Command::new("bash");
        engine
            .current_dir(app)
            .arg(bundle.path().join("bin/sail-install"));
        match self {
            Self::Install(options) => {
                engine.arg("install");
                if let Some(services) = options.with {
                    engine.arg(format!("--with={services}"));
                }
                if let Some(version) = options.rust {
                    engine.arg(format!("--rust={version}"));
                }
                if options.devcontainer {
                    engine.arg("--devcontainer");
                }
            }
            Self::Add(options) => {
                engine.arg("add");
                if let Some(services) = options.with {
                    engine.arg(format!("--with={services}"));
                }
                if !options.services.is_empty() {
                    engine.arg(options.services.join(","));
                }
            }
            Self::Publish(_) => {
                engine.arg("publish");
            }
        }
        engine.arg("--runtime=rust");
        if no_interaction {
            engine.arg("--no-interaction");
        }
        let status = engine.status()?;
        use std::os::unix::process::ExitStatusExt;
        Ok(status
            .code()
            .unwrap_or_else(|| 128 + status.signal().unwrap_or(1)) as u8)
    }
}

fn stage_bundle() -> io::Result<tempfile::TempDir> {
    let bundle = tempfile::Builder::new()
        .prefix("laravel-sail-")
        .permissions(fs::Permissions::from_mode(0o700))
        .tempdir()?;
    for &(name, bytes) in ASSETS {
        let path = bundle.path().join(name);
        fs::create_dir_all(path.parent().unwrap())?;
        fs::write(&path, bytes)?;
        if name.starts_with("bin/") || name.ends_with(".sh") || name == "stubs/runtime/start" {
            fs::set_permissions(path, fs::Permissions::from_mode(0o755))?;
        }
    }
    Ok(bundle)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn stages_embedded_files_in_a_private_ephemeral_directory() {
        let bundle = stage_bundle().unwrap();
        let path = bundle.path().to_owned();
        assert_eq!(fs::metadata(&path).unwrap().permissions().mode() & 0o077, 0);
        for &(name, bytes) in ASSETS {
            assert_eq!(fs::read(path.join(name)).unwrap(), bytes);
        }
        assert!(!path.join("native/bootstrap.py").exists());
        drop(bundle);
        assert!(!path.exists());
    }
}
