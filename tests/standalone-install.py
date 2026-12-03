#!/usr/bin/env python3
"""Run with python3 tests/standalone-install.py. No Docker or language toolchains needed."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


SAIL = Path(__file__).resolve().parents[1] / "bin" / "sail"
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
        for tool in ("php", "composer", "go", "cargo", "docker"):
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

    def install(self, *args, error=None, executable=SAIL):
        result = self.command(executable, "install", *args)
        if error is not None:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(error, result.stderr)
        else:
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.project / "unexpected-tool").exists())

    def assert_compiled(self, runtime):
        self.assertEqual((self.project / ".sail/runtime").read_text(), runtime + "\n")
        self.assertEqual((self.project / "sail").read_bytes(), SAIL.read_bytes())
        self.assertTrue(os.access(self.project / "sail", os.X_OK))
        assets = SAIL.parents[1] / "runtimes" / "standalone"
        template = (assets / "compose.yaml").read_text()
        self.assertIn("__SAIL_RUNTIME__", template)
        self.assertEqual((self.project / "compose.yaml").read_text(),
                         template.replace("__SAIL_RUNTIME__", runtime))
        for name in ("Dockerfile", "start", "vite.mjs"):
            self.assertEqual((self.project / ".sail" / name).read_bytes(), (assets / name).read_bytes())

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
        for script in ("sail", "sail-install"):
            shutil.copy2(SAIL.parent / script, package / "bin" / script)
        self.install(executable=package / "bin" / "sail", error="No such file")
        self.assertEqual([path.name for path in self.project.iterdir()], ["go.mod"])

    def php_project(self):
        self.write("composer.json", PHP)
        self.write("artisan", "<?php")
        self.write(".env", "APP_KEY=keep-this\nDB_PASSWORD=keep-that\n")
        (self.project / "vendor/bin").mkdir(parents=True)
        self.executable(self.project / "vendor/bin/sail", 'printf "<%s>\\n" "$@"\n')
        self.executable(self.tools / "php", """
if [ "$1" = -r ]; then grep -q '^  laravel.test:' "$3"; exit; fi
[ "$1" = artisan ] && [ "$2" = sail:install ] || exit 2
shift 2
printf '%s\\n' "$@" > artisan-options
echo install >> artisan-calls
echo DB_HOST=mysql >> .env
echo changed > phpunit.xml
printf 'services:\\n  laravel.test:\\n    image: sail\\n' > compose.yaml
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


if __name__ == "__main__":
    unittest.main()
