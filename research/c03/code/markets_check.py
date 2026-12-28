"""Check market samples, SHA-256s and cutoffs. No release or reaction data are read."""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime
from hashlib import sha256
from math import isfinite
from pathlib import Path
import random
from tempfile import TemporaryDirectory

import markets as m
from c03io import read, write
from design import SEED


def compare(cache, prices, out, live=False):
    checks = []

    def check(key, passed, value, target, detail):
        checks.append(dict(check="markets_" + key, status="PASS" if passed else "FAIL",
                           observed=value, expected=target, detail=detail))

    records, md = read(prices), read(prices.with_name(prices.stem + "_meta.csv"))
    files = read(cache / "markets" / "sources.csv")
    urls = {r["url"] for r in files}
    rows = defaultdict(dict)
    for row in records:
        rows[row["asset"]][row["obs_utc"]] = float(row["value"])
    count = sum(map(len, rows.values()))
    check("universe", len(md) == len(rows) == 36, len(rows), 36, "16 FX pairs, 17 indices, DXY, VIX and Brent")
    check("unique", count == len(records), count, len(records), "Unique asset and UTC mark")
    bad = sum(not 0 < v or not isfinite(v) or k > m.CUTOFF for a in rows.values() for k, v in a.items())
    check("marks", not bad, bad, 0, "Future, non-positive or non-finite marks")
    bad = sum(r["source"] not in urls for r in records)
    check("provenance", not bad, bad, 0, "Marks without a retrieval URL")
    raw = cache / "markets" / "responses"
    bad = sum(sha256((raw / f["file"]).read_bytes()).hexdigest() != f["sha256"] for f in files)
    check("hash", not bad, bad, 0, f"Archive or feed hash mismatches across {len(files)} responses")
    for asset, when in {
        "EA_FX": ["2019-03-08T17:00:00Z", "2019-03-11T16:00:00Z"],
        "JP_FX": ["2019-03-08T17:00:00Z", "2019-03-11T16:00:00Z"],
        "ID_FX": ["2019-03-29T13:15:00Z", "2019-04-01T12:15:00Z"],
        "PH_FX": ["2019-03-29T13:15:00Z", "2019-04-01T12:15:00Z"],
        "JP_EQ": ["2024-11-01T06:00:00Z", "2024-11-05T06:30:00Z"],
        "KR_EQ": ["2016-07-29T06:00:00Z", "2016-08-01T06:30:00Z"],
        "IN_EQ": ["2024-11-05T10:00:00Z", "2024-03-12T10:00:00Z"],
        "US_EQ": ["2024-11-27T21:00:00Z", "2024-11-29T18:00:00Z"],
        "VIX": ["2024-11-27T21:15:00Z", "2024-11-29T18:15:00Z"],
        "DXY": ["2019-03-08T21:00:00Z", "2019-03-11T21:00:00Z"],
        "BRENT": ["2019-03-08T21:00:00Z", "2019-03-11T21:00:00Z"],
    }.items():
        n = sum(t in rows[asset] for t in when)
        check("clock_" + asset, n == len(when), n, len(when), " and ".join(when))
    for at, expected in [
        ("2026-11-27T18:14:59Z", "2026-11-25T21:15:00Z"),
        ("2026-11-27T18:15:00Z", "2026-11-27T18:15:00Z"),
        ("2026-12-14T21:14:59Z", "2026-12-11T21:15:00Z"),
        ("2026-12-14T21:15:00Z", "2026-12-14T21:15:00Z"),
    ]:
        obs = m.iso(m.last_vix_close(datetime.fromisoformat(at)))
        check("vix_asof_" + at, obs == expected, obs, expected, "Latest completed VIX observation")
    cnbc = m.cnbc((raw / "asia_eq.csv").read_bytes())
    for cc, symbol in [("PH", "PSEI"), ("TH", "SET")]:
        tv = m.tv((raw / (symbol + ".json")).read_bytes(), symbol)
        overlap = {d for d in cnbc[cc].keys() & tv.keys() if d >= m.FIRST}
        n = sum(abs(tv[d] - cnbc[cc][d]) < 0.015 for d in overlap)
        check("overlap_" + cc, n > len(overlap) * .99 and len(overlap) >= 4000,
              f"{n}/{len(overlap)}", ">99%", "CNBC and TradingView daily closes within 0.015 index points")
    with TemporaryDirectory(dir=cache / "markets") as tmp:
        tmp = Path(tmp)
        replay = tmp / "markets.csv"
        m.build(m.Cache(cache, offline=True), replay)
        equal = prices.read_bytes() == replay.read_bytes()
        meta_equal = prices.with_name(prices.stem + "_meta.csv").read_bytes() == (tmp / "markets_meta.csv").read_bytes()
        check("offline", equal and meta_equal, int(equal) + int(meta_equal), 2, "Byte-identical markets and metadata")
    if live:
        # A fresh download goes to a separate cache and cannot amend the research prices.
        alt = cache / "market_reread"
        m.build(m.Cache(alt, offline=False), alt / "markets.csv")
        repeat = {(r["asset"], r["obs_utc"]): r["value"] for r in read(alt / "markets.csv")}
        sample = random.Random(SEED).sample(records, 25)
        matched = sum(repeat.get((r["asset"], r["obs_utc"])) == r["value"] for r in sample)
        check("reread", matched == 25, matched, 25, f"Same price on independent fetch, seed {SEED}")
        vix = m.recent_vix(m.AS_OF)
        by_date = {m.iso(t): v for t, v in vix}
        last = sorted(rows["VIX"])[-252:]
        n = sum(abs(by_date.get(t, 0) - rows["VIX"][t]) < 1e-7 for t in last)
        check("daily_vix", n == 252, n, 252, "Last 252 regular closes replicated from a separate 2y request")
    write(out, checks)
    if any(item["status"] == "FAIL" for item in checks):
        raise SystemExit("Some market checks failed. See " + str(out))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--prices", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--live", action="store_true", help="Re-read prices once to a separate cache near the study cutoff.")
    compare(**vars(p.parse_args()))
