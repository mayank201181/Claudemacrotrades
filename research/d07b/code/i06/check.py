"""Offline checks. Add --cache to reprice the ledger and re-run the two held nulls."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re

import numpy as np
import pandas as pd
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "i06"
BASE = ("tw20", "twye")
VARIANTS = {name + tail for name in BASE for tail in ("", "_chip", "_clear")}


def audit(events, summary):
    assert set(events.variant) == set(summary.variant) == VARIANTS
    assert len(summary) == 4 * len(VARIANTS)
    assert (events.date == events.entry).all() and (events.date < events.exit).all()
    np.testing.assert_allclose(events.gross-events.cost, events.net, atol=1e-9)
    assert events.cost.gt(0).all() and events.direction.eq(1).all()
    for name, e in events.groupby("variant"):
        assert not e.date.duplicated().any()
        main = e[e.era.eq("main")].sort_values("entry")
        held = main.tail(int(np.ceil(.30*len(main))))
        assert main[main["sample"].eq("holdout")].equals(held)
        assert e["sample"].eq("pre").equals(e.era.eq("pre"))
        for row in summary[summary.variant.eq(name)].itertuples():
            q = main if row.sample == "main" else e[e["sample"].eq(row.sample)]
            assert len(q) == row.n == row.disjoint and q.net.gt(0).sum() == row.hits
            if not row.n:
                continue
            np.testing.assert_allclose([q.net.mean(), q.net.median(), q.net.gt(0).mean()*100],
                                       [row.mean, row.median, row.hit_pct])
            # Annual entries more than a bandwidth apart have the ordinary sample SE.
            assert q.entry.sort_values().diff().dropna().dt.days.gt(row.lag_days).all()
            np.testing.assert_allclose([q.net.sem(), q.net.mean()/q.net.sem()],
                                       [row.se, row.t], equal_nan=True)
            for k in ("matched", "shuffle"):
                f = row._asdict()
                below, tied = f[k+"_below"], f[k+"_tied"]
                assert f[k+"_draws"] == 1000 and not f[k+"_missing_cells"]
                np.testing.assert_allclose([(below+tied/2)/10, (1001-below)/1001],
                                           [f[k+"_rank"], f[k+"_p"]])
    clocks = pd.read_csv(OUT / "chip_clocks.csv")
    times = pd.to_datetime(clocks.et, utc=True)
    assert times.equals(pd.to_datetime(clocks.taipei, utc=True))
    for name in BASE:
        e = events[events.variant.eq(name)].sort_values("entry")
        assert e.date.dt.year.tolist() == list(range(1990, 2026))
        for row in e.itertuples():
            assert row.entry.month == 12 and row.entry.day < 21
            assert row.exit.month == (1 if name == "tw20" else 12)
            start, end = [d.tz_localize("Asia/Taipei") + pd.Timedelta(hours=13, minutes=30)
                          for d in (row.entry, row.exit)]
            inside = times[times.gt(start) & times.le(end)]
            expected = "unknown" if row.entry.year < 2018 else ("chip" if len(inside) else "clear")
            assert row.chip_status == expected
        for label in ("chip", "clear"):
            original = e[e.chip_status.eq(label)].set_index("date").net
            part = events[events.variant.eq(name+"_"+label)].set_index("date").net
            assert part.sort_index().equals(original.sort_index())
    main = events[events.era.eq("main") & events.variant.eq("tw20")]
    state = pd.read_csv(OUT / "current.csv").iloc[0]
    assert main.w.max() < state.w_pct and state.cash < min(state.mean50, state.mean200)
    assert main[main.chip_status.eq("chip")].w.lt(0).sum() == 4
    assert (state.foreign_tx_net, state.foreign_tx_rank_from_short, state.ytd_n) == (-104631, 8, 233)
    with Image.open(ROOT / "charts/i06.png") as image:
        assert image.size == (1680, 912)
        image.verify()


def replay(events, summary, sources):
    """Independent, cache-only construction with direct point-P&L arithmetic."""
    cache = Path(os.environ["D07_WORK"]) / "i06/inputs"
    for row in sources.itertuples():
        raw = (cache / row.file).read_bytes()
        if row.dates_closes_sha256:
            bar = json.loads(raw)["chart"]["result"][0]
            day = pd.to_datetime(bar["timestamp"], unit="s", utc=True).tz_convert("Asia/Taipei")
            series = pd.Series(bar["indicators"]["quote"][0]["close"],
                               index=day.tz_localize(None).normalize()).dropna().loc[:"2026-12-18"]
            clean = list(zip(series.index.strftime("%Y-%m-%d"), series.tolist(), strict=True))
            assert sha256(json.dumps(clean, sort_keys=True).encode()).hexdigest() == row.dates_closes_sha256
            if row.file == "history_twii.json":
                yahoo = series
        else:
            assert sha256(raw).hexdigest() == row.sha256
    old = pd.DataFrame(json.loads((cache / "history.json").read_bytes())["daily"])
    tape = pd.concat([old.set_index(pd.to_datetime(old.date)).close, yahoo])
    for row in events.itertuples():
        yr = row.entry.year
        start = tape.loc[:f"{yr}-12-20"].index[-1]
        i = tape.index.get_loc(start)
        stop = tape.index[i+20] if row.variant.startswith("tw20") else tape.loc[:f"{yr}-12-31"].index[-1]
        assert row.entry == start and row.exit == stop
        r = tape.loc[:start]
        assert row.ma50 == (r.iloc[-1] > r.tail(50).mean())
        assert row.ma200 == (r.iloc[-1] > r.tail(200).mean())
        np.testing.assert_allclose([row.net, row.w], [100*(tape[stop]-tape[start]-5.2)/tape[start],
                                   100*(r.iloc[-1]-r.iloc[-6])/r.iloc[-6]])
    for name in BASE:
        v = events[events.variant.eq(name) & events["sample"].eq("holdout")].copy()
        v["wd"] = v.date.dt.weekday
        actual = summary[summary.variant.eq(name) & summary["sample"].eq("holdout")].iloc[0]
        eligible = tape.loc["2021":"2025"].index.difference(v.date)
        for key in ("matched", "shuffle"):
            token = f"20261221|{name}|holdout|{key}".encode()
            rng = np.random.default_rng(int.from_bytes(sha256(token).digest()[:8], "big"))
            draws = np.zeros(1000)
            for group, rows in v.groupby(["stratum", "wd"] if key == "matched" else ["stratum"]):
                width = int(group[0][:-1])
                days = eligible
                if key == "matched":
                    days = days[(days.month == 12) & (days.weekday == group[1])]
                else:
                    days = days.append(pd.DatetimeIndex(rows.entry))
                pool = ((tape.shift(-width)-tape-5.2)*100/tape).reindex(days).to_numpy()
                if len(rows) == 1:
                    draws += pool[rng.integers(0, len(pool), 1000)]
                else:
                    draws += [rng.choice(pool, len(rows), replace=False).sum() for _ in range(1000)]
            draws /= len(v)
            assert np.isclose(draws.mean(), actual[key+"_null_mean"])
            assert np.isclose((draws < actual["mean"]).mean()*100, actual[key+"_rank"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", action="store_true")
    parser.add_argument("--release", action="store_true", help="Require the global report and BH table")
    args = parser.parse_args()
    logs = pd.read_csv(OUT / "sources.csv", keep_default_na=False)
    assert pd.to_datetime(logs.fetched_utc, utc=True).gt(pd.Timestamp("2026-12-21T03:09:11Z")).all()
    assert logs.file.is_unique and logs.sha256.str.fullmatch("[0-9a-f]{64}").all()
    search = pd.read_csv(OUT / "search.csv", keep_default_na=False)
    assert set(pd.read_csv(OUT / "prior_research.csv").URL) <= set(search.URL)
    assert pd.to_datetime(search.fetched_utc, utc=True, format="mixed").lt(pd.Timestamp("2026-12-21T03:09:11Z")).all()
    for md in OUT.glob("*.md"):
        for link in re.findall(r"\]\(([^)]+)\)", md.read_text()):
            if link.startswith("https://"):
                continue
            if not args.release and link in {"../variants.csv", "../verdicts.md"}:
                continue
            assert (OUT/link).is_file(), link
    e = pd.read_csv(OUT/"events.csv", parse_dates=["entry", "exit", "date"])
    s = pd.read_csv(OUT/"summary.csv")
    audit(e, s)
    if args.release:
        family = pd.read_csv(ROOT / "variants.csv")
        tw = family.loc[family.item.eq("i06")]
        assert set(tw.variant) == VARIANTS and not tw.bh10.any()
        primary, = tw.loc[tw.primary].itertuples()
        assert primary.variant == "tw20" and primary.positive_holdout and not primary.both_nulls
    if args.cache:
        replay(e, s, logs)
    print("i06 OK · six variants, 36 complete Decembers, clocks, diagnostics"
          + (", all payoffs and four held-out nulls repriced" if args.cache else ""))
