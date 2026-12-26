"""Compare cards and context to the original delivery at 4778297.

Optional audit for checkouts with git history. Read the original files directly,
without recomputing any outcomes or requiring the external provider cache.
"""

import csv
import gzip
import io
import json
import subprocess
from collections import Counter
from pathlib import Path

root = Path(__file__).resolve().parents[2]
orig = "4778297ddc7a40207b5a729ccc56be8eac90caad"


def before(path):
    return subprocess.check_output(["git", "show", orig + ":research/c23/" + path], cwd=root)


counts = Counter()


def check_grp(now, then, where):
    assert all(
        now[key] == then[key]
        for key in (
            "signal",
            "start_year",
            "sources",
            "completed",
            "margin",
            "age",
            "side",
            "using_proxy",
            "scope",
        )
    ), where
    for key in ("ended_before", "reached"):
        assert now[key]["n"] == then[key]["n"]
    counts["group_n"] += 1
    for key in ("ended_before", "reached", "conditional_on_reaching"):
        if "adjusted_check" in now:
            assert now["adjusted_check"][key] == then[key], (where, key)
            counts["paired_metal"] += 1
        else:
            assert now[key] == then[key], (where, key)
            counts["unchanged_other"] += 1


def check_panel(a, b, name):
    for x, y in ((a, b), (a["since_2000"], b["since_2000"])):
        for key in ("groups", "groups_class"):
            check_grp(x[key], y[key], (name, key))
        for key in (
            "age",
            "side",
            "prior_n",
            "prior_reached",
            "prior_using_proxy",
            "rank",
            "n_including_current",
            "start_year",
            "sources",
            "past_basis",
        ):
            assert x.get(key) == y.get(key), (name, key)
        assert len(x["past"]) == len(y["past"])
        for c, d in zip(x["past"], y["past"]):
            assert c.get("moves_adjusted_check", c["moves"]) == d["moves"], (c["entry"], name)
            assert all(
                c.get(k) == d.get(k)
                for k in (
                    "start",
                    "end",
                    "length",
                    "entry",
                    "entry_age",
                    "regime",
                    "confirmed_on",
                    "closes_outside",
                    "source",
                    "proxy_used",
                )
            ), (name, c["start"])
            counts["past_rows"] += 1
    counts["panels"] += 1


if __name__ == "__main__":
    old = json.loads(before("today.json"))
    new = json.loads((root / "today.json").read_text())
    assert old["coverage"] == new["coverage"] and old["regime_now"] == new["regime_now"]
    for u, v in zip(new["markets"], old["markets"], strict=True):
        assert all(
            u[k] == v[k]
            for k in (
                "market",
                "positions",
                "interesting",
                "interesting_reason",
                "list_rank",
                "age",
                "side",
                "start",
                "closes_outside",
                "reference",
            )
        )
        for a, b in ((u, v), (u["one_margin"], v["one_margin"])):
            for key in ("zones",):
                assert list(a[key]) == list(b[key])
            if a.get("age"):
                check_panel(a, b, u["market"])
            for k, x in {**a["zones"], **{k: a[k] for k in ["rsi", "macd"] if k in a}}.items():
                if x.get("groups"):
                    check_panel(x, b["zones"][k] if k.isdigit() else b[k], u["market"] + "." + k)
    print(dict(counts), flush=True)
    for f in ["regime_cases.csv.gz", "regime_views.csv.gz", "dollar_case_differences.csv.gz"]:
        a = csv.DictReader(io.StringIO(gzip.decompress(before(f)).decode()))
        b = csv.DictReader(gzip.open(root / f, "rt"))
        fields = [s for s in a.fieldnames if not (s.startswith("move") or s.startswith("further"))]
        changed = 0
        n = 0
        for x, y in zip(a, b, strict=True):
            assert all(x[k] == y[k] for k in fields), (
                f,
                n,
                [(k, x[k], y[k]) for k in fields if x[k] != y[k]],
            )
            n += 1
            for k in a.fieldnames:
                if x[k] != y[k]:
                    if f != "regime_views.csv.gz":
                        assert y["adjusted_check_" + k] == x[k], (k, x[k], y["adjusted_check_" + k])
                    changed += 1
        print(f, n, "unchanged identifiers and tags", changed, "revised outcome fields", flush=True)
    for m in ("", "one_atr/"):
        a = list(csv.DictReader(io.StringIO(before(m + "primary.csv").decode())))
        b = list(csv.DictReader(io.StringIO((root / m / "primary.csv").read_text())))
        assert len(a) == len(b) == 18
        for x, y in zip(a, b, strict=True):
            assert all(
                x[k] == y[k]
                for k in (
                    "test",
                    "side",
                    "h",
                    "n_a",
                    "n_b",
                    "months_a",
                    "months_b",
                    "eff_a",
                    "eff_b",
                    "same_close",
                    "a_first",
                    "b_first",
                    "first_year_a",
                    "first_year_b",
                    "proxy_n_a",
                    "proxy_n_b",
                )
            ), (x["test"], x["h"])
        print(m or "main", "arm counts, cluster size, pair order and proxy counts preserved")
    print("All original case checks passed.")
