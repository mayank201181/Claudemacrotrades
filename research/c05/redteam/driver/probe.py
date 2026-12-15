"""C05 E5 adversarial checks. Generated observations and no requests to providers."""

import argparse
import copy
import json

import numpy as np
import pandas as pd

from scripts.trendlabels import divergence as e5
from drivers_live import build as driver

SEED = 20261215


def generated():
    seq = np.random.default_rng(SEED)
    dates = pd.bdate_range(end=str(SEED), periods=666)
    frames = {}
    for s in (
        "GBPUSD",
        "USDJPY",
        "EURUSD",
        "SPX",
        "NKY",
        "BRENT",
        "NDX",
        "DXY",
        "SOX",
        "UST2Y",
        "UST10Y",
        "EU2Y",
        "US_JP_2Y",
        "VIX",
        "HSI",
        "USDCNH",
        "USDKRW",
    ):
        moves = seq.standard_normal(len(dates))
        x = (
            moves.cumsum()
            if s.endswith("Y") and s not in {"USDJPY", "NKY", "DXY"}
            else np.exp((moves / 200).cumsum())
        )
        frames[s] = pd.DataFrame({"close": x, "high": x + 0.001, "low": x - 0.001}, index=dates)
    as_of = (dates[-1] + pd.Timedelta(hours=23)).tz_localize("UTC").isoformat()
    return frames, as_of


def fixture(f, as_of):
    # Publish exact previous-date vectors from the existing driver builder.
    day = f["GBPUSD"].index[-1].date().isoformat()
    columns = ("GBPUSD", "US2Y", "SPX", "BRENT")
    vals = {s: f["UST2Y" if s == "US2Y" else s].close for s in columns}
    kinds = {s: "bp" if s == "US2Y" else "px" for s in columns}
    t = driver.aligned(vals, kinds, list(columns))
    fits = driver.prior_fits(t)
    model = dict(
        to=day,
        fit_first=t.index[-61].date().isoformat(),
        drivers=list(columns[1:]),
        parts=[dict(key=k, unit="bp" if k == "US2Y" else "%", beta=0) for k in columns[1:]],
        prior_fits=fits,
    )
    return dict(
        schema=1,
        built_at=as_of,
        windows=dict(long=driver.LONG),
        targets=[dict(key=columns[0], model=model, unit="%", last_date=day)],
        input_dates=dict.fromkeys(columns, day),
    )


def inspect():
    seq, now = generated()
    snaps = fixture(seq, now)
    fx = {"GBPUSD": "g10_fx"}

    def cable(prices, **kwargs):
        return e5.build_divergence(prices, fx, now, **kwargs)["GBPUSD"]

    out = {"seed": SEED, "as_of": now}
    h1, h5 = "1d", "5d"
    regular = cable(seq)
    direct = cable(seq, drivers=snaps)
    for window in (h1, h5):
        assert regular[window]["beta_source"] == "drivers_live refit"
        assert direct[window]["beta_source"] == "drivers-data"
        assert abs(regular[window]["implied_pct"] - direct[window]["implied_pct"]) <= 1.1e-5
    out["prior_fits_used"] = {w: direct[w]["fit_to"] for w in (h1, h5)}
    changed = copy.deepcopy(snaps)
    for part in changed["targets"][0]["model"]["parts"]:
        part["beta"] += 1
    assert direct == cable(seq, drivers=changed)
    out["same_day_slope_excluded"] = True
    for invalid in ("stale", "later", "wrong_unit", "omit"):
        altered = copy.deepcopy(snaps)
        top = altered["targets"][0]
        if invalid == "stale":
            altered["input_dates"]["US2Y"] = seq["GBPUSD"].index[-4].date().isoformat()
        if invalid == "later":
            altered["built_at"] = (pd.Timestamp(now) + pd.Timedelta(hours=1)).isoformat()
        if invalid == "wrong_unit":
            top["model"]["parts"][0]["unit"] = "%"
        if invalid == "omit":
            del top["model"]["prior_fits"]
        assert cable(seq, drivers=altered) == regular
    out["fallback_checks"] = 4
    pad = copy.deepcopy(seq)
    for x in pad.values():
        x.loc[x.index[-1] + pd.offsets.BDay()] = 10 * x.iloc[-1]
    assert regular == cable(pad)
    out["next_session_ignored"] = True
    s = copy.deepcopy(seq)
    s["GBPUSD"].iloc[-1] *= 1.1
    pos = cable(s)
    s["GBPUSD"].iloc[-1] /= 1.3
    neg = cable(s)
    assert pos[h5]["flag"] and neg[h5]["flag"] and pos[h5]["residual_atr"] > 0 > neg[h5]["residual_atr"]
    for k in ("implied_pct", "fit_to", "mean_pct", "sigma_pct", "n"):
        assert regular[h5][k] == pos[h5][k] == neg[h5][k]
    out["signed_shocks_and_fit_freeze"] = True
    for cut in range(6):
        for key in ("GBPUSD", "BRENT", "UST2Y", "SPX"):
            x = seq[key]
            current = cable({**seq, key: x.drop(x.index[-1 - cut])})
            assert current[h5] is None, (key, cut)
            if cut <= 1:
                assert current[h1] is None, (key, cut)
    out["missing_bar_suppressions"] = 24
    # Distinguish stale proofs from missing target or driver observations.
    assert cable(seq, behind={"GBPUSD": 1})["status"] == "stale"
    out["stale_target_ignored"] = True
    for key in ("NKY", "HSI"):
        eq = {key: "equities"}
        initial = e5.build_divergence(seq, eq, now)[key]
        shock = copy.deepcopy(seq)
        for k in initial[h1]["drivers"]:
            assert initial[h1]["driver_dates"][k] < initial["last_bar_date"]
            shock[k].iloc[-1] *= 2
        assert initial == e5.build_divergence(shock, eq, now)[key]
    out["local_close_timing"] = 2
    trimmed = {**seq, "GBPUSD": seq["GBPUSD"].iloc[:-1]}
    out["inconsistent_zero_lag_status"] = cable(trimmed, behind={"GBPUSD": 0})["status"]
    altered = copy.deepcopy(snaps)
    del altered["targets"][0]["model"]["fit_first"]
    for b in altered["targets"][0]["model"]["prior_fits"].values():
        b[0] += 1
    out["orphaned_prior_source"] = cable(seq, drivers=altered)[h5]["beta_source"]
    # The summary treats either missing intraday bound as close-only.
    wick = copy.deepcopy(seq)
    last_only = wick["GBPUSD"].index[-1]
    wick["GBPUSD"].loc[last_only, "low"] = np.nan
    wick["GBPUSD"].loc[last_only, "high"] *= 2
    partially_present = cable(wick)
    wick["GBPUSD"].loc[last_only, "high"] = np.nan
    wholly_missing = cable(wick)
    out["one_sided_bounds_match_summary_atr"] = (
        partially_present[h1] is None
        or partially_present[h1]["residual_atr"] == wholly_missing[h1]["residual_atr"]
    )
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", action="store_true", help="Assert the earlier candidate defects")
    earlier = parser.parse_args().before
    result = inspect()
    assert result["inconsistent_zero_lag_status"] == ("ok" if earlier else "stale")
    assert result["orphaned_prior_source"] == ("drivers-data" if earlier else "drivers_live refit")
    assert result["one_sided_bounds_match_summary_atr"] != earlier
    print(json.dumps(result, indent=2, sort_keys=True))
