"""Daily Brent first three contracts and roll dates. No raw curves in the checkout."""
from hashlib import file_digest, sha256
import json
from pathlib import Path
import time
from urllib.parse import urlsplit

import numpy as np
import pandas as pd
import requests

from common import price
from sources import CACHE, CODE, END, NY, WORK

ROOT = WORK / "t05"
ALLOW = {"raw.githubusercontent.com", "query1.finance.yahoo.com"}
TENORS = ["CO1", "CO2", "CO3"]
LETTERS = "FGHJKMNQUVXZ"
LATE = pd.Timestamp("2026-09-09")


def inputs():
    ROOT.mkdir(parents=True, exist_ok=True)
    for r in pd.read_csv(CODE / "t05_sources.csv").itertuples():
        url = urlsplit(r.url)
        assert url.scheme == "https" and url.hostname in ALLOW and Path(r.file).name == r.file
        f = ROOT / r.file
        if not f.exists():
            res = requests.get(r.url, timeout=120, allow_redirects=False,
                               headers={"User-Agent": "D08-public-research/1.0"})
            res.raise_for_status()
            assert res.status_code == 200
            f.write_bytes(res.content)
            if url.hostname == "query1.finance.yahoo.com":
                time.sleep(3)
        with f.open("rb") as stream:
            actual = file_digest(stream, "sha256").hexdigest()
        if actual != r.sha256:
            # Live metadata changes. Check the selected panel instead.
            assert url.hostname == "query1.finance.yahoo.com", r.file
            print(f"{r.file} has changed. Checking dated values.")


def ym(code):
    return pd.to_datetime(code.astype(str).str[:6], format="%Y%m").dt.to_period("M")


def early():
    # D05/D07 use these observed replacement contracts in the two gaps.
    p = pd.read_csv(CACHE / "BRENT_W.csv", parse_dates=[0], index_col=0)
    p = p[(p.index.hour == 23) & (p.index.weekday < 5)].loc[:"2004"].copy()
    p.index = p.index.normalize()
    assert (ym(p.CARRY_CONTRACT) + 1 == ym(p.PRICE_CONTRACT)).all()
    assert (ym(p.PRICE_CONTRACT) + 1 == ym(p.FORWARD_CONTRACT)).all()
    r = p[["CARRY", "PRICE", "FORWARD"]].copy()
    r.columns = TENORS
    r["front"] = ym(p.CARRY_CONTRACT)
    for start, end in [("2002-12-17", "2002-12-27"), ("2003-08-15", "2003-08-18")]:
        r.loc[start:end, ["CO1", "CO2"]] = p.loc[start:end, ["PRICE", "FORWARD"]].values
        r.loc[start:end, "CO3"] = np.nan
        r.loc[start:end, "front"] = ym(p.loc[start:end, "PRICE_CONTRACT"])
    other = pd.read_csv(ROOT / "early.csv", parse_dates=[0], index_col=0,
                        date_format="%m/%d/%Y").sort_index().Price
    gap = (r.CO1 - other).abs().round(2).dropna()
    shocks = r.index[(r.CO1 - r.CO2).round(2) > 2]
    assert gap.loc[shocks].max() == .06 and gap.loc["1990-10-15"] == .06
    audit = {"early_check": len(gap), "early_match": int(gap.le(.01).sum()),
             "early_events": len(shocks), "early_equal": int(gap.loc[shocks].eq(0).sum())}
    r["source"] = "BRENT_W"
    return r, audit


def listed():
    """Dated delivery sequence and inclusive last trade from the 2026 CO strip."""
    x = pd.read_csv(ROOT / "strip.csv", parse_dates=["query_date", "fut_last_trade_dt()"])
    spec = x[["fut_last_trade_dt()", "FUT_MONTH_YR"]].drop_duplicates()
    spec = spec.set_index("fut_last_trade_dt()").sort_index()
    contracts = pd.to_datetime(spec.FUT_MONTH_YR, format="%b %y").dt.to_period("M")
    assert contracts.index.is_unique and contracts.astype(int).diff().dropna().eq(1).all()
    tape = x.pivot(index="query_date", columns="fut_last_trade_dt()",
                   values="px_last(dates=#dt)").round(2)
    assert tape.columns.equals(contracts.index)
    return contracts, tape


def generic(contracts, tape):
    """CO1–CO3 through 8 September 2026, paired with a declared roll convention."""
    x = pd.read_csv(ROOT / "aaryan-gandhi_Brent(CO).csv", usecols=[0, 1, 2, 3],
                    parse_dates=[0], date_format="%d/%m/%Y", index_col=0).dropna(how="all")
    assert x.index.is_unique and x.index.is_monotonic_increasing
    assert x.columns.tolist() == TENORS and x.notna().all().all()
    # Reject identical triplets when a long weekend or unexpected repeat could be stale.
    repeats = x.diff().abs().max(axis=1).eq(0)
    assert x.index[repeats].strftime("%F").tolist() == ["2014-09-26", "2023-01-02"]
    compare = pd.read_json(ROOT / "jorge_raw.json").set_index("Date")[TENORS]
    delta = (x - compare).dropna().round(2)
    assert delta.loc[:"2026-04-29"].eq(0).all().all()
    disputed = delta.index[delta.ne(0).any(axis=1)]
    assert disputed.strftime("%F").tolist() == ["2026-04-30", "2026-05-05", "2026-05-07", "2026-05-08"]
    # Do not use discrepant secondary archive rows to extend the primary series.
    audit = {"generic_check": len(delta.loc[:"2026-04-29"]),
             "generic_late": int(delta.ne(0).any(axis=1).sum())}
    x = x.loc[~repeats].copy()
    # These are roll proxies, not a claim of exact pre-2026 exchange expiry times.
    rolls = pd.read_csv(ROOT / "BRENT_W_rolls.csv", parse_dates=[0],
                        index_col=0).loc["2005":"2023-06"]
    last = list(rolls.index.normalize())
    assert len(last) == 222 and rolls.index.to_period("M").is_unique
    # Two transitions in January 2016. The carry column for March 2016
    # disappears after January 29. No trigger falls in 2016.
    arc = pd.read_csv(CACHE / "BRENT_W.csv", parse_dates=[0], index_col=0)
    march = arc[(arc.CARRY_CONTRACT == 20160300) & (arc.index.hour == 23) & arc.CARRY.notna()]
    last.append(march.index.max().normalize())
    assert last[-1] == pd.Timestamp("2016-01-29")
    last.sort()
    # Month-end approximation for the short gap. In December use the penultimate mark.
    for month, block in x.loc["2023-07":"2025"].groupby(lambda t: t.to_period("M")):
        last.append(block.index[-2 if month.month == 12 else -1])
    last = pd.DatetimeIndex(last)
    assert last.isin(x.index).all()
    legacy = pd.Series(pd.period_range("2005-02", "2026-02", freq="M"), index=last)
    full = pd.concat([legacy, contracts])
    assert full.index.is_monotonic_increasing and full.astype(int).diff().dropna().eq(1).all()
    x["front"] = full.iloc[full.index.searchsorted(x.index)].array
    x["source"] = "CO1–3"
    # Verify all overlapping dated ICE outrights to the cent under our roll clock.
    dates = tape.dropna(how="all").index.intersection(x.index)
    assert disputed.isin(dates).all()
    cells = np.array([tape.loc[d].iloc[tape.columns.searchsorted(d):][:3].values for d in dates])
    assert np.allclose(cells, x.loc[dates, TENORS].values, atol=1e-6, rtol=0)
    audit["dated_check"] = len(dates)
    return x, audit


def sym(month):
    return f"BZ{LETTERS[month.month-1]}{month.year%100:02d}.NYM"


def named(contract):
    s = sym(contract)
    records = []
    for suffix in ["2022-01-01", "prev"]:
        info, = json.loads((ROOT / f"{s}_{suffix}.json").read_text())["chart"]["result"]
        m = info["meta"]
        assert (m["symbol"], m["exchangeName"], m["dataGranularity"]) == (s, "NYM", "1d")
        records.append(info)
    data, prev = records
    ts = pd.to_datetime(data["timestamp"], unit="s", utc=True).tz_convert(NY).tz_localize(None)
    y = pd.Series(data["indicators"]["quote"][0]["close"], index=ts.normalize()).dropna()
    # A new-session mark can be appended under the previous NY calendar date.
    y = y[(y.index >= LATE) & (y.index < END)].round(2)
    assert y.index.is_unique
    y.loc[END] = round(prev["meta"]["chartPreviousClose"], 2)
    return y


def recent(contracts, x):
    """Use named NYMEX Last Day contracts, with generic front only for expired gaps."""
    series = {}
    for d in ["2026-09-30", "2026-10-30", "2026-11-30"]:
        hist = json.loads((ROOT / f"axel_{d}.json").read_text())
        asof = pd.Timestamp(hist["updated"][:10])
        assert asof <= pd.Timestamp(d)
        for contract in hist["contractHistory"]["Brent Crude Oil (BZ)"]:
            key = contract["symbol"]
            if key not in ("BZX26.NYM", "BZZ26.NYM", "BZF27.NYM"):
                continue
            values = pd.Series(contract["close"], index=pd.to_datetime(contract["dates"]))
            values = values[(values.index >= "2026-08-31") & (values.index < asof)].round(2)
            if key in series:
                assert (series[key] - values).dropna().eq(0).all()
            series[key] = values
    for m in pd.period_range("2027-02", "2027-04", freq="M"):
        series[sym(m)] = named(m)
    generic_px = price("Brent").round(2)
    frame = pd.DataFrame(index=generic_px.loc[LATE:END].index)
    frame["front"] = contracts.iloc[contracts.index.searchsorted(frame.index)].array
    for j, key in enumerate(TENORS):
        frame[key] = [series[sym(m+j)].get(d, np.nan) for d, m in frame.front.items()]
    missing = frame.CO1.isna()
    assert frame.index[missing].strftime("%F").tolist() == [
        "2026-09-30", "2026-10-30", "2026-11-27", "2026-11-30"]
    frame["source"] = np.where(missing, "BZ=F / named BZ", "named BZ")
    frame.loc[missing, "CO1"] = generic_px
    assert frame[TENORS].notna().all().all()
    assert (frame.CO1 - generic_px).loc[:END-pd.Timedelta(days=1)].dropna().eq(0).all()
    assert frame.at[END, "CO2"] == generic_px.loc[END] != frame.at[END, "CO1"]
    join = x.loc["2026-08-31":"2026-09-08"]
    checked = 0
    for d, row in join.iterrows():
        for j, key in enumerate(TENORS):
            v = series[sym(row.front + j)].get(d)
            if v is not None:
                assert v == row[key]
                checked += 1
    assert checked >= 15
    audit = {"seam_check": checked, "recent": len(frame), "generic_fallback": int(missing.sum())}
    return frame, series, audit


def panel():
    inputs()
    base, audit = early()
    contracts, tape = listed()
    history, extra = generic(contracts, tape)
    extension, fixed, ending = recent(contracts, history)
    audit.update(extra | ending)
    raw = pd.concat([base, history, extension])
    raw.index.name = "date"
    assert raw.index.is_monotonic_increasing and raw.index.is_unique
    assert raw.index[-1] == END and (raw.index.weekday < 5).all()
    assert raw[["CO1", "CO2"]].gt(0).all().all()
    assert raw.front.astype(int).diff().dropna().isin([0, 1]).all()
    raw["switch"] = raw.front.ne(raw.front.shift(-1)) & (raw.index < END)
    assert raw.loc[raw.switch, TENORS].notna().all().all()
    raw["last_trade"] = raw.index.to_series().where(raw.switch).bfill()
    raw["last_trade"] = raw.last_trade.fillna(contracts[contracts == raw.front.iloc[-1]].index[0])
    # One generic horizon crosses at most two rolls. Use exact cents for thresholds.
    raw[TENORS] = raw[TENORS].round(2)
    raw["spread"] = (raw.CO1 - raw.CO2).round(2)
    raw["spread23"] = (raw.CO2 - raw.CO3).round(2)
    raw["above"] = raw.spread.gt(2)
    for i, gap in [(1, "spread"), (2, "spread23")]:
        leg = raw[f"CO{i}"]
        roll = raw[gap].where(raw.switch, 0)
        raw[f"credit{i}"] = roll.shift(1, fill_value=0).cumsum().round(2)
        same = raw[f"CO{i+1}"].where(raw.switch, leg).shift()
        assert np.allclose((leg + raw[f"credit{i}"]).diff().dropna(), (leg-same).dropna())
    fingerprint = sha256(raw[TENORS + ["front", "source", "switch"]].to_csv(
        float_format="%.2f", date_format="%Y-%m-%d").encode()).hexdigest()
    assert fingerprint == "ed82f8165f28f3803dbfc3847d2e25375c2dbc85f535d02671504b4994105edf"
    audit["sha256"] = fingerprint
    return raw, fixed, audit


if __name__ == "__main__":
    prices, symbols, checks = panel()
    print(checks)
    print(prices[prices.above].groupby(lambda x: x.year).size())
