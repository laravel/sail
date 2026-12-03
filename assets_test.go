package sail_test

import (
	"bytes"
	"errors"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"

	"github.com/laravel/sail"
)

func TestRunStagesBundleAndForwardsInvocation(t *testing.T) {
	project, tools, temp := t.TempDir(), t.TempDir(), t.TempDir()
	t.Chdir(project)
	t.Setenv("TMPDIR", temp)
	t.Setenv("PATH", tools+string(os.PathListSeparator)+os.Getenv("PATH"))
	// Stand in for Bash at the process boundary, without running a Docker service.
	const inspect = `#!/bin/sh
set -eu
test "$PWD" = "$PROJECT"
bundle=${1%/bin/sail-install}
test -r "$1"
test -x "$bundle/bin/sail"
test -x "$bundle/database/mysql/create-testing-database.sh"
test -r "$bundle/stubs/redis.stub"
test -r "$bundle/runtimes/standalone/Dockerfile"
test ! -e "$bundle/native/bootstrap.py"
shift
printf '%s\n' "$@"
echo diagnostic >&2
exit 19`
	t.Setenv("PROJECT", project)
	if err := os.WriteFile(filepath.Join(tools, "bash"), []byte(inspect), 0o755); err != nil {
		t.Fatal(err)
	}

	var out, diagnostics bytes.Buffer
	err := sail.Run(t.Context(), "install", []string{"--runtime", "go", "--with=one two", "--go=1.27"}, nil, &out, &diagnostics)
	var exit *exec.ExitError
	if !errors.As(err, &exit) || exit.ExitCode() != 19 {
		t.Fatalf("got %v, want the generator's exit status 19", err)
	}
	if got, want := out.String(), "install\n--runtime=go\n--runtime\ngo\n--with=one two\n--go=1.27\n"; got != want {
		t.Errorf("generator arguments = %q, want %q", got, want)
	}
	if diagnostics.String() != "diagnostic\n" {
		t.Errorf("stderr = %q", diagnostics.String())
	}
	if entries, err := os.ReadDir(temp); err != nil || len(entries) != 0 {
		t.Errorf("bundle wasn't cleaned up: %v, %v", entries, err)
	}
}

func TestGoToolRejectsOtherRuntimes(t *testing.T) {
	t.Chdir(t.TempDir())
	var diagnostics bytes.Buffer
	err := sail.Run(t.Context(), "install", []string{"--runtime=php"}, nil, nil, &diagnostics)
	if err == nil || !strings.Contains(diagnostics.String(), "runtime") {
		t.Fatalf("got %v, %q; want a runtime diagnostic", err, diagnostics.String())
	}
}
