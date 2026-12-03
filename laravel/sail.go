// Package sail registers Sail's console commands in a Laravel Go application.
package sail

import (
	"bytes"
	"context"
	"errors"
	"flag"
	"os/exec"
	"strings"

	installer "github.com/laravel/sail"
	laravel "go.laravel.com"
	"go.laravel.com/console"
)

type sailPackage struct{}

// New returns the Sail package for laravel.Options.Packages.
func New() laravel.Package { return sailPackage{} }

func (sailPackage) Register(app *laravel.Registrar) error {
	app.Commands(
		&command{action: "install", description: "Install Laravel Sail's Docker Compose environment"},
		&command{action: "add", description: "Add services to an existing Sail installation"},
		&command{action: "publish", description: "Publish Sail's Docker files for customization"},
	)
	return nil
}

type command struct {
	action, description string
	options             []string
	devcontainer        bool
}

func (c *command) Name() string        { return "sail:" + c.action }
func (c *command) Description() string { return c.description }

func (c *command) Flags(f *flag.FlagSet) {
	option := func(name, usage string) {
		f.Func(name, usage, func(value string) error {
			c.options = append(c.options, "--"+name+"="+value)
			return nil
		})
	}
	if c.action == "install" {
		option("go", "Go `version` to use in the application container")
		f.BoolVar(&c.devcontainer, "devcontainer", false, "Create a .devcontainer configuration")
	}
	if c.action == "install" || c.action == "add" {
		option("with", "Comma-separated `services` to include")
	}
	option("runtime", "Application `runtime` (go)")
}

func (c *command) Arguments() []laravel.Argument {
	if c.action == "add" {
		return []laravel.Argument{{Name: "services", Description: "Services to add (space- or comma-separated)", Many: true}}
	}
	return nil
}

func (c *command) Run(ctx context.Context, term *console.Console) error {
	args := c.options
	if c.devcontainer {
		args = append(args, "--devcontainer")
	}
	if term.Input == nil {
		args = append(args, "--no-interaction")
	}
	if len(term.Args) > 0 {
		args = append(args, strings.Join(term.Args, ","))
	}
	stderr := term.Stderr()
	var diagnostic bytes.Buffer
	if term.Verbosity == console.Quiet {
		stderr = &diagnostic
	}
	err := installer.Run(ctx, c.action, args, term.Input, term.Stdout(), stderr)
	var exit *exec.ExitError
	if errors.As(err, &exit) && exit.ExitCode() > 0 {
		if diagnostic.Len() > 0 {
			term.Error(strings.TrimSpace(diagnostic.String()))
		}
		return console.Exit(exit.ExitCode())
	}
	return err
}
