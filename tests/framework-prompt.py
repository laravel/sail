"""Verify that the real framework command preserves the terminal for service selection."""

import os
import subprocess
import sys

master, slave = os.openpty()
with os.fdopen(master, "r+b", buffering=0) as tty, os.fdopen(slave, "r+b", buffering=0) as child:
    tty.write(b"none\n")
    subprocess.run([*sys.argv[1:], "sail:add"], stdin=child, stdout=child, stderr=child,
                   env={**os.environ, "TERM": "xterm"}, timeout=45, check=True)
    os.set_blocking(master, False)
    output = tty.read() or b""

if b"Available services:" not in output or b"Services to add" not in output:
    sys.exit(f"The framework command did not offer service selection:\n{output.decode()}")
