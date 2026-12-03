// Package sail runs the bundled Sail installer for Laravel Go projects.
package sail

import (
	"context"
	"embed"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"syscall"
	"time"
)

// Files is embedded at build time; installation never needs the source checkout.
//
//go:embed bin/sail bin/sail-install bin/sail-runtime stubs/*.stub database runtimes/standalone/*
var Files embed.FS

// Run invokes install, add, or publish from the current project directory.
func Run(ctx context.Context, action string, args []string, stdin io.Reader, stdout, stderr io.Writer) error {
	bundle, err := os.MkdirTemp("", "laravel-sail-*")
	if err != nil {
		return err
	}
	defer os.RemoveAll(bundle)

	if err := os.CopyFS(bundle, Files); err != nil {
		return err
	}
	// embed.FS doesn't preserve executable bits on files copied into projects.
	for _, name := range []string{
		"bin/sail", "bin/sail-runtime", "runtimes/standalone/start",
		"database/mysql/create-testing-database.sh", "database/mariadb/create-testing-database.sh",
	} {
		if err := os.Chmod(filepath.Join(bundle, name), 0o755); err != nil {
			return err
		}
	}

	argv := append([]string{filepath.Join(bundle, "bin", "sail-install"), action, "--runtime=go"}, args...)
	cmd := exec.CommandContext(ctx, "bash", argv...)
	cmd.Stdin, cmd.Stdout, cmd.Stderr = stdin, stdout, stderr
	// Give the generator's rollback trap a chance to finish on cancellation.
	cmd.Cancel = func() error { return cmd.Process.Signal(syscall.SIGTERM) }
	cmd.WaitDelay = 5 * time.Second
	err = cmd.Run()
	if ctx.Err() != nil {
		return ctx.Err()
	}
	return err
}
