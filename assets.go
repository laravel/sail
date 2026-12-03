// Package sail contains the installer and templates shipped with the native Sail tool.
package sail

import "embed"

// Files is embedded at build time; installation never needs the source checkout.
//
//go:embed native/bootstrap.py bin/sail bin/sail-install runtimes/standalone/*
var Files embed.FS
