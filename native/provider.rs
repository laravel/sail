use super::{Action, Add, Install, Runtime};
use laravel::{
    console::{command, Console},
    container::Registrar,
    foundation::ServiceProvider,
};

/// Register `sail:install`, `sail:add`, and `sail:publish` in a Laravel application.
pub struct SailServiceProvider;

impl ServiceProvider for SailServiceProvider {
    fn register(&self, app: &mut Registrar) {
        app.discover(env!("CARGO_CRATE_NAME"));
    }
}

/// Install Sail's Docker development environment.
#[command("sail:install")]
async fn install(
    #[command(flatten)] options: Install,
    console: &mut Console,
) -> laravel::Result<u8> {
    run(Action::Install(options), console).await
}

/// Add services to an existing Sail installation.
#[command("sail:add")]
async fn add(#[command(flatten)] options: Add, console: &mut Console) -> laravel::Result<u8> {
    run(Action::Add(options), console).await
}

/// Publish the Sail Docker files for customization.
#[command("sail:publish")]
async fn publish(
    #[command(flatten)] options: Runtime,
    console: &mut Console,
) -> laravel::Result<u8> {
    run(Action::Publish(options), console).await
}

async fn run(action: Action, console: &mut Console) -> laravel::Result<u8> {
    let app = laravel::config().app.base_path.clone();
    let no_interaction = !console.is_interactive();
    Ok(laravel::task::spawn_blocking(move || action.run(&app, no_interaction)).await??)
}
