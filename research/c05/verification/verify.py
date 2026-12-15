"""Build a price-free receipt from logs and the two locally rebuilt data directories.

From the assembled checkout: PYTHONPATH=. python RESEARCH/verification/verify.py
REPLAY LOGS ORIGINAL_TAG ASSEMBLED_TAG. Use the --branch argument for the path
to the research folder if a different copy of the evidence is required.
"""
import argparse
from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess

from scripts.trendlabels import ta_summary as ta, trendlabels as tl


def read(path):
    return json.loads(path.read_bytes())


def checks(logs, tag, supplementary):
    result = {}
    for name in ("focus", "all"):
        text = (logs / f"{tag}-{name}.log").read_text()
        line = text.strip().splitlines()[-1]
        assert not re.search("failed|error", line), line
        result[name] = {"passed": int(re.search(r"(\d+) passed", line)[1]),
                        "subtests": int(re.search(r"(\d+) subtests passed", line)[1])}
    node = (logs / f"{tag}-node.log").read_text()
    assert not int(re.search(r"fail (\d+)", node)[1])
    result["node_passed"] = int(re.search(r"pass (\d+)", node)[1])
    result["supplemental_node"] = supplementary["node_passed"]
    result["standalone_js"] = supplementary["standalone_passed"]
    for group in supplementary["test_groups"].values():
        assert not group["exit"] and not group["fail"]
    text = (logs / f"{tag}-extra.log").read_text()
    extra = dict((k, int(v)) for k, v in re.findall(r"^(\w+) (\d+) ", text, re.M))
    assert extra
    result["standalone_python_exit"] = extra
    for name, code in extra.items():
        if code:
            error = (logs / f"{tag}-{name}.log").read_text()
            assert name == "test_cb_feeds"
            cap = list(dict.fromkeys(map(int, re.findall(r"Hard cap: [^=\n]+ = (\d+) Exa calls", error))))
            assert len(cap) == 2 and len(re.findall(r"^FAIL: ", error, re.M)) == 1
            result["cap_mismatch"] = dict(expected=cap[0], prompt=cap[1],
                                           line=int(re.search(r'test_cb_feeds.py", line (\d+)', error)[1]))
    return result


def manifest(folder):
    trend, tech = (folder / f"{name}-data" for name in ("trend", "technicals"))
    summary, context, labels = (read(trend / f"{name}.json") for name in ("ta_summary", "ta_context", "labels"))
    ranks, cards, index = (read(tech / f"{name}.json") for name in ("ta_comparisons", "indicators", "index"))
    assert summary["technical_build"] == ranks["build_id"] == cards["build_id"]
    assert context["as_of"] == summary["as_of"] == labels["generated_utc"]
    ta.guard(summary)
    ta.guard(context)
    # A51 study IDs include sma535, sma50200 and ema2050. Only accept a
    # known ID mapping to a [rank, count] pair in this specific dictionary.
    n_checked = 0
    for row in ranks["rows"].values():
        for frame in ("D", "W"):
            if not row[frame]:
                continue
            measures = row[frame].pop("ranks")
            assert set(measures) <= ta.STUDIES
            for rank, n in [*measures.values(), row[frame]["extension20"]]:
                assert rank is None or 0 <= rank <= 100
                assert type(n) is int and n >= 0
                n_checked += 1
    ta.guard(ranks)
    assert all(not set(tl.PRICE_FIELDS).intersection(r) and all("c" not in h for h in r["history"])
               for r in labels["rows"])
    rowcounts = {}
    for name, rows in (("summary", summary["rows"]), ("labels", labels["rows"]),
                       ("changes", summary["changes"]), ("ratios", summary["ratios"].values()),
                       ("breadth", summary["breadth"].values()), ("strength", summary["strength"].values()),
                       ("context", context["rows"]), ("pools", context["pools"].values()),
                       ("ranks", ranks["rows"].values()), ("A49", index["assets"]), ("A51", cards["assets"])):
        for r in rows:
            assert {"as_of", "last_bar_date", "sessions_behind"} <= r.keys(), name
            if name in {"A49", "A51"}:
                release = index if name == "A49" else cards
                assert r["as_of"] == release["as_of"]  # existing desk date, separate UTC cutoff
                assert datetime.fromisoformat(release["snapshot_utc"]).tzinfo is not None
            else:
                assert datetime.fromisoformat(r["as_of"]).tzinfo is not None
            if r["last_bar_date"] is not None:
                assert r["last_bar_date"] <= r["as_of"][:10] and r["sessions_behind"] >= 0
        rowcounts[name] = len(rows)
    digest = (trend / "ta_summary.txt").read_bytes()
    assert len(digest) < 12_000 and digest.decode() == ta.text(summary)
    lines = digest.decode().splitlines()
    wanted = {row["asset"] for row in summary["rows"]}
    assert len(wanted) == summary["n_rows"] and {line.split()[0] for line in lines[-len(wanted):]} == wanted
    shown, total = map(int, re.search(r"Changes (\d+)/(\d+)", digest.decode()).groups())
    assert total == rowcounts["changes"] and shown <= total
    return dict(as_of=summary["as_of"], generation=summary["technical_build"], rank_pairs=n_checked,
                summary_status=Counter(r["status"] for r in summary["rows"]),
                rows=rowcounts, ratios=Counter(r["status"] for r in summary["ratios"].values()),
                missing_inputs=summary["missing_inputs"], events_in_text=shown,
                confluence_matched=sum(bool(r["confluence"] and r["confluence"]["matched"]) for r in summary["rows"]),
                n_fresh_thin=sum(bool(r["status"] == "fresh" and
                                      (r.get("bar_note") or "").startswith("thin FX,")) for r in summary["rows"]),
                files={p.name: {"bytes": p.stat().st_size, "sha256": sha256(p.read_bytes()).hexdigest()}
                       for p in sorted(trend.glob("*.*")) + [tech / "ta_comparisons.json"]})


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("replay", type=Path)
    p.add_argument("logs", type=Path)
    p.add_argument("before")
    p.add_argument("after")
    p.add_argument("--branch", type=Path, default=Path(__file__).resolve().parents[1])
    args = p.parse_args()
    ancillary = read(args.branch / "ancillary/results.json")
    data = {"before": checks(args.logs, args.before, ancillary["before"]),
            "after": checks(args.logs, args.after, ancillary["after"]),
            "replay": manifest(args.replay)}
    assert data["before"].get("cap_mismatch") == data["after"].get("cap_mismatch")
    for name, expected in ancillary["after"]["site_sha256"].items():
        assert sha256((Path("site") / name).read_bytes()).hexdigest() == expected, name
    data["base"] = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    data["seed"] = read(args.branch / "definitions.sha256.json")["seed"]
    print(json.dumps(data, indent=2))


if __name__ == "__main__":
    main()
