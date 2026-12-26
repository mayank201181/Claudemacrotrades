"""Prepare daily non-currency markets from public observations. No outcome tests.

Run from the repo root with the Python environment documented in other_sources.md.
Adapted from research/c13/{prices,technical_prices}.py on main and the C23
draft's exchange_frame and rate_rows. Keep aligned OHLC and clean closes
distinct. No raw values leave C28_WORK.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from hashlib import sha256
from io import BytesIO
import json
from urllib.parse import quote

import numpy as np
import pandas as pd

from other_fetch import BARS, DAY, OUT, RECEIPTS, START, TICKERS, chart, get
from other_roll import FUTURES, OHLC, build
from other_yields import BBSIS, WT1010, current_bund, german_spot, with_cash
from analogs import markets, rates
from technicals.data import CLOCKS

GIT = "https://raw.githubusercontent.com/"
TOPIX = (GIT + "keroppa88/jpx_data/dbb605a351d2f0c5965d4e650b761ad4e0c00716/" +
         quote("data/TOPIX (東証株価指数).csv"))
TOPIX_CHECK = GIT + "bamtor1190/Serching-Technology/c7aa56e0b5e7342de7233cb880ad0805faa15c1a/csv/TOPIX.csv"
CSI = GIT + "YellowPancake/quant-autoresearch/4d8b42d377609c86b3071f72d9266c00e017ef50/data/csi300/"
CSI_EARLY = GIT + "sky910140/financial-agent-takehome/e071088057946de60ba1622dec8a69acce1481cd/data/market/csi300.csv"
GERMANY = GIT + "laurin-rodacker/yield-curve-fitting/45c6e7b8fefa41d8fad20bcb0e76235bd08199c9/data/bundesbank.csv"
RATES = "US2Y US5Y US10Y US30Y DE2Y DE10Y UK10Y JP10Y AU10Y".split()
EQUITY = "SPX NDX SOX RUT SX5E DAX FTSE N225 TOPIX KOSPI TAIEX HSI HSCEI CSI300 NIFTY STI ASX200 JCI BOVESPA".split()
SYMBOLS = RATES + EQUITY + list(FUTURES) + ["VIX"]
NY = "America/New_York"
# Conservative regular-session marks. Futures ranges include post-settlement
# action. Use completed electronic bars, not the earlier settlement time.
CLOCK_MAP = {s: CLOCKS[s] for s in EQUITY if s in CLOCKS}
CLOCK_MAP.update({k: (NY, 16, 0) for k in ("SPX", "NDX", "SOX", "RUT")})
CLOCK_MAP.update(JCI=("Asia/Jakarta", 16, 15), TOPIX=CLOCKS["N225"],
                 VIX=("America/Chicago", 15, 15))
CLOCK_MAP.update({k: (NY, 17, 0) for k in FUTURES})
for sym in RATES:
    zone, minute = rates.CLOSE[sym[:2]]
    CLOCK_MAP[sym] = (zone, *divmod(minute, 60))
for sym in ("US5Y", "US10Y", "US30Y"):
    CLOCK_MAP[sym] = (NY, 16, 0)


def clock(symbol, segment):
    if segment.startswith("US2Y_cash"):
        return NY, 17, 0
    if segment.startswith(("BBSSY", "BBSIS")):
        return "Europe/Berlin", 12, 0
    return CLOCK_MAP[symbol]


def stamp(zone, h, m):
    wall = f"{h:02d}:{m:02d}"
    def utc(day):
        return pd.Timestamp(day + " " + wall, tz=zone).tz_convert("UTC").strftime("%H:%M")
    return {"clock": wall + " " + zone, "utc_jan": utc("2026-01-15"), "utc_jul": utc("2026-07-15")}


def compare(checks, market, source, candidate, ref, *, bp=False, same_cut=True):
    """The clock test is on matched dates, never a zero-stitched return."""
    pair = pd.concat([candidate.rename("a"), ref.rename("b")], axis=1, join="inner").dropna().sort_index()
    if len(pair) < 60 or not pair.index.is_unique:
        raise ValueError("Insufficient common sessions")
    moves = pair.diff() if bp else np.log(pair).diff()
    moves = moves.loc[pair.index.to_series().diff().le(pd.Timedelta(days=10))]
    corr = [moves.a.corr(moves.b.shift(k)) for k in (-1, 0, 1)]
    if same_cut and not (corr[1] > max(.7, abs(corr[0]), abs(corr[2]))):
        raise ValueError(f"{market} calendar alignment issue with {source}")
    delta = (pair.a - pair.b) if bp else 1e4 * (pair.a / pair.b - 1)
    if bp and delta.abs().gt(100).any():
        raise ValueError("Check cash-yield units or tenor in " + market)
    checks.append(dict(market=market, comparison=source, first=pair.index.min().date(),
                       last=pair.index.max().date(), n=len(pair), n_deltas=len(moves),
                       ref_next=corr[0], same_day=corr[1], ref_prior=corr[2],
                       median_abs_gap_bp=delta.abs().median(), max_abs_gap_bp=delta.abs().max(),
                       units="yield bp" if bp else "relative bp",
                       use="date check" if same_cut else "different clocks, no splice"))


def clean(symbol, raw):
    """Flag unverifiable ranges without deleting an observed settlement."""
    x = raw.sort_index(kind="stable").loc[START:DAY].copy()
    if x.index.has_duplicates or x.index.hasnans or not x.index.equals(x.index.normalize()):
        raise ValueError(f"Invalid dates for {symbol}")
    x = x.loc[x.index.weekday < 5]
    x = x.loc[markets._FLOORS.get("NKY" if symbol == "N225" else symbol):]
    x = x.reindex(columns=OHLC + ["volume", "segment"]).replace([np.inf, -np.inf], np.nan)
    x = x.dropna(subset=["close"])
    if symbol not in RATES and symbol != "WTI":
        x = x.loc[x.close.gt(0)].copy()
    stale = x.high.eq(x.low) & x.close.eq(x.close.shift()) & x.volume.fillna(0).eq(0)
    x = x.loc[~stale].copy()
    valid = x.high.gt(x.low) & x.open.between(x.low, x.high) & x.close.between(x.low, x.high)
    upper = x.high - x[["open", "close"]].max(axis=1)
    lower = x[["open", "close"]].min(axis=1) - x.low
    wick = pd.concat([upper, lower], axis=1).max(axis=1)
    if symbol in RATES:
        valid &= wick.le(50.)  # yield bp
    elif symbol != "WTI":
        valid &= x.low.gt(0)
    if symbol in EQUITY:
        valid &= wick.le(.25 * x.close.abs())
    invalid = ~valid & (x.high.notna() | x.low.notna())
    x["bad_range"] = invalid.astype(int)
    x.loc[~valid, ["high", "low"]] = np.nan
    # A break in the archive must not become a one-day return.
    gaps = x.index.to_series().diff().gt(pd.Timedelta(days=14)).cumsum()
    if gaps.max() > 0:
        x["segment"] += "_" + gaps.astype(str)
    return x, int(stale.sum())


def topix(checks):
    x = pd.read_csv(BytesIO(get(TOPIX)), index_col="Date", parse_dates=True)
    x.columns = x.columns.str.lower()
    alt = pd.read_csv(BytesIO(get(TOPIX_CHECK)), index_col=0, parse_dates=[0], date_format="%Y.%m.%d")
    compare(checks, "TOPIX", "JPX archive vs second TOPIX close archive", x.close, alt.iloc[:, 0])
    return (x[OHLC].assign(segment="TOPIX_cash"), [TOPIX, TOPIX_CHECK],
            "keroppa88 TOPIX index archive. Last print 15 Sep 2026. No ETF.")


def csi_hours(hours):
    """C13 technical_prices._local_day grid. Cash auction may be missing."""
    grid = 570 + 60 * np.arange(6)
    minutes = hours.index.hour * 60 + hours.index.minute
    h = hours.loc[np.isin(minutes, grid)].dropna(subset=OHLC)
    if not h.index.is_unique:
        raise ValueError("Duplicate hourly observation")
    group = h.groupby(h.index.normalize())
    day = group.agg(dict(open="first", high="max", low="min", close="last"))
    return day.loc[group.size().eq(6)]


def csi300(checks):
    early = pd.read_csv(BytesIO(get(CSI_EARLY)), index_col="date", parse_dates=True)[["close"]]
    doc = json.loads(get(CSI + "manifest.json"))
    raw = get(CSI + "prices.csv")
    if sha256(raw).hexdigest() != doc["sha256"]:
        raise ValueError("CSI data mismatch")
    daily = pd.read_csv(BytesIO(raw), index_col="date", parse_dates=True)
    if not (set(daily.index_id) == {"INDEX.SH.000300"} and set(daily.data_quality) == {"ok"}
            and len(daily) == doc["rows"]):
        raise ValueError("Unexpected CSI identity or quality")
    compare(checks, "CSI300", "BaoStock vs Tencent daily", daily.close, early.close)
    hours, m, url = chart(TICKERS["CSI300"], hourly=True)
    if m["exchangeTimezoneName"] != "Asia/Shanghai" or m["instrumentType"] != "INDEX":
        raise ValueError("CSI clock")
    hour_day = csi_hours(hours)
    compare(checks, "CSI300", "Yahoo six slots vs BaoStock daily", hour_day.close, daily.close)
    # Single daily snapshot is not a historical feed. The supplemental
    # intraday bars remain one separate proxy segment, even at its last date.
    parts = [early[early.index < daily.index.min()].assign(segment="CSI_Tencent"),
             daily[OHLC].assign(segment="CSI_BaoStock"),
             hour_day[hour_day.index > daily.index.max()].assign(segment="CSI_1h_proxy")]
    return (pd.concat(parts, verify_integrity=True), [CSI_EARLY, CSI + "manifest.json", CSI + "prices.csv", url],
            "Tencent close, BaoStock daily OHLC, Yahoo complete six-slot hourly proxy after 11 Sep 2026. "
            "Last slot can miss closing auction. No ETF.")


def official(reader):
    ids = []
    def fetch(url):
        ids.append(url)
        return BytesIO(get(url))
    return reader(fetch, DAY.date()), ids


def germany():
    x = pd.read_csv(BytesIO(get(GERMANY)), sep=";", decimal=",", na_values=".",
                    skiprows=[1, 2, 3, 4], index_col=0, skipfooter=1, engine="python")
    x.index = pd.to_datetime(x.index, format="%d.%m.%y")
    return {n: (100 * x[f"BBSIS.D.I.ZST.ZI.EUR.S1311.B.A604.R{n:02d}XX.R.A.A._Z._Z.A"]).round(7)
            for n in (2, 10)}


def rates_books(checks):
    us, urls = official(rates._us)
    q, refs = with_cash("US2Y", (us[2] * 100).round(7), "Treasury", checks, compare)
    yield "US2Y", q, urls + refs, (
        "Treasury par, separate archived 2Y benchmark quotes on Treasury dates from first genuine "
        "range through 30 May 2024, then Treasury par. Vendor cut unverified.")
    for n in (5, 10, 30):
        k = f"US{n}Y"
        q, m, url = chart(TICKERS[k])
        if m["instrumentType"] != "INDEX" or m["exchangeTimezoneName"] != "America/Chicago":
            raise ValueError("Expected Cboe yield index")
        q[OHLC] = (q[OHLC] * 100).round(4)
        compare(checks, k, f"{TICKERS[k]} vs Treasury par", q.close, us[n] * 100, bp=True)
        note = f"Yahoo {TICKERS[k]} Cboe Treasury benchmark yield. Treasury par only checks the clock."
        if n == 30:
            note += " Long-bond index continued through 2002–06 CMT issuance gap."
        yield k, q.assign(segment="Cboe_" + TICKERS[k][1:]), urls + [url], note
    de = german_spot(germany(), checks, compare)
    yield "DE2Y", de[2].to_frame("close").assign(segment="BBSIS"), [GERMANY, BBSIS], (
        "Bundesbank listed sovereign Svensson 2Y spot, archived 25 Nov 2026, daily points only.")
    q, refs = with_cash("DE10Y", de[10], "BundBid", checks, compare)
    yield "DE10Y", current_bund(q, de[10], checks, compare), [GERMANY, BBSIS, WT1010] + refs, (
        "German 10Y benchmark bid on Bundesbank dates, separate cash OHLC and near-noon Bundesbank "
        "WT1010 fixing segments. BBSIS used only for dates and checks. Vendor cut unverified.")
    for k, reader, tenor, name, desc in [
        ("JP10Y", rates._jp, 10, "MoF", "Japan MoF JGB constant maturity, next business day."),
        ("AU10Y", rates._au, 10, "RBA", "RBA F2 FCMYGBAG10D, weekly release."),
        ("UK10Y", rates._uk, "par", "BoE", "Bank of England fitted spot to par, six-month coupon. "
         "Missing first discount node uses 1Y. Next business day or later during year-end pause."),
    ]:
        curve, ids = official(reader)
        q, refs = with_cash(k, (curve[tenor] * 100).round(7), name, checks, compare)
        yield k, q, ids + refs, desc + " Separate cash OHLC segment, vendor cut unverified."


def exchange(symbol, checks):
    if symbol == "TOPIX":
        return topix(checks)
    if symbol == "CSI300":
        return csi300(checks)
    q, meta, url = chart(TICKERS[symbol])
    kind = "FUTURE" if symbol in FUTURES else "INDEX"
    if len(q) < 252 or meta["instrumentType"] != kind:
        raise ValueError(f"Short or misidentified tape {symbol}")
    if kind == "FUTURE" and meta["exchangeTimezoneName"] != NY:
        raise ValueError(f"Incorrect futures clock {symbol}")
    name = meta.get("longName") or meta.get("shortName", "")
    note = f"Yahoo {TICKERS[symbol]} {name}."
    if kind == "FUTURE":
        note = f"Yahoo {TICKERS[symbol]}, additive front splice. See other_rolls.csv."
    if symbol == "DAX":
        note += " Performance index."
    if symbol == "ASX200":
        note += " Start at index launch per main Analogs."
    if symbol == "VIX":
        note += " Early reconstructed history. Index level, not a tradable future."
    return q.assign(segment="Yahoo"), [url], note


def vendor(symbol, segment):
    """Name the observation source, distinct from reference calendars and checks."""
    names = {
        "US2Y_cash": "BennyAng48 US 2Y cash",
        "Treasury": "US Treasury par",
        "BBSIS": "Bundesbank Svensson via laurin-rodacker and MikeMclaughlin",
        "BBSSY": "Bundesbank current Bund via Charleslez114",
        "BundBid": "German benchmark bid via cz-aron",
        "DE10Y_cash_2": "German cash via vatsaladagar",
        "DE10Y_cash_4": "German cash via conquerv0 and ignatiusarviant",
        "MoF": "Japan MoF JGB constant maturity",
        "RBA": "RBA F2",
        "BoE": "BoE nominal curve implied par",
        "CSI_Tencent": "Tencent via sky910140",
        "CSI_BaoStock": "BaoStock via YellowPancake",
        "CSI_1h_proxy": "Yahoo hourly 000300.SS",
        "TOPIX_cash": "TOPIX via keroppa88",
    }
    for label, name in names.items():
        if segment.startswith(label):
            return name
    if symbol in ("JP10Y", "AU10Y", "UK10Y") and segment.startswith(symbol + "_cash"):
        return "Cash benchmark via conquerv0"
    if segment.startswith(("Cboe_", "Yahoo")):
        return "Yahoo " + TICKERS[symbol]
    raise ValueError(f"Missing source for {symbol} {segment}")


def check_candles(x):
    """Verify all complete bars after adjustment, including after disk round-trip."""
    if (x.empty or not x.index.is_monotonic_increasing or not x.index.is_unique
            or x.index.hasnans or (x.index.weekday > 4).any() or x.index.max() > DAY
            or x.index.min() < START or x.segment.isna().any()
            or x.segment.ne(x.segment.shift()).sum() != x.segment.nunique()
            or not np.isfinite(x[["close", "front"]]).all().all()):
        raise ValueError("Incomplete market or ambiguous segment")
    if x.high.isna().ne(x.low.isna()).any():
        raise ValueError("Unpaired range")
    ok = (np.isfinite(x[OHLC]).all(axis=1) & x.high.gt(x.low)
          & x.close.between(x.low, x.high) & x.open.between(x.low, x.high))
    if ok.ne(x.high.notna()).any():
        raise ValueError("Invalid adjusted OHLC")
    return ok


def duration(g, before):
    """Describe missing ranges and data holes without inferring exchange holidays."""
    ix = g.index
    days = ix.to_series().diff().dt.days
    good = g.high.notna()
    splits = (days.gt(7) | good.ne(good.shift())).cumsum()
    run = good.groupby(splits).transform("size")
    return dict(
        calendar_days=(ix[-1] - ix[0]).days + 1,
        days_from_previous_segment="" if before is None else (ix[0] - before).days,
        max_calendar_step=int(days.fillna(0).max()), steps_over_7d=int(days.gt(7).sum()),
        missing_ranges=int((~good).sum()),
        longest_ohlc_run=int(run.where(good, 0).max()),
        longest_missing_run=int(run.where(~good, 0).max()))


def write_market(symbol, source, bars, ledger, inventory, refs, terms):
    frame, urls, note = source
    x, stale = clean(symbol, frame)
    if symbol in FUTURES:
        x, links = build(symbol, x, urls, terms)
        ledger.extend(links)
    else:
        x["front"] = x.close
    ok = check_candles(x)
    by_segment = {s: stamp(*clock(symbol, s)) for s in x.segment.unique()}
    x["clock"] = x.segment.map({s: at["clock"] for s, at in by_segment.items()})
    bars.mkdir(parents=True, exist_ok=True)
    path = bars / f"{symbol}.csv"
    cols = OHLC + ["segment", "clock", "front"]
    temp = path.with_suffix(".tmp")
    x[cols].to_csv(temp, index_label="date", date_format="%Y-%m-%d", float_format="%.14g")
    check = pd.read_csv(temp, index_col="date", parse_dates=["date"], float_precision="round_trip")
    if not ok.equals(check_candles(check)):
        raise ValueError(f"{symbol} OHLC changed on export")
    pd.testing.assert_frame_equal(x[cols], check, check_names=False, check_dtype=False,
                                  rtol=1.e-12, atol=1.e-12, check_freq=False)
    digest = sha256(temp.read_bytes()).hexdigest()
    temp.replace(path)
    for url in urls:
        refs[url].add(symbol)
    previous = None
    for k, g in x.groupby("segment", sort=False):
        inventory.append(dict(
            market=symbol, segment=k, first=g.index.min().date(), last=g.index.max().date(),
            n=len(g), ohlc=int(g.high.notna().sum()), rejected_ranges=int(g.bad_range.sum()),
            removed_stale_market=stale, **by_segment[k], unit="bp" if symbol in RATES else "native",
            latest_market_lag_days_vs_Dec25=(DAY - x.index.max()).days,
            vendor=vendor(symbol, k), **duration(g, previous), source=note, tape_sha256=digest))
        previous = g.index[-1]
    print(symbol, x.index.min().date(), x.index.max().date(), len(x), int(ok.sum()), flush=True)


def generate(target=OUT):
    checks, inventory, ledger, refs, terms = [], [], [], defaultdict(set), []
    for key, *source in rates_books(checks):
        write_market(key, source, BARS, ledger, inventory, refs, terms)
    for key in EQUITY + list(FUTURES) + ["VIX"]:
        write_market(key, exchange(key, checks), BARS, ledger, inventory, refs, terms)
    panel = pd.DataFrame(inventory)
    if set(panel.market) != set(SYMBOLS):
        raise ValueError("Incomplete market list")
    captures = [dict(markets=" ".join(sorted(names)), **RECEIPTS[url]) for url, names in sorted(refs.items())]
    for label, data in [("markets", panel.sort_values(["utc_jan", "market", "first"])),
                        ("rolls", pd.DataFrame(ledger)), ("checks", pd.DataFrame(checks)),
                        ("terms", pd.DataFrame(terms)),
                        ("captures", pd.DataFrame(captures))]:
        filename = "other_" + label + ".csv"
        buf = data.to_csv(index=False, float_format="%.8g", lineterminator="\n").encode()
        if target:
            (target / filename).write_bytes(buf)
        else:
            # Re-fetching identical bytes at a later time legitimately changes the
            # retrieval timestamp. Every other field must be identical.
            prior = pd.read_csv(OUT / filename)
            again = pd.read_csv(BytesIO(buf))
            pd.testing.assert_frame_equal(prior.drop(columns=["retrieved_utc"], errors="ignore"),
                                          again.drop(columns=["retrieved_utc"], errors="ignore"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="compare regenerated receipts without changing tracked files")
    args = parser.parse_args()
    generate(None if args.verify else OUT)
