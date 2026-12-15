"""Parse only the two authorized jobs. Syntax and data contracts, no workflow execution.

Run from the assembled checkout with Python and PyYAML. Positional arguments
are REPLAY and the directory of pinned data checkouts. Shell and Python snippets
are parsed without executing. Nothing is staged and no credentials are used.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess

import yaml


def load(path):
    return json.loads(path.read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("replay", type=Path)
    parser.add_argument("snapshots", type=Path)
    args = parser.parse_args()
    allowed = {
        "technicals": "ta_comparisons.json freshness.json index.json brief.json assets indicators.json "
                      "indicator-assets indicator-studies site/vercel.json",
        "trendlabels": "labels.json report.txt ta_summary.json ta_summary.txt ta_context.json site/vercel.json",
    }
    names = {"technicals": "technicals-data", "trendlabels": "trend-data"}
    cache, receipts = set(), {}
    for job, paths in allowed.items():
        path = Path(".github/workflows") / (job + ".yml")
        wf = yaml.load(path.read_bytes(), Loader=yaml.BaseLoader)
        run = wf["jobs"]["refresh"]
        assert run["if"] == "github.ref == 'refs/heads/main'"
        assert wf["on"]["push"]["branches"] == ["main"]
        assert wf["concurrency"]["cancel-in-progress"] == "false"
        assert wf["concurrency"]["group"] == names[job]
        stages, python, shell = [], 0, 0
        for step in run["steps"]:
            uses = step.get("uses", "")
            if uses.startswith("actions/cache/restore"):
                c = step["with"]
                cache.add((c["path"], c["restore-keys"]))
            if job == "trendlabels":
                assert "actions/cache/save" not in uses
            if "run" not in step:
                continue
            body = step["run"]
            subprocess.run(["bash", "-n"], input=body, text=True, check=True)
            shell += 1
            for snippet in re.findall(r"python - <<'EOF'\n(.*?)\nEOF", body, re.S):
                ast.parse(snippet)
                python += 1
            for line in body.splitlines():
                if line.strip().startswith("git add "):
                    fields = shlex.split(line)
                    assert fields[:3] == ["git", "add", "--"]
                    stages.extend(fields[3:])
        assert sorted(stages) == sorted(paths.split())
        for name in stages:
            if name not in {"site/vercel.json", "freshness.json"}:
                assert (args.replay / names[job] / name).exists(), name
        receipts[job] = dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(), shell_steps=shell,
                             inline_python=python, staged_paths=stages, timeout_minutes=int(run["timeout-minutes"]),
                             weekdays_utc=[x["cron"] for x in wf["on"]["schedule"]])
    assert len(cache) == 1 and next(iter(cache))[1]
    comparison = {}
    for name, rows, key in (("trend-data/labels.json", "rows", "asset"),
                            ("technicals-data/indicators.json", "assets", "id"),
                            ("technicals-data/index.json", "assets", "id")):
        first = load(args.snapshots / name)
        second = load(args.replay / name)
        assert first.keys() <= second.keys()
        latest = {r[key]:r for r in second[rows]}
        absent = {}
        for row in first[rows]:
            asset = row[key]
            assert asset in latest
            gone = set(row) - latest[asset].keys()
            if gone:
                absent[asset] = sorted(gone)
        assert all(name == "technicals-data/indicators.json" and asset in {"DE2Y", "DE10Y"}
                   and keys == ["retained"] and not latest[asset]["daily"] for asset, keys in absent.items())
        comparison[name] = dict(original=len(first[rows]), current=len(latest), absent_optional=absent)
    print(json.dumps(dict(workflows=receipts, schema=comparison), indent=2))


if __name__ == "__main__":
    main()
