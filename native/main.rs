use std::process::ExitCode;

fn main() -> ExitCode {
    match laravel_sail::run_cli() {
        Ok(code) => ExitCode::from(code),
        Err(error) => {
            eprintln!("sail-install: {error}");
            ExitCode::FAILURE
        }
    }
}
