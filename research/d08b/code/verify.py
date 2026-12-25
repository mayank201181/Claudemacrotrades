"""Read-only checks of the public deliverables. No downloads or input panels required."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit

from PIL import Image, ImageStat
from scipy.stats import false_discovery_control

import assemble
from assemble import CODE, ROOT, FREEZE, SCAN, PRIOR, TAIL, LABELS
import scorecard
from scorecard import active, rows

BASE = "5d7abe6f5feb3868c26509124109bd2166378f8f"
TASK = "astra_tasks/D08b_confirm_2026-12-22.md"
TASK_DIGEST = "d4bd6ccf01a1da9dffcacbf9ccc0b2f2ec1415a7a120d1bd8f1e8c4ffa84cf8b"
RULE_DIGEST = "6e7bbc6235b8edea5ae2ce6a9d839f4c08f74909a7be31e03da7bca199012f6f"
DIR = "research/d08b/"
REPO = ROOT.parents[1]


def git(*args):
    return subprocess.check_output(["git", "-C", REPO, *args])


def provenance(history):
    rule = (ROOT / "rules.md").read_bytes()
    assert sha256(rule).hexdigest() == RULE_DIGEST
    assert sha256((REPO / TASK).read_bytes()).hexdigest() == TASK_DIGEST
    if history:
        assert sha256(git("show", f"{BASE}:{TASK}")).hexdigest() == TASK_DIGEST
        assert git("show", f"{SCAN}:research/d08/confirm_candidates.md") == rule
        assert git("show", f"{FREEZE}:{DIR}rules.md") == rule
        assert git("show", f"{PRIOR}:{DIR}prior_research.csv") == (ROOT / "prior_research.csv").read_bytes()
        assert git("rev-parse", PRIOR+"^").decode().strip() == BASE
        assert git("rev-parse", FREEZE+"^").decode().strip() == PRIOR
        assert set(git("diff", "--name-only", BASE, FREEZE).decode().splitlines()) == {
            DIR+name for name in ("prior_research.csv", "rules.md", "code/design.md")}
        git("merge-base", "--is-ancestor", FREEZE, "HEAD")
        paths = git("diff", "--name-only", BASE, "HEAD").decode().splitlines()
        assert paths and all(p.startswith(DIR) for p in paths)
        git("diff", "--check", BASE, "HEAD")
    prior = rows(ROOT / "prior_research.csv")
    assert len(prior) == 22 and {int(r['item']) for r in prior} == set(LABELS)
    assert all(all(r.values()) and r["url"].startswith("https://") for r in prior)
    sources = 0
    for path in CODE.rglob("*sources.csv"):
        for row in rows(path):
            url = urlsplit(row["url"])
            assert url.scheme == "https" and url.hostname and not url.username, path
            assert any(v.startswith("2026-12-22") for k, v in row.items() if k.endswith("utc")), path
            if row["sha256"]:
                assert re.fullmatch("[0-9a-f]{64}", row["sha256"]), path
            else:
                assert row["status"] in ("403", "404", "503", "partial", "4.13.4"), path
            sources += 1
    print(f"{len(prior)} prior entries · {sources} dated receipt rows · protocol fingerprints verified")


def packaging():
    def strict(value):
        raise ValueError("Non-finite JSON value " + value)
    for path in ROOT.rglob("*"):
        if not path.is_file() or "__pycache__" in path.parts or path.name == "section.md":
            continue
        if path.suffix == ".md":
            for _, link, _ in assemble.LOCAL.findall(path.read_text()):
                target = (path.parent / link.split("#")[0]).resolve()
                assert target.is_file() and target.is_relative_to(ROOT), (path, link)
                assert target.name != "section.md", path
        if path.suffix == ".csv":
            with path.open(encoding="utf-8-sig", newline="") as stream:
                records = csv.reader(stream, strict=True)
                cols = next(records)
                assert len(cols) == len(set(cols)) and all(cols), path
                assert all(len(r) == len(cols) for r in records), path
        if path.suffix == ".json":
            json.loads(path.read_text(), parse_constant=strict)
    digest = json.loads((ROOT / "codex_research.json").read_text())
    page = (ROOT / "verdicts.md").read_text()
    assert page.startswith("| Item | Grade | Holdout result | Null rank | BH survive | Today")
    assert re.findall(r"^## (\d)\.", page, flags=re.M) == list("123456")
    assert page.lower().count("sources wanted") == 6
    assert len(digest) == 6 and "".join(d["grade"] for d in digest) == "CBDCBC"
    for i, d in enumerate(digest, 1):
        assert list(d) == list(assemble.DIGEST) and all(d.values())
        assert d["as_of"] == "2026-12-21" and d["n"] == len(active(i))
        file = ROOT / f"charts/i{i}.png"
        with Image.open(file) as im:
            assert im.format == "PNG" and im.width >= 1000 and im.height >= 480
            assert ImageStat.Stat(im.convert("L")).stddev[0] > 12
        assert page.count(f"](charts/i{i}.png)") == 1
    print("Digest, CSV schemas, local links, six sections and six PNGs verified")


def inference():
    ledger = rows(CODE / "tests.csv")
    tests = [r for r in ledger if r["p_shuffled"]]
    assert all(bool(r["p_shuffled"]) == (r["role"] in ("test", "primary")) for r in ledger)
    assert len(set((r["item"], r["variant"]) for r in ledger)) == len(ledger)
    p = [float(r["p_shuffled"]) for r in tests]
    q = false_discovery_control(p, method="bh")
    last = max([0] + [j for j, prob in enumerate(sorted(p), 1) if prob <= .10*j/len(p)])
    for r, adj in zip(tests, q):
        assert int(r["n"]) > 0 and (r["survive_10pct"] == "yes") == (int(r["bh_rank"]) <= last)
        assert math.isclose(float(r["q_bh"]), adj, abs_tol=1e-11)
        for k in ["p_shuffled", "p_matched", "p_selected"]:
            if r[k]:
                x = 1001*float(r[k])
                assert 1-1e-7 <= x <= 1001 and abs(round(x)-x) < 1e-6, (r, k)
        if r["p_selected"]:
            assert float(r["p_shuffled"]) <= float(r["p_selected"]) + 1e-9
    passed = [r for r in tests if r["survive_10pct"] == "yes"]
    assert Counter(r["item"] for r in passed) == {"2": 8, "5": 4, "6": 1}
    assert {r["item"] for r in passed if r["role"] == "primary"} == {"2", "5"}
    for i in LABELS:
        primary, = [r for r in tests if r["item"] == str(i) and r["role"] == "primary"]
        tail, = [r for r in tests if r["item"] == str(i) and r["variant"] == TAIL[i]]
        assert tail["survive_10pct"] == "no" and int(tail["n"]) == math.ceil(.30*int(primary["n"]))
        rank = 100*(1001-round(float(primary["p_shuffled"])*1001))/1000
        assert assemble.qualify(i)["null_rank"] == f"{rank:.1f}% · selection p {float(primary['p_selected']):.3f}"
    print(f"Independent BH step-up and SciPy · {last}/{len(p)} pass · 2 primary, 0 primary tails")


def reconcile():
    oil = active(1)
    for r in oil:
        path = rows(CODE / "i1/paths.csv", asset="Brent", signal=r["signal"])
        assert [int(x["step"]) for x in path] == list(range(1, 21))
        assert all(x["delivery"] == r["delivery"] for x in path) and r["exit"] <= r["expiry"]
        assert math.isclose(float(r["entry_mark"])-float(r["exit_mark"]), float(r["pnl"]))
        assert math.isclose(-min(float(x["pnl"]) for x in path), float(r["adverse"]))
    clock = rows(CODE / "i1/clock.csv")
    today, prior = clock[-1], clock[-2]
    assert today["date"] == "2026-12-21" and today["M2_delivery"] == "2027-03"
    assert float(today["spread23"]) < 2 < float(today["spread"])
    assert float(prior["prior_week_USD"]) < 0 < float(today["prior_week_USD"])
    assert float(today["prior_spread_change_USD"]) < 0
    for r in rows(CODE / "i1/headlines.csv", expanded="yes"):
        assert r["entry"] <= (r["wire_date"] or r["additional_utc"][:10]) <= r["exit"]
    actual = rows(CODE / "i2/live.csv")
    assert {r["ccy"]: float(r["weight"]) for r in actual} == {
        "BRL": .5, "MXN": -.25, "ZAR": .5, "INR": -.5, "IDR": -.25}
    assert math.isclose(sum(float(r["weight"])*float(r["static_carry"]) for r in actual),
                        .275, abs_tol=.0005)
    for r in active(2):
        assert abs(sum(float(r["w_"+x["ccy"]]) for x in actual)) < 1e-9
    paths = rows(CODE / "i3/paths.csv")
    minutes = rows(CODE / "i3/minute_check.csv")
    assert sum(int(r["sessions"]) for r in minutes) == sum(int(r["n_lows"]) for r in paths) == 113
    for level in range(1, 4):
        for r, mins in zip(paths, minutes, strict=True):
            assert r["year"] == mins["year"]
            assert (float(r["min_before10_pct"]) <= -level) == (r[f"hit{level}_before10"] == "True")
            assert (float(r["min_J10_pct"]) <= -level) == (int(mins[f"touched_minutes{level}"]) > 0)
    for r in active(4):
        assert float(r["prior_ma200_bp"]) < float(r["prior_bp"]) < float(r["prior_ma50_bp"])
        assert float(r["prior_bp"]) < float(r["level_bp"]) <= float(r["signal_bp"])
        assert int(r["entry_bp"])-int(r["last_yield_bp"]) == int(r["last_pnl_bp"]) == int(r["long20"])
    recross, = rows(CODE / "i4/events.csv", grid="10y round", signal="2026-12-21")
    assert recross["blocked_by"] == "2026-12-01" and recross["sample"] == "blocked"
    spread = rows(CODE / "i5/marks.csv")[-1]
    assert math.isclose((float(spread["swap_pct"])-float(spread["late_pct"]))*100, 11.99)
    cash = rows(CODE / "i5/funding.csv")[-1]
    swap = rows(CODE / "i5/swap_cost.csv")[0]
    assert float(cash["fixed_proxy_bp"]) < float(cash["cash_cost_per_3_price_bp"])+float(swap["roll_full_spread_bp"])
    for r in active(6):
        m = abs(float(r["terminal_bp"]))
        assert (r["inside"] == "True") == (m < 200)
        assert math.isclose(float(r["be_bp"]), min(200., m), abs_tol=1e-7)
    for r in rows(CODE / "positioning.csv"):
        assert int(r["net"]) == int(r["long"]) - int(r["short"])
        assert r["report"] <= r["released"] <= "2026-12-21"
    print("Deliveries, EM weights, minute touches, Treasury clock, Bund hurdle and ES cap verified")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O. The verification checks require assertions.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--history", action="store_true", help="Also require the pinned Git objects and PR ancestry")
    provenance(parser.parse_args().history)
    assemble.build(list(LABELS), check=True)
    scorecard.run(check=True)
    packaging()
    inference()
    reconcile()
