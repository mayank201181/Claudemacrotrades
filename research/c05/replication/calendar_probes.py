"""Calendar, unit and direction probes with no dependence on the market level."""
import argparse
import json
import tempfile
from pathlib import Path
from unittest.mock import patch

import exchange_calendars as xc
import numpy as np
import pandas as pd

from technicals import data, fixing_feed, indicators, publish

SEED = 20261215


def candles(dates):
    rng = np.random.default_rng(SEED)
    reference = np.exp(rng.standard_normal(len(dates)).cumsum() / 100)
    return pd.DataFrame({"open": np.roll(reference, 1), "high": np.maximum(reference, np.roll(reference, 1)) * 1.01,
                         "low": np.minimum(reference, np.roll(reference, 1)) * .99, "close": reference},
                        index=pd.DatetimeIndex(dates, name="date"))


def holiday(index):
    # Next Friday skipped by XNYS, locally trading through Thursday.
    as_of = pd.Timestamp(index["as_of"])
    dates = pd.date_range(as_of, periods=53, freq="W-FRI")
    market = xc.get_calendar("XNYS", start=dates[0] - pd.Timedelta(weeks=20), end=dates[-1])
    observed = market.sessions
    friday = next(d for d in dates if d not in observed and d - pd.Timedelta(days=1) in observed)
    cutoff = (friday - pd.Timedelta(days=1) + pd.Timedelta(hours=23)).tz_localize("UTC")
    edge, week = data.clock("SPX", cutoff)
    bars = candles(observed[observed <= edge][-81:])
    row = dict(asset="SPX", asset_class="Indices", status="fresh", reason="", expected=str(edge.date()),
               last_week=str(week.date()), last=str(edge.date()))
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder) / "input"
        data.atomic_csv(bars, root / "bars/SPX.csv", index=True)
        data.atomic_csv(pd.DataFrame([row]), root / "coverage.csv")
        frames = publish.load_frames(root, row)
        result = {"cutoff": cutoff.isoformat(), "daily": row["last"], "weekly": str(frames["W"].index[-1].date())}
        try:
            publish.publish(root, Path(folder) / "out", Path("technicals/base_rates.csv"),
                            str(cutoff.date()), cutoff.isoformat())
            result["outcome"] = "published"
        except ValueError as exc:
            result["outcome"] = str(exc)
    return result


def partial(index):
    # Does a later close-only observation rewrite an earlier week?
    friday = pd.Timestamp(index["assets"][0]["weekly"])
    dates = pd.bdate_range(end=friday, periods=35)
    bars = candles(dates.delete(6))
    bars.attrs.update(asset="US10Y", asset_class="Rates")
    prefix = data.weekly_bars(bars.iloc[:-5], dates[-6])
    bars.loc[bars.index[-1], ["open", "high", "low"]] = np.nan
    after = data.weekly_bars(bars, friday)
    return {"latest_week": str(friday.date()), "omitted": str(dates[6].date()),
            "reappeared": [str(d.date()) for d in after.index.difference(prefix.index) if d < friday]}


def fx_cut(index):
    # Use actual DST transitions from the year of the supplied release.
    asof = pd.Timestamp(index["as_of"], tz="UTC")
    periods = pd.date_range(asof - pd.Timedelta(weeks=53), asof, freq="D")
    offset = pd.Series([d.utcoffset() for d in periods.tz_convert("America/New_York")], index=periods)
    tests = {}
    for d in offset.index[offset.diff().fillna(pd.Timedelta(0)) != pd.Timedelta(0)]:
        monday = d.tz_localize(None) + pd.offsets.Week(weekday=0)
        if d.weekday() == 0:
            monday = d.tz_localize(None)
        cut = (monday + pd.Timedelta(hours=17)).tz_localize("America/New_York").tz_convert("UTC")
        bars = candles(pd.date_range(end=cut, periods=25, freq="h"))
        latest = data.ny_daily(bars, "EURUSD", cut, [])
        tests[cut.isoformat()] = {
            "dated_monday": list(latest.index) == [monday],
            "last_hour": bool(latest.iloc[0].close == bars.iloc[-2].close),
            "excludes_open_hour": data.ny_daily(bars, "EURUSD", cut - pd.Timedelta(seconds=1), []).empty,
            "rejects_missing": data.ny_daily(bars.drop(bars.index[3]), "EURUSD", cut, []).empty,
        }
    return tests


def units(index):
    now = pd.Timestamp(index["snapshot_utc"])
    rates = np.sort(np.random.default_rng(SEED).uniform(size=4))
    stub = f"Date,2 Yr,5 Yr,10 Yr,30 Yr\n{now:%m/%d/%Y}," + ",".join(map(str, rates)) + "\n"
    with tempfile.TemporaryDirectory() as folder, patch.object(fixing_feed, "_download", return_value=stub.encode()):
        slope = fixing_feed._treasury("US2Y10Y", Path(folder), now, "refresh", now.strftime("%Y%m%d"),
                                      start_year=now.year)[0].iloc[-1]
    dates = pd.bdate_range(end=now.tz_localize(None).normalize(), periods=400)
    base = candles(dates)
    reciprocal = 1 / base.rename(columns={"high": "low", "low": "high"})
    up = base.copy()
    up.loc[:, :] *= np.exp(np.arange(len(base)) / 20)[:, None]
    pairs = [indicators.latest(panel, "D") for panel in (base, reciprocal, up, up*100)]
    return {"treasury_10_minus_2_bp": bool(np.isclose(slope, 100 * (rates[2] - rates[0]))),
            "inverted_12m_sign": pairs[0]["momentum12"]["reading"] == -pairs[1]["momentum12"]["reading"],
            "yield_up_positive": pairs[2]["sma535"]["state"] == "bull",
            "scale_invariant_atr": pairs[2]["sma535"]["reading"] == pairs[3]["sma535"]["reading"]}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("snapshot", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    index = json.loads((args.snapshot / "index.json").read_text())
    info = {"seed": SEED, "holiday": holiday(index), "partial": partial(index),
            "dst": fx_cut(index), "units": units(index)}
    args.out.write_text(json.dumps(info, indent=2) + "\n")
    print(args.out.read_text())


if __name__ == "__main__":
    main()
