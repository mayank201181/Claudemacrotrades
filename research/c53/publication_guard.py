"""Run A52 on generated files, naming each path staged in its private, local test repo."""
from pathlib import Path
import runpy
import subprocess
import tempfile
from unittest.mock import patch

original = subprocess.run
temporary = Path(tempfile.gettempdir()).resolve()


def by_name(command, *args, **kwargs):
    if isinstance(command, list) and command[0] == "git" and "add" in command:
        repo = Path(next(c.split("=", 1)[1] for c in command if c.startswith("--git-dir="))).resolve()
        root = Path(next(c.split("=", 1)[1] for c in command if c.startswith("--work-tree="))).resolve()
        assert root.name == "out" and repo == root.parent / "local.git"
        assert root.parent.parent == temporary and root.parent.name.startswith("a52-guard-")
        index = command.index("add")
        names = command[index + 1:]
        if names == ["--all"]:
            names = sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())
        assert names and all((root / name).is_file() and
                             (root / name).resolve().is_relative_to(root) for name in names)
        command = [*command[:index + 1], "--", *names]
    return original(command, *args, **kwargs)


if __name__ == "__main__":
    with patch.object(subprocess, "run", by_name):
        runpy.run_path("tests/technicals/a52_publish_guard.py", run_name="__main__")
