#!/usr/bin/env python3
"""Run with python3 tests/standalone-install.py. No Docker or language toolchains needed."""

import os
from pathlib import Path
import selectors
import shutil
import subprocess
import tempfile
import unittest


SAIL = Path(__file__).resolve().parents[1] / "bin" / "sail"
INSTALLER = SAIL.with_name("sail-install")
COMPOSE = ("compose.yaml", "compose.yml", "docker-compose.yaml", "docker-compose.yml")
RUST = '[package]\nname = "app"\n[dependencies]\nlaravel-rust = "0.1"\n'
GO = 'module app\n\ngo 1.27\n\nrequire go.laravel.com v0.1.1\n'
PHP = '{"require":{"laravel/framework":"^13.0"}}'
PHP_COMPOSE = "services:\n  laravel.test:\n    image: sail\n"


class InstallerTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name) / "Laravel project"
        self.project.mkdir()
        self.tools = Path(temp.name) / "host tools"
        self.tools.mkdir()
        for tool in ("php", "composer", "go", "cargo", "docker", "python", "python3"):
            self.executable(self.tools / tool, 'echo "$0" >> unexpected-tool\nexit 1\n')
        self.env = dict(os.environ, PATH=str(self.tools) + os.pathsep + os.environ["PATH"])

    def executable(self, path, body):
        path.write_text("#!/bin/sh\n" + body)
        path.chmod(0o755)

    def write(self, name, content):
        (self.project / name).write_text(content)

    def command(self, *args):
        return subprocess.run(args, cwd=self.project, env=self.env, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True)

    def run_sail(self, *args, error=None, executable=SAIL):
        result = self.command(executable, *args)
        if error is not None:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(error, result.stderr)
        else:
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.project / "unexpected-tool").exists())
        return result

    def install(self, *args, **kwargs):
        return self.run_sail("install", *args, **kwargs)

    def terminal(self, *args, keys=b"", error=None, executable=SAIL):
        master, slave = os.openpty()
        with os.fdopen(master, "r+b", buffering=0) as tty, os.fdopen(slave, "r+b", buffering=0) as child:
            tty.write(keys)
            result = subprocess.run([executable, *args], cwd=self.project, env=self.env,
                                    stdin=child, stdout=child, stderr=child, timeout=10)
            os.set_blocking(master, False)
            output = (tty.read() or b"").decode()
        if error is None:
            self.assertEqual(result.returncode, 0, output)
        else:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(error, output)
        self.assertFalse((self.project / "unexpected-tool").exists())
        return output

    def assert_compiled(self, runtime, services=("pgsql",)):
        self.assertEqual((self.project / ".sail/runtime").read_text(), runtime + "\n")
        self.assertEqual((self.project / "sail").read_bytes(), SAIL.read_bytes())
        self.assertTrue(os.access(self.project / "sail", os.X_OK))
        assets = SAIL.parents[1] / "stubs" / "runtime"
        template = (assets / "compose.yaml").read_text()
        self.assertIn("__SAIL_RUNTIME__", template)
        self.assertEqual((self.project / "compose.yaml").read_text(),
                         template.replace("__SAIL_RUNTIME__", runtime))
        for name in ("Dockerfile", "start", "vite.mjs"):
            self.assertEqual((self.project / ".sail" / name).read_bytes(), (assets / name).read_bytes())
        app = (self.project / ".sail/app.yaml").read_text()
        sidecars = (self.project / ".sail/services.yaml").read_text()
        self.assertIn(f"SAIL_RUNTIME: {runtime}", app)
        if not services:
            self.assertIn("services: {}", sidecars)
            self.assertNotIn("depends_on:", app)
        for service in services:
            self.assertIn(f"\n    {service}:", sidecars)
            self.assertIn(f"\n            {service}:", app)

    def test_require_block_detects_go_without_php_or_composer(self):
        self.write("go.mod", "module app\nrequire (\n  go.laravel.com v0.1.1  // framework\n)\n")
        self.install()
        self.assert_compiled("go")
        self.assertFalse((self.project / ".env").exists())

    def test_cargo_dependency_may_be_renamed(self):
        self.write("Cargo.toml", RUST.replace('laravel-rust = "0.1"',
                                              'framework = { package = "laravel-rust", version = "0.1" }'))
        self.install()
        self.assert_compiled("rust")

    def test_interactive_service_catalog_retry_and_default(self):
        self.write("Cargo.toml", RUST)
        output = self.terminal("install", keys=b"compose\nredis, mailpit\n")
        catalog = next(line for line in output.splitlines() if line.startswith("Available services:"))
        stubs = SAIL.parents[1] / "stubs"
        self.assertEqual(set(catalog.split(":")[1].split()),
                         {stub.stem for stub in stubs.glob("*.stub")} - {"compose", "devcontainer"})
        self.assertIn("Unknown Sail service: compose", output)
        self.assertEqual((self.project / ".sail/catalog").read_text().splitlines()[1], "redis,mailpit")
        self.assertIn("Available services:", self.terminal("add", keys=b"\n"))
        self.assert_compiled("rust", ("redis", "mailpit", "pgsql"))

    def test_interactive_none_and_piped_add(self):
        self.write("go.mod", GO)
        self.assertIn("Available services:", self.terminal("install", keys=b"none\n", executable=INSTALLER))
        self.assert_compiled("go", ())
        self.assertIn("Available services:", self.terminal("add", keys=b"none\n"))
        self.assert_compiled("go", ())
        result = subprocess.run([SAIL, "add"], cwd=self.project, env=self.env, input="redis\n",
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("Available services:", result.stderr)
        self.assertEqual((self.project / ".sail/catalog").read_text().splitlines()[1], "pgsql")

    def test_explicit_services_repeat_install_unattended_add_and_publish_never_prompt(self):
        self.write("go.mod", GO)
        for args in (("install", "--with=none"), ("install",), ("add", "redis"),
                     ("add", "--no-interaction"), ("publish",)):
            with self.subTest(args=args):
                self.assertNotIn("Available services:", self.terminal(*args))
        self.assert_compiled("go", ("redis", "pgsql"))

    def test_end_of_input_cancels_without_changes_and_allows_retry(self):
        self.write("Cargo.toml", RUST)
        self.terminal("install", keys=b"\x04", error="Service selection cancelled")
        self.assertEqual([path.name for path in self.project.iterdir()], ["Cargo.toml"])
        self.terminal("install", keys=b"\n")
        self.assert_compiled("rust")
        state = self.project / ".sail/catalog"
        before = state.read_bytes()
        self.terminal("add", keys=b"redis,missing\n\x04", error="Service selection cancelled")
        self.assertEqual(state.read_bytes(), before)
        self.assertFalse((self.project / ".sail-runtime.lock").exists())

    def test_checkout_compiled_install_add_and_publish_use_shared_service_generator(self):
        for runtime, manifest, content, version in (
            ("rust", "Cargo.toml", RUST, "1.99"),
            ("go", "go.mod", GO, "1.27"),
        ):
            with self.subTest(runtime=runtime):
                original = self.project
                self.project = original / runtime
                self.project.mkdir()
                try:
                    self.write(manifest, content)
                    self.write("composer.json", PHP)
                    self.run_sail("--runtime", runtime, "--with", "none", f"--{runtime}={version}",
                                  "--devcontainer", executable=INSTALLER)
                    self.assert_compiled(runtime, ())
                    self.assertIn(f'{runtime.upper()}_VERSION: "{version}"', (self.project / ".sail/app.yaml").read_text())
                    self.assertTrue((self.project / ".devcontainer/devcontainer.json").is_file())
                    self.run_sail("add", "mysql,redis")
                    self.assert_compiled(runtime, ("mysql", "redis"))
                    self.run_sail("publish", executable=INSTALLER)
                    published = self.project / "docker" / runtime
                    for asset in ("Dockerfile", "start", "vite.mjs", "database/mysql/create-testing-database.sh"):
                        self.assertEqual((published / asset).read_bytes(), (self.project / ".sail" / asset).read_bytes())
                    self.assertIn(f"docker/{runtime}", (self.project / ".sail/app.yaml").read_text())
                    self.assertIn(f"docker/{runtime}/database/mysql/", (self.project / ".sail/services.yaml").read_text())
                    self.run_sail("publish")
                finally:
                    self.project = original

    def test_detects_cargo_target_and_aliased_dependency_tables_before_toolchains(self):
        self.write("go.mod", GO)
        for table in (
            '[target.\'cfg(target_os = "linux")\'.dependencies]\n'
            '"laravel-rust" = { version = "0.1", features = ["sqs"] }\n',
            '[dependencies.framework]\nversion = "0.1"\nfeatures = [\n "database-postgres",\n]\n'
            'package = "laravel-rust" # renamed\n',
            '[dependencies]\nframework.package = "laravel-rust"\nframework.path = "../framework"\n',
        ):
            with self.subTest(table=table):
                self.write("Cargo.toml", '[package]\nname = "app"\n' + table)
                self.install(error="Choose one with --runtime")

    def test_detects_only_top_level_composer_require_and_direct_go_require(self):
        self.write("go.mod", 'module app\nrequire (\n "go.laravel.com" v0.1.1 // direct\n)\n')
        for manifest in (r'{"require":{"laravel\/framework":"^13.0"}}',
                         r'{"requ\u0069re":{"laravel\u002Fframework":"^13.0"}}'):
            self.write("composer.json", manifest)
            self.install(error="Choose one with --runtime")
        self.write("composer.json", '{"require-dev":{"laravel/framework":"^13"},'
                   '"extra":{"require":{"laravel/framework":"^13"}},'
                   '"scripts":{"foo":"echo \\"laravel/framework\\""}}')
        self.write("go.mod", 'module app\nrequire go.laravel.com v0.1.1 // indirect; https://example.org\n'
                   'replace (\n go.laravel.com => ../local\n)\n')
        self.install(error="No matching Laravel")

    def test_rust_metadata_and_non_runtime_dependencies_do_not_match(self):
        self.write("Cargo.toml", '''
[package]
name = "app"
description = """
[dependencies]
laravel-rust = "0.1"
"""
[workspace.dependencies]
laravel-rust = "0.1"
[dev-dependencies]
laravel-rust = "0.1"
[dependencies]
laravel-rust = { package = "unrelated", version = "1" }
other = { version = "1", features = ["package", "laravel-rust"] }
''')
        self.run_sail(executable=INSTALLER, error="No matching Laravel")

    def test_malformed_composer_and_saved_runtime_markers_fail_closed(self):
        self.write("composer.json", '{"require":{"laravel/framework":"^13.0"}')
        self.install(error="Cannot read composer.json")
        self.write("go.mod", GO)
        (self.project / ".sail").mkdir()
        for marker in ("go", "go\n\n", "python\n"):
            with self.subTest(marker=marker):
                self.write(".sail/runtime", marker)
                self.run_sail(executable=INSTALLER, error="Unrecognized .sail/runtime")
        (self.project / ".sail/runtime").unlink()
        (self.project / ".sail/runtime").symlink_to("../go.mod")
        self.run_sail(executable=INSTALLER, error="incomplete .sail")

    def test_unrelated_manifests_do_not_identify_a_laravel_application(self):
        self.write("go.mod", "module app\n// require go.laravel.com v1\nrequire go.laravel.com v1 // indirect\n"
                   "replace go.laravel.com => ../local\n")
        self.write("Cargo.toml", '[package]\nname="laravel-rust"\n[dependencies]\nother="0.1" # laravel-rust\n')
        self.write("composer.json", '{"name":"example/app","scripts":{"about":"laravel/framework"}}')
        self.install(error="No matching Laravel")
        self.install("--runtime", "go", error="No matching Laravel")
        self.install("--runtime", "python", error="invalid choice")
        self.assertFalse((self.project / "sail").exists())

    def test_ambiguity_override_repeat_and_switch(self):
        self.write("composer.json", PHP)
        self.write("go.mod", GO)
        self.write("Cargo.toml", RUST)
        self.write(".env", "APP_KEY=my-key\nOTHER=keep-me\n")
        self.install(error="Choose one with --runtime")
        self.install("--runtime=rust")
        self.assert_compiled("rust")
        self.write("compose.yaml", "# user-edited compose\nservices: {}\n")
        self.write(".sail/start", "# custom start\n")
        self.install()
        self.install("--runtime", "go", error="already configured")
        self.assertEqual((self.project / ".sail/start").read_text(), "# custom start\n")
        self.assertEqual((self.project / "compose.yaml").read_text(), "# user-edited compose\nservices: {}\n")
        self.assertEqual((self.project / ".env").read_text(), "APP_KEY=my-key\nOTHER=keep-me\n")

    def test_every_compose_filename_blocks_new_compiled_installs(self):
        self.write("go.mod", GO)
        for name in COMPOSE:
            with self.subTest(name=name):
                self.write(name, "existing\n")
                self.install(error="Refusing to overwrite")
                self.assertEqual((self.project / name).read_text(), "existing\n")
                self.assertFalse((self.project / ".sail").exists())
                (self.project / name).unlink()

    def test_existing_launcher_dangling_symlinks_and_partial_installs(self):
        self.write("Cargo.toml", RUST)
        self.write("sail", "my own launcher")
        self.install(error="Refusing to overwrite")
        self.assertEqual((self.project / "sail").read_text(), "my own launcher")
        (self.project / "sail").unlink()
        (self.project / "docker-compose.yml").symlink_to("missing-file")
        self.install(error="non-regular Compose")
        (self.project / "docker-compose.yml").unlink()
        (self.project / ".sail").mkdir()
        self.write(".sail/data", "user data")
        self.install(error="incomplete .sail")
        self.write(".sail/runtime", "rust\n")
        self.install(error="incomplete .sail")
        self.assertEqual((self.project / ".sail/data").read_text(), "user data")
        self.assertFalse((self.project / "compose.yaml").exists())

    def test_incomplete_installer_package_leaves_project_unchanged(self):
        self.write("go.mod", GO)
        package = self.tools / "partial-package"
        (package / "bin").mkdir(parents=True)
        for script in ("sail", "sail-install", "sail-runtime"):
            shutil.copy2(SAIL.parent / script, package / "bin" / script)
        self.install(executable=package / "bin" / "sail", error="Missing or non-regular asset")
        self.assertEqual([path.name for path in self.project.iterdir()], ["go.mod"])

    def php_project(self):
        self.write("composer.json", PHP)
        self.write("artisan", "<?php")
        self.write(".env", "APP_KEY=keep-this\nDB_PASSWORD=keep-that\n")
        (self.project / "vendor/bin").mkdir(parents=True)
        self.executable(self.project / "vendor/bin/sail", 'printf "<%s>\\n" "$@"\n')
        self.executable(self.tools / "php", """
if [ "$1" = -r ]; then grep -q '^  laravel.test:' "$3"; exit; fi
[ "$1" = artisan ] || exit 2
case "$2" in
    sail:add|sail:publish) printf '<%s>\\n' "$@" >> artisan-management; exit ;;
    sail:install) ;;
    *) exit 2 ;;
esac
shift 2
printf '%s\\n' "$@" > artisan-options
echo install >> artisan-calls
echo DB_HOST=mysql >> .env
echo changed > phpunit.xml
printf 'services:\\n  laravel.test:\\n    image: sail\\n' > compose.yaml
if [ -e simulate-launcher-collision ]; then printf 'another launcher' > sail; fi
if [ -d .devcontainer ]; then printf 'generated' > .devcontainer/devcontainer.json; fi
if [ -e hold-artisan ]; then echo ready; read -r answer || exit 3; fi
if [ -e simulate-interruption ]; then kill -TERM "$PPID"; fi
test ! -e simulated-failure
""")

    def test_php_delegation_alias_and_idempotence_with_an_unmodified_vendor(self):
        self.php_project()
        self.write("go.mod", GO)
        self.write("phpunit.xml", "original test configuration")
        self.install("--runtime", "php", "--with=mysql", "--php", "8.5")
        self.assertIn("DB_HOST=mysql\n", (self.project / ".env").read_text())
        self.write(".env", "APP_KEY=keep-this\nDB_PASSWORD=custom\nDB_HOST=mysql\n")
        self.write("phpunit.xml", "user-edited test configuration")
        self.install()
        self.assertEqual((self.project / "artisan-calls").read_text(), "install\n")
        self.assertEqual((self.project / "artisan-options").read_text(), "--with=mysql\n--php=8.5\n--no-interaction\n")
        self.assertEqual((self.project / ".env").read_text(), "APP_KEY=keep-this\nDB_PASSWORD=custom\nDB_HOST=mysql\n")
        self.assertEqual((self.project / "phpunit.xml").read_text(), "user-edited test configuration")
        result = self.command("./sail", "laravel", "route:list", "--name=two words")
        self.assertEqual((result.returncode, result.stdout), (0, "<artisan>\n<route:list>\n<--name=two words>\n"))
        self.assertEqual(self.command("./sail", "composer", "about").stdout, "<composer>\n<about>\n")
        self.assertFalse((self.project / ".sail").exists())

    def test_php_adopts_existing_sail_compose_without_rerunning_artisan(self):
        self.php_project()
        for name in COMPOSE:
            with self.subTest(name=name):
                self.write(name, PHP_COMPOSE)
                self.install()
                self.assertEqual((self.project / name).read_text(), PHP_COMPOSE)
                self.assertFalse((self.project / "artisan-calls").exists())
                (self.project / "sail").unlink()
                (self.project / name).unlink()

    def test_checkout_php_add_and_publish_forward_native_artisan_arguments(self):
        self.php_project()
        self.write("compose.yml", PHP_COMPOSE)
        self.run_sail(executable=INSTALLER)  # Explicit subcommand remains optional.
        self.write("go.mod", GO)  # Established PHP shim wins over ambiguity.
        self.run_sail("add", "mysql,redis", "-n")
        self.run_sail("publish", "--runtime=php", "--ansi", executable=INSTALLER)
        self.assertEqual((self.project / "artisan-management").read_text(),
                         "<artisan>\n<sail:add>\n<mysql,redis>\n<-n>\n"
                         "<artisan>\n<sail:publish>\n<--ansi>\n<--no-interaction>\n")
        self.assertFalse((self.project / "artisan-calls").exists())

    @unittest.skipUnless(shutil.which("php") and (SAIL.parents[1] / "vendor/autoload.php").is_file(),
                         "requires this checkout's Composer development dependencies and PHP")
    def test_real_artisan_install_adopt_add_and_publish(self):
        self.php_project()
        (self.tools / "php").unlink()
        # Native Sail checks whether Docker is up before trying to build images.
        self.executable(self.tools / "docker", "exit 1\n")
        (self.project / "vendor/autoload.php").symlink_to(SAIL.parents[1] / "vendor/autoload.php")
        (self.project / "bootstrap/cache").mkdir(parents=True)
        (self.project / "storage/logs").mkdir(parents=True)
        self.write("artisan", '''<?php
require __DIR__.'/vendor/autoload.php';
$app = Illuminate\\Foundation\\Application::configure(basePath: __DIR__)
    ->withProviders([Laravel\\Sail\\SailServiceProvider::class])->create();
exit($app->handleCommand(new Symfony\\Component\\Console\\Input\\ArgvInput));
''')
        self.install("--php=8.5", "--with=pgsql", "--devcontainer")
        compose = self.project / "compose.yaml"
        configured = compose.read_bytes()
        self.assertIn(b"./vendor/laravel/sail/runtimes/8.5", configured)
        self.assertIn(b"pgsql:", configured)
        self.assertTrue((self.project / ".devcontainer/devcontainer.json").is_file())
        self.install("--with=mysql")  # Must adopt, not re-run the command.
        self.assertEqual(compose.read_bytes(), configured)
        self.run_sail("add", "redis")
        self.assertIn(b"redis:", compose.read_bytes())
        self.run_sail("publish")
        self.assertIn(b"./docker/8.5", compose.read_bytes())
        self.assertTrue((self.project / "docker/8.5/Dockerfile").is_file())

    def test_php_rejects_unrelated_or_ambiguous_compose_and_existing_launcher(self):
        self.php_project()
        self.write("compose.yml", "services: {}\n")
        self.install(error="Cannot identify a Laravel Sail service")
        self.write("compose.yaml", PHP_COMPOSE)
        self.install(error="Multiple Compose files")
        (self.project / "compose.yaml").unlink()
        self.write("sail", "user script")
        self.install(error="existing or incomplete ./sail")
        self.assertEqual((self.project / "sail").read_text(), "user script")
        self.assertFalse((self.project / "artisan-calls").exists())

    def test_failed_php_install_restores_configuration_and_can_retry(self):
        self.php_project()
        self.write("simulated-failure", "")
        self.install(error="non-zero exit")
        self.assertEqual((self.project / ".env").read_text(), "APP_KEY=keep-this\nDB_PASSWORD=keep-that\n")
        self.assertFalse((self.project / "sail").exists())
        self.assertFalse((self.project / "compose.yaml").exists())
        self.assertFalse((self.project / "phpunit.xml").exists())
        (self.project / "simulated-failure").unlink()
        self.install()

    def test_late_launcher_collision_preserves_launcher_and_rolls_back_artisan(self):
        self.php_project()
        self.write("simulate-launcher-collision", "")
        self.write("phpunit.xml.dist", "original dist config")
        self.install("--devcontainer", error="existing or incomplete ./sail")
        self.assertEqual((self.project / "sail").read_text(), "another launcher")
        self.assertEqual((self.project / ".env").read_text(), "APP_KEY=keep-this\nDB_PASSWORD=keep-that\n")
        self.assertEqual((self.project / "phpunit.xml.dist").read_text(), "original dist config")
        for name in ("phpunit.xml", "compose.yaml", ".devcontainer", ".sail-runtime.lock"):
            self.assertFalse((self.project / name).exists())
        (self.project / "sail").unlink()
        (self.project / "simulate-launcher-collision").unlink()
        self.install("--devcontainer")
        self.assertEqual((self.project / ".devcontainer/devcontainer.json").read_text(), "generated")

    def test_concurrent_mixed_runtime_requests_cannot_publish_over_each_other(self):
        self.php_project()
        self.write("Cargo.toml", RUST)
        self.write("hold-artisan", "")
        with subprocess.Popen([INSTALLER, "--runtime=php"], cwd=self.project, env=self.env, text=True,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as first:
            try:
                with selectors.DefaultSelector() as selector:
                    selector.register(first.stdout, selectors.EVENT_READ)
                    self.assertTrue(selector.select(10), "Artisan did not start")
                self.assertEqual(first.stdout.readline(), "ready\n")
                self.install("--runtime", "rust", error=".sail-runtime.lock")
                self.install("--runtime", "php", error=".sail-runtime.lock")
            finally:
                _, stderr = first.communicate("resume\n", timeout=10)
            self.assertEqual(first.returncode, 0, stderr)
        self.assertEqual((self.project / "artisan-calls").read_text(), "install\n")
        self.assertFalse((self.project / ".sail").exists())

    def test_php_refuses_symlinked_artisan_outputs(self):
        self.php_project()
        self.write("keep", "untouched")
        (self.project / ".env").unlink()
        for name in (".env", "phpunit.xml.dist", "compose.yaml", ".devcontainer"):
            with self.subTest(name=name):
                (self.project / name).symlink_to("keep")
                self.install("--devcontainer", error={".env": "regular .env", ".devcontainer": "devcontainer configuration"}
                             .get(name, "non-regular"))
                (self.project / name).unlink()
                if name == ".env":
                    self.write(".env", "APP_KEY=original")
        self.assertEqual((self.project / "keep").read_text(), "untouched")
        self.assertFalse((self.project / "artisan-calls").exists())

    def test_existing_devcontainer_is_not_overwritten(self):
        self.php_project()
        (self.project / ".devcontainer").mkdir()
        self.write(".devcontainer/devcontainer.json", "custom")
        self.install("--devcontainer", error="existing devcontainer configuration")
        self.assertEqual((self.project / ".devcontainer/devcontainer.json").read_text(), "custom")
        self.assertFalse((self.project / "artisan-calls").exists())

    def test_interrupted_artisan_restores_original_env_and_file_permissions(self):
        self.php_project()
        env = self.project / ".env"
        env.chmod(0o600)
        self.write("simulate-interruption", "")
        self.install(error="Installation interrupted")
        self.assertEqual(env.read_text(), "APP_KEY=keep-this\nDB_PASSWORD=keep-that\n")
        self.assertEqual(env.stat().st_mode & 0o777, 0o600)
        self.assertFalse((self.project / "compose.yaml").exists())

    def test_external_term_stops_a_blocked_artisan_before_rollback(self):
        self.php_project()
        self.write("hold-artisan", "")
        with subprocess.Popen([INSTALLER], cwd=self.project, env=self.env, text=True, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE) as installer:
            try:
                with selectors.DefaultSelector() as selector:
                    selector.register(installer.stdout, selectors.EVENT_READ)
                    self.assertTrue(selector.select(10), "Artisan did not start")
                self.assertEqual(installer.stdout.readline(), "ready\n")
                self.assertTrue((self.project / "compose.yaml").is_file())
                installer.terminate()
                self.assertNotEqual(installer.wait(timeout=5), 0)
            finally:
                _, stderr = installer.communicate(timeout=10)
        self.assertIn("Installation interrupted", stderr)
        self.assertEqual((self.project / ".env").read_text(), "APP_KEY=keep-this\nDB_PASSWORD=keep-that\n")
        for name in ("sail", "compose.yaml", "phpunit.xml", ".sail-runtime.lock"):
            self.assertFalse((self.project / name).exists())


if __name__ == "__main__":
    unittest.main()
