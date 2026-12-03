"""Run the embedded installer with the caller's working directory and terminal."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile


with tempfile.TemporaryDirectory(prefix="laravel-sail-") as directory:
    assets = iter(sys.argv[1:])
    for name in assets:
        if name == "--":
            break
        path = Path(directory, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(next(assets), encoding="utf-8")
    # The installer copies this executable into the application.
    os.chmod(Path(directory, "bin/sail"), 0o755)
    installer = Path(directory, "bin/sail-install")
    sys.exit(subprocess.call([sys.executable, installer, *assets]))
