"""Public C17 B2/B3 replay. Run python -m research.c17.seasonality_replay CACHE.

CACHE contains seasonality/{meta,upcoming}.json from one seasonality-data edition
and optionally public_treasury/YYYY.csv as in research/c07/g2/test_alignment.py.
Official Treasury and Japan MoF data are read in memory. Report counts only.
"""
import argparse
from collections import Counter
import csv
from datetime import date, datetime, timedelta
from decimal import Decimal
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.request import urlopen

import numpy as np

from hybrid.market_sources import MOF
from research.c07.g2.test_alignment import treasury
from scripts.deskpack import deskpack
from scripts.freshness import prior_close
from seasonality import build, core


def summary(root):
    meta = json.loads((root / "meta.json").read_bytes())
    cut = date.fromisoformat(meta["asof"])
    raw = (root / "upcoming.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == meta["sha256"]["upcoming.json"]
    moves = json.loads(raw)
    with TemporaryDirectory() as temp:
        build.summary(Path(temp), meta, moves)
        body = (Path(temp) / "seasonality_summary.txt").read_text()
    h = meta["horizons"].index(5)
    hits, confirmed, eligible = [], [], 0
    for row in meta["series"]:
        key, unit = row["id"], row["unit"]
        vals = moves[key][0][h][:5]
        if len(vals) < 5 or None in vals:
            continue
        eligible += 1
        mid = abs(np.median(vals))
        if min(vals) <= 0 <= max(vals) or mid / row["scale"] < (4 if unit == "bp" else .4):
            continue
        score = mid / np.std(vals, ddof=1) if len(set(vals)) > 1 else 0
        hits.append((-score, key, unit))
        if score and row["last"] == str(cut) and not row["stale"] and row["status"] == "ok":
            confirmed.append((-score, key))
    top = sorted(hits)[:25]
    assert [r.split()[0] for r in body.splitlines() if "5/5 years" in r] == [k for _, k, _ in top]
    assert f"{len(hits)} of {eligible} eligible" in body
    with patch.object(deskpack, "get", lambda name, **kw: meta if name.endswith("meta.json") else raw.decode()):
        _, rows = deskpack.seasonality(cut + timedelta(days=1))
    if confirmed:
        neg, key = min(confirmed)
        assert f"through {cut} is {key} {-neg:.2f}x" in rows[0]
    print(cut, f"{len(hits)}/{eligible}", "top 25 by unit", dict(Counter(u for _, _, u in top)))
    return cut


def check_weeks(ticks, calendar, cut):
    days = sorted(ticks)
    s = core.Series(dict(unit="bp", asset_class="Rates", calendar=calendar), days, [ticks[d]/10 for d in days])
    count = recovered = 0
    for y, row in core.calendar_years(s, cut)[1].items():
        for w, move in enumerate(row, 1):
            try:
                sunday = date.fromisocalendar(y, w, 7)
            except ValueError:
                assert w == 53 and move is None
                continue
            a, b = [prior_close(sunday + timedelta(days=d), calendar, "daily") for d in (-6, 1)]
            expected = ticks[b] - ticks[a] if a in ticks and b in ticks and a < b <= cut else None
            assert move == expected, (calendar, y, w)
            if expected is not None:
                count += 1
                recovered += (sunday-b).days > 4 or (sunday-a).days > 11
    assert count and (calendar != "JPY" or recovered)
    print(calendar, count, "weekly moves verified,", recovered, "outside prior tolerance")


def japan(cut):
    with urlopen(MOF + "historical/jgbcme_all.csv", timeout=30) as response:
        lines = response.read().decode("cp932", errors="replace").splitlines()
    ticks = {}
    for row in csv.DictReader(lines[1:]):
        if (row.get("Date") or "")[:1].isdigit() and row.get("10Y") not in ("", "-", None):
            day = datetime.strptime(row["Date"], "%Y/%m/%d").date()
            if day <= cut:
                ticks[day] = int(Decimal(row["10Y"]) * 1000)
    return ticks


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    cache = parser.parse_args().cache
    cut = summary(cache / "seasonality")
    us = cache / "public_treasury"
    check_weeks(treasury(cut, us if us.is_dir() else None), "XSIF", cut)
    check_weeks(japan(cut), "JPY", cut)
