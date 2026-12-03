package main

import (
	"fmt"
	"io/fs"
	"os"
	"os/exec"
	"syscall"

	"github.com/laravel/sail"
)

func install() error {
	python, err := exec.LookPath("python3")
	if err != nil {
		return err
	}
	bootstrap, err := sail.Files.ReadFile("native/bootstrap.py")
	if err != nil {
		return err
	}
	args := []string{"python3", "-I", "-c", string(bootstrap)}
	err = fs.WalkDir(sail.Files, ".", func(name string, entry fs.DirEntry, err error) error {
		if err != nil || entry.IsDir() || name == "native/bootstrap.py" {
			return err
		}
		data, err := sail.Files.ReadFile(name)
		if err == nil {
			args = append(args, name, string(data))
		}
		return err
	})
	if err != nil {
		return err
	}
	return syscall.Exec(python, append(append(args, "--"), os.Args[1:]...), os.Environ())
}

func main() {
	if err := install(); err != nil {
		fmt.Fprintln(os.Stderr, "sail-install:", err)
		os.Exit(1)
	}
}
