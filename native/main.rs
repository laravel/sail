use std::{env, os::unix::process::CommandExt, process::Command, process::ExitCode};

fn main() -> ExitCode {
    let mut python = Command::new("python3");
    python.args(["-I", "-c", include_str!("bootstrap.py")]);
    macro_rules! asset {
        ($path:literal) => {
            python.args([$path, include_str!(concat!("../", $path))])
        };
    }
    asset!("bin/sail");
    asset!("bin/sail-install");
    asset!("runtimes/standalone/Dockerfile");
    asset!("runtimes/standalone/compose.yaml");
    asset!("runtimes/standalone/start");
    asset!("runtimes/standalone/vite.mjs");
    let error = python.arg("--").args(env::args_os().skip(1)).exec();
    eprintln!("sail-install: could not start python3: {error}");
    ExitCode::FAILURE
}
