package main

import (
	"context"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"os/signal"
	"strings"
	"syscall"

	"github.com/laravel/sail"
)

func main() {
	os.Exit(run(os.Args[1:]))
}

func run(args []string) int {
	for _, arg := range args {
		if arg == "-h" || arg == "--help" {
			fmt.Fprintln(os.Stdout, `Usage: sail-install [install|add|publish] [options]

  install [--with SERVICES] [--go VERSION] [--devcontainer]   Install Sail (default)
  add [SERVICES]                                              Add services to an existing installation
  publish                                                     Publish Sail's Docker files

Pass comma-separated service names, or none for no services. Omit SERVICES
to choose from the catalog. With --no-interaction (-n) or without a terminal,
install and add default to pgsql.`)
			return 0
		}
	}
	action := "install"
	if len(args) > 0 && !strings.HasPrefix(args[0], "-") {
		action, args = args[0], args[1:]
	}

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	err := sail.Run(ctx, action, args, os.Stdin, os.Stdout, os.Stderr)
	switch {
	case err == nil:
		return 0
	case errors.Is(err, context.Canceled):
		return 130
	}
	var exit *exec.ExitError
	if errors.As(err, &exit) && exit.ExitCode() > 0 {
		return exit.ExitCode()
	}
	fmt.Fprintln(os.Stderr, "sail-install:", err)
	return 1
}
