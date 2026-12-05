"""Prove failed publication and Git staging with generated data in a disposable repository."""
from datetime import date, timedelta
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from technicals.indicator_publish import write_indicator_files
from technicals.publish import publish


def check():
    with TemporaryDirectory(prefix="a52-guard-") as tmp:
        root = Path(tmp)
        private, out, database = root / "private", root / "out", root / "local.git"
        private.mkdir()
        (private / "coverage.csv").write_text(
            "asset,asset_class,source,first,last,rows,status,reason,expected,last_week\n"
            "EURUSD,FX G10,,,,0,unavailable,timeout,2025-01-07,\n"
        )
        rates = private / "base_rates.csv"
        rates.write_text(
            "asset,asset_class,signal,timeframe,direction,is_n,is_hit,is_mean,q,"
            "oos_n,oos_hit,oos_mean,label,rc_p,oos_net\n"
            "EURUSD,FX G10,sma50_state,D,long,0,,,,0,,,NO EDGE,,\n"
        )
        subprocess.run(["git", "init", "-q", "--bare", str(database)], check=True)
        env = {**os.environ, "GUARD_PYTHON": sys.executable, "PYTHONPATH": os.pathsep.join(
            str(Path(p or ".").resolve()) for p in sys.path)}
        def git(*args, check=True):
            return subprocess.run(["git", f"--git-dir={database}", f"--work-tree={out}",
                                   "-c", "user.name=Publication test", "-c", "user.email=test@example.invalid",
                                   *args], capture_output=True, text=True, env=env, check=check)

        def publish_and_commit(snapshot):
            publish(private, out, rates, snapshot)
            git("add", "--all")
            git("commit", "-q", "-m", "Local publication")

        publish_and_commit("2025-01-07")
        prior = git("rev-parse", "HEAD").stdout.strip()
        assert not git("remote").stdout
        candles = [{"date": str(date(2000, 1, 1) + timedelta(days=i)),
                    "open": i + 2, "high": i + 4, "low": i + 1, "close": i + 3}
                   for i in range(4)]
        card = Path("indicator-assets/EURUSD.json")
        def add_candles(path):
            data = json.loads(path.read_bytes())
            data["candles"] = candles
            path.write_text(json.dumps(data))

        results = {}
        for scenario, expected in (("extra file", "unexpected or missing publication file"),
                                   ("inside allowed indicator shard", "raw-series key found")):
            def bad_writer(stage, *args):
                build = write_indicator_files(stage, *args)
                if scenario == "extra file":
                    (stage / "candles.json").write_text(json.dumps(candles))
                else:
                    add_candles(stage / card)
                return build

            with patch("technicals.indicator_publish.write_indicator_files", bad_writer):
                try:
                    publish_and_commit("2025-01-08")
                except ValueError as error:
                    assert str(error) == expected, error
                    results[scenario] = str(error)
                else:
                    raise AssertionError("Publication accepted a candle series")
            assert git("rev-parse", "HEAD").stdout.strip() == prior
            assert not git("status", "--porcelain").stdout

        # CI gates publication before Git staging. This extra local-only hook executes
        # the same real audit against an exported index in an actual commit attempt.
        hook = database / "hooks/pre-commit"
        hook.write_text(
            '#!/bin/sh\nset -eu\nstaged=$(mktemp -d)\ntrap \'rm -rf "$staged"\' EXIT\n'
            'git checkout-index --all --prefix="$staged/"\n"$GUARD_PYTHON" -m technicals.audit "$staged"\n'
        )
        hook.chmod(0o755)
        add_candles(out / card)
        git("add", str(card))
        failure = git("commit", "-q", "-m", "Reject generated candles", check=False)
        assert failure.returncode and "raw-series key found" in failure.stderr, failure.stderr
        assert git("rev-parse", "HEAD").stdout.strip() == prior
        return {"production_stage_rejections": results, "hook_commit_exit": failure.returncode,
                "hook_error": failure.stderr.splitlines()[-1], "git_remotes": 0, "generated_rows": len(candles),
                "head_unchanged": True, "commits_before_and_after": int(git("rev-list", "--count", "HEAD").stdout)}


if __name__ == "__main__":
    print(json.dumps(check(), sort_keys=True))
