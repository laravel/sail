use std::{env, fs, io, path::Path};

fn main() -> io::Result<()> {
    let mut assets = String::from("&[\n");
    for path in [
        "bin/sail",
        "bin/sail-install",
        "bin/sail-runtime",
        "stubs",
        "database",
        "runtimes/standalone",
    ] {
        println!("cargo:rerun-if-changed={path}");
        collect(Path::new(path), &mut assets)?;
    }
    assets.push_str("]\n");
    fs::write(
        Path::new(&env::var_os("OUT_DIR").unwrap()).join("assets.rs"),
        assets,
    )
}

fn collect(path: &Path, assets: &mut String) -> io::Result<()> {
    if path.is_dir() {
        let mut entries = fs::read_dir(path)?.collect::<Result<Vec<_>, _>>()?;
        entries.sort_by_key(|entry| entry.file_name());
        for entry in entries {
            collect(&entry.path(), assets)?;
        }
    } else if !path.starts_with("stubs") || path.extension().is_some_and(|ext| ext == "stub") {
        let name = path
            .to_str()
            .expect("non-UTF-8 asset path")
            .replace('\\', "/");
        assets.push_str(&format!(
            "    ({name:?}, include_bytes!(concat!(env!(\"CARGO_MANIFEST_DIR\"), \"/\", {name:?}))),\n"
        ));
    }
    Ok(())
}
