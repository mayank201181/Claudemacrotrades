"""Rebuild five statistics from source quotes. No prepared panel is used.

Set C43_WORK to the root of the raw input tree. Output goes next to this file.
The sole input outside the raw files is the symbol-to-file inventory.
"""

import gzip
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import load_workbook

ROOT = Path(os.environ.get("C43_WORK", "/workspace/scratch/c43"))
RAW = ROOT / "raw"
END = pd.Timestamp("2026-12-25")
TEST = pd.Timestamp("2019-01-01")
H = 21


def chart(symbol):
    if symbol == "^HSIL":
        with gzip.open(ROOT / "c13/yahoo/2026-12-25/%5EHSIL-1d.json.gz") as source:
            obj = json.load(source)
    else:
        inventory = json.loads((ROOT / "ticker_raw.json").read_bytes())
        filename = Path(inventory[symbol]).name
        obj = json.loads(
            (ROOT / "markets/cache/raw/other/query1.finance.yahoo.com" / filename).read_bytes()
        )
    data = obj["chart"]["result"][0]
    assert data["meta"]["symbol"] == symbol
    times = pd.to_datetime(data["timestamp"], utc=True, unit="s")
    idx = times.tz_convert(data["meta"]["exchangeTimezoneName"]).tz_localize(None).normalize()
    quotes = pd.DataFrame(data["indicators"]["quote"][0], index=idx).sort_index()
    quotes = quotes.loc["2000":END]
    assert quotes.index.is_unique
    return quotes.loc[quotes.index.weekday < 5]


def cash(symbol):
    quotes = chart(symbol)
    quotes = quotes[quotes.close > 0]
    repeat = quotes.high.eq(quotes.low) & quotes.volume.fillna(0).eq(0) & quotes.close.diff().eq(0)
    return quotes.close[~repeat]


def index_from_csv(name, fmt, encoding="utf-8-sig"):
    table = pd.read_csv(RAW / name, encoding=encoding)
    table.columns = table.columns.str.lower()
    table.index = pd.to_datetime(table.iloc[:, 0], format=fmt, errors="coerce")
    table = table.loc[table.index.notna()].sort_index()
    assert table.index.is_unique
    return table.loc[:END]


def aligned(quotes, calendar, inception):
    v = quotes.where(quotes.gt(0)).loc[inception:].reindex(calendar)
    # Compare to the untouched original series, so a run of length k loses k-2 observations.
    return v.mask(v.eq(v.shift()) & v.eq(v.shift(2)))


def us_index():
    v = index_from_csv("VIX.csv", "%m/%d/%Y").close
    more = chart("^VIX").close
    return aligned(pd.concat([v, more[more.index > v.index[-1]]]), cash("^GSPC").index, "2003-09-22")


def japan_index(calendar):
    direct = index_from_csv("n225vi.csv", "%Y/%m/%d", "cp932").iloc[:, 1]
    book = load_workbook(RAW / "bis/x2409.xlsx", read_only=True, data_only=True)
    sheet = book["Overview_Graph\xa04"]
    early = {}
    for date, _, _, _, value in sheet.iter_rows(min_row=10, min_col=2, max_col=6, values_only=True):
        if date is not None and pd.Timestamp(date) < direct.index[0]:
            early[pd.Timestamp(date)] = value
    book.close()
    return aligned(pd.concat([pd.Series(early, dtype=float).sort_index(), direct]), calendar, "2010-11-19")


def hong_kong_index(calendar):
    q = chart("^HSIL")
    valid = (q.high > q.low) & (q.low > 0) & q.close.between(q.low, q.high) & q.open.between(q.low, q.high)
    return aligned(q.close[valid], calendar, "2011-02-21")


def korea_index(calendar):
    primary = index_from_csv("vkospi.csv", "%Y-%m-%d").close
    secondary = index_from_csv("vkospi_check.csv", "%Y%m%d")
    later = secondary.close[(secondary.src == "실측") & (secondary.index > primary.index[-1])]
    return aligned(pd.concat([primary, later]), calendar, "2010-01-04")


def returns(close):
    return (100 * np.log(close / close.shift())).where(
        close.index.to_series().diff() <= pd.Timedelta(days=14)
    )


def base(r, v):
    return v.notna() & r.rolling(H + 1).count().eq(H + 1)


def can_score(r, v):
    dates = r.index.to_series()
    endpoint = dates.shift(-H)
    stay = (dates >= TEST) | (endpoint < TEST)
    return base(r, v) & stay & r.rolling(H).count().shift(-H).eq(H)


def percentile(spread):
    ranks = pd.Series(np.nan, index=spread.index)
    sample = spread.dropna()
    dates = sample.index
    lower = dates - pd.DateOffset(years=3)
    starts = dates.searchsorted(lower)
    vals = sample.to_numpy()
    for i, begin in enumerate(starts):
        if i - begin < 540 or dates[0] > lower[i] + pd.Timedelta(days=7):
            continue
        past = vals[begin:i]
        mid = np.count_nonzero(past < vals[i]) + 0.5 * np.count_nonzero(past == vals[i])
        ranks.at[dates[i]] = mid / len(past)
    return ranks


def closure(metric, local_cash, local, us, direction):
    dates = local_cash.index
    # Select the preceding SPX session first, then look up its VIX. Never forward-fill VIX.
    positions = us.index.searchsorted(dates, side="left") - 1
    age = dates - us.index[positions]
    lag = pd.Series(us.to_numpy()[positions], index=dates).where(
        (positions >= 0) & (age <= pd.Timedelta(days=5))
    )
    spread = local - lag
    ranks = percentile(spread)
    in_tail = ranks.ge(0.9) if direction == 1 else ranks.le(0.1)
    crossed = in_tail & ranks.shift().notna() & ~in_tail.shift(fill_value=False)
    take = crossed & can_score(returns(local_cash), local) & spread.shift(-H).notna()
    asia = direction * (local - local.shift(-H))[take]
    usa = direction * (lag.shift(-H) - lag)[take]
    total = direction * (spread - spread.shift(-H))[take]
    np.testing.assert_allclose(total, asia + usa, atol=1e-10)
    return dict(
        metric=metric,
        value=total.mean(),
        count=len(total),
        local_contribution=asia.mean(),
        us_contribution=usa.mean(),
    )


def forward_variance(r):
    # The first window is r[1:22], i.e. one full session beyond the first quote through t + 21.
    windows = np.lib.stride_tricks.sliding_window_view(r.to_numpy()[1:], H)
    annual = 252 * np.mean(windows * windows, axis=1)
    return pd.Series(annual, index=r.index[:-H]).reindex(r.index)


def korea():
    exact = index_from_csv("K200.csv", "%Y-%m-%d")
    exact = exact[exact.close > 0]
    v = korea_index(exact.index)
    r = returns(exact.close)
    allowed = can_score(r, v)
    net = (v - np.sqrt(forward_variance(r)))[allowed & (r.index >= TEST)].dropna()
    yield dict(metric="vkospi_less_k200_forward_rv21_median_2019_on", value=net.median(), count=len(net))

    broad = cash("^KS11")
    bv = v.reindex(broad.index)
    br = returns(broad)
    up = bv.diff()[base(br, bv) & (br > 0)].dropna()
    yield dict(
        metric="broad_kospi_up_and_vkospi_up_given_cash_up",
        value=(up > 0).mean(),
        count=len(up),
        numerator=(up > 0).sum(),
    )

    ok = (exact.low > 0) & (exact.high > exact.low) & exact.open.between(exact.low, exact.high)
    valid_open = exact.open.where(ok)
    day = forward_variance(100 * np.log(exact.close / valid_open))
    night = forward_variance(100 * np.log(valid_open / exact.close.shift()))
    included = allowed & day.notna() & night.notna()
    crossing = ((day <= v * v) & (day + night > v * v))[included]
    yield dict(
        metric="k200_overnight_flips_21d_variance_above_vkospi_squared",
        value=crossing.mean(),
        count=len(crossing),
        numerator=crossing.sum(),
    )


def main():
    us = us_index()
    jp, hk = cash("^N225"), cash("^HSI")
    rows = [
        closure("nikkei_vi_less_lag_vix_upper_21d_closure", jp, japan_index(jp.index), us, 1),
        closure("vhsi_less_lag_vix_lower_21d_closure", hk, hong_kong_index(hk.index), us, -1),
        *korea(),
    ]
    out = pd.DataFrame(rows)
    out["count"] = out["count"].astype(float)
    assert len(out) == 5 and out.value.notna().all() and out["count"].gt(0).all()
    target = Path(__file__).resolve().with_name("verification.csv")
    out.to_csv(target, index=False, float_format="%.10f")
    print(target.read_text(), end="")


if __name__ == "__main__":
    main()
