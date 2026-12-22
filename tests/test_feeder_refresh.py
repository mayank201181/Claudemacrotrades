"""The morning feeders bring their scripts level with main before a build (22 Dec 2026)."""
import importlib.util
import os
from pathlib import Path

import pytest

SRC = Path(__file__).parents[1] / "scripts/feeders/feeder.py"
GOOD = "import os,sys\nopen(os.path.join(sys.argv[2],'closes_latest.txt'),'w').write('%s'*6000)\n"


@pytest.fixture
def desk(tmp_path, monkeypatch):
    live, main = tmp_path / "live", tmp_path / "main"
    for base in (live, main):
        for d in ("closes", "feeders"):
            (base / d).mkdir(parents=True)
        (base / "feeders/feeder.py").write_text("x = 1\n")
    (live / "closes/closes.py").write_text(GOOD % "o")
    monkeypatch.setenv("FEEDER_ROOT", str(live))
    monkeypatch.setenv("FEEDER_SOURCE", main.as_uri() + "/")
    monkeypatch.setenv("FEEDER_RETRY_WAIT", "0")
    spec = importlib.util.spec_from_file_location("feeder_under_test", SRC)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    def build(script):
        if script is not None:
            (main / "closes/closes.py").write_text(script)
        code = mod.cmd_build("closes", str(tmp_path / "up"))
        out = live / "closes/closes_latest.txt"
        return code, out.read_text()[:1], (live / "closes/closes.py").read_text(), (live / "feeders/status.csv").read_text()
    return build


def test_a_newer_main_is_used_the_same_morning(desk):
    code, made, script, log = desk(GOOD % "n")
    assert (code, made, script) == (0, "n", GOOD % "n") and "closes/closes.py updated from main" in log


def test_a_broken_or_missing_main_leaves_the_live_copy(desk):
    code, made, script, log = desk("def broken(:\n" * 20)
    assert (code, made, script) == (0, "o", GOOD % "o") and "not compared with main" in log


def test_unreachable_main_still_builds(desk):
    assert desk(None)[:2] == (0, "o")


def test_a_new_script_that_fails_is_put_back(desk):
    code, made, script, log = desk("import sys\nsys.exit('bad')\n" + "#" * 200)
    assert (code, made, script) == (0, "o", GOOD % "o") and "previous scripts put back" in log


def test_every_feed_script_exists_in_the_repo(desk, monkeypatch):
    text = SRC.read_text()
    spec = importlib.util.spec_from_file_location("feeder_paths", SRC)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for feed in mod.FEEDS:
        for rel in mod.SCRIPTS[feed]:
            assert (SRC.parents[1] / rel).is_file(), rel
    assert "main/scripts/" in text
