"""Causal links for the non-FX controls. One ledger row per actual splice.

Adapt C23 sources._expiry_days / adjusted (b4c4555), main analogs.markets
EIA readers, C05 replication.futures_rolls dated contracts and C20's
pysystemtrade archive. All prices stay in the external work directory.
"""
from __future__ import annotations

from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import exchange_calendars as xc
import numpy as np
import pandas as pd

from other_fetch import DAY, START, WORK, chart, get
from analogs import markets

FUTURES = ("BRENT", "WTI", "NATGAS", "TTF", "SILVER", "COPPER")
OHLC = ["open", "high", "low", "close"]
# These were the specific contract months available to verify the seam at
# capture. Do not infer roll dates from the front's name, volume or returns.
DATED = {
    "BRENT": {"2027-02": "BZG27.NYM"},
    "WTI": {"2027-02": "CLG27.NYM"},
    "NATGAS": {"2027-01": "NGF27.NYM"},
    "TTF": {"2027-01": "TTFF27.NYM"},
    "SILVER": {"2025-12": "SIZ25.CMX", "2026-12": "SIZ26.CMX"},
    "COPPER": {"2025-12": "HGZ25.CMX", "2026-12": "HGZ26.CMX"},
}
NEXT = {
    "BRENT": {"2027-03": "BZH27.NYM"},
    "WTI": {"2027-03": "CLH27.NYM"},
    "NATGAS": {"2027-02": "NGG27.NYM"},
    "TTF": {"2027-02": "TTFG27.NYM"},
    "SILVER": {"2027-01": "SIF27.CMX"},
    "COPPER": {"2027-01": "HGF27.CMX"},
}
PIN = "bbf5cf823e16be1cca27493a94099eb8cf33f6e7"
HISTORY = "https://raw.githubusercontent.com/pst-group/pysystemtrade/" + PIN + "/data/futures/"
SPREADS = {"BRENT": "BRENT_W", "SILVER": "SILVER", "COPPER": "COPPER"}
TOL = {"WTI": .0051, "NATGAS": .00051, "BRENT": .0051, "SILVER": .00051, "COPPER": .00026}


@lru_cache(maxsize=1)
def business_days():
    # The proxy holiday set is public, rule-based and independent of prices.
    cal = xc.get_calendar("XNYS")
    closed = cal.regular_holidays.holidays("1999-01-01", "2027-12-31")
    return np.busdaycalendar(holidays=closed.to_numpy("datetime64[D]"))


def previous(day, n=1):
    return pd.Timestamp(np.busday_offset(
        np.datetime64(day, "D"), -n, roll="forward", busdaycal=business_days()))


def schedule(symbol, index):
    """Yield last day of the old leg and incoming delivery month."""
    if symbol not in FUTURES:
        raise ValueError(symbol)
    months = pd.period_range(index[0], index[-1], freq="M")
    if symbol in ("WTI", "NATGAS"):
        for m, cut in zip(months, markets._rolls(symbol, index), strict=True):
            yield cut, m + 2
        return
    for m in months:
        first = (m + 1).start_time
        if symbol == "BRENT":
            # February 2016 expired under the old rule in mid-January.
            # March 2016 expired in late January. Both links belong in 2016-01.
            if m <= pd.Period("2016-01"):
                anchor = first - pd.Timedelta(days=15)
                cutoff = previous(previous(anchor + pd.Timedelta(days=1)))
                yield cutoff, m + 2
            if m >= pd.Period("2016-01"):
                cutoff = previous(first)
                if m.month == 12:
                    cutoff = previous(cutoff)
                yield cutoff, m + 3
        elif symbol == "TTF":
            yield previous(first, 2), m + 2
        else:
            yield previous(first, 3), m + 1


def eia(symbol, urls):
    """Official daily simultaneous F1 and F2 settlements."""
    class EIA:
        def get(self, key, url):
            urls.append(url)
            return get(url), url
    curve = markets._curve(EIA(), symbol).loc[START:DAY]
    return curve.dropna()


def carver(symbol, urls):
    """Only simultaneous, month-identified marks, never a stitched return."""
    name = SPREADS[symbol]
    url = HISTORY + "multiple_prices_csv/" + name + ".csv"
    urls.append(url)
    legs = pd.read_csv(BytesIO(get(url)), index_col="DATETIME", parse_dates=True)
    legs = legs.loc[legs.index - legs.index.normalize() == pd.Timedelta(hours=23)].copy()  # daily markers only
    legs.index = legs.index.normalize()
    if not legs.index.is_unique:
        raise ValueError("Duplicate daily marker")
    return legs.loc[START:DAY]


def archive_link(symbol, pair, when, incoming, old):
    """A linked term spread must reference the correct months at the same cut."""
    if pair is None or when not in pair.index:
        return None
    row = pair.loc[when]
    if symbol in ("WTI", "NATGAS"):
        a, b, method = row.f1, row.f2, "EIA F1/F2"
    else:
        # Require two actual dated prices, including the outgoing benchmark.
        # BRENT_W is a same-settlement ICE proxy, not a NYMEX spread quote.
        legs = {int(row[k + "_CONTRACT"]): row[k] for k in ("CARRY", "PRICE", "FORWARD")
                if pd.notna(row[k + "_CONTRACT"]) and pd.notna(row[k])}
        a = legs.get(int((incoming - 1).strftime("%Y%m00")))
        b = legs.get(int(incoming.strftime("%Y%m00")))
        method = SPREADS[symbol] + " calendar spread"
    if a is None or b is None or not np.isfinite([a, b]).all() or abs(a - old) > TOL[symbol]:
        return None
    return b - a, method


def dated_legs(symbol, urls):
    out = {}
    for month, name in (DATED[symbol] | NEXT[symbol]).items():
        leg, meta, url = chart(name)
        if meta["instrumentType"] != "FUTURE" or meta["exchangeTimezoneName"] != "America/New_York":
            raise ValueError("Invalid dated future")
        urls.append(url)
        out[month] = leg
    return out


def splice(symbol, frame, pair=None, dated=None):
    """Absolute differences on a forward-linked path. Zero future adjustments.

    Scheduled links use only data available by the first incoming bar. The
    subsequent candle agreement diagnostic never chooses the date or spread.
    """
    x = frame.copy()
    x["front"] = x.close
    links = pd.Series(0., index=x.index)
    ledger = []
    for cutoff, month in schedule(symbol, x.index):
        i = x.index.searchsorted(cutoff, side="right")
        if i == 0 or i == len(x):
            continue
        prior, incoming = x.index[i - 1], x.index[i]
        old = x.close.iat[i - 1]
        leg = (dated or {}).get(str(month))
        candidate = None
        if prior == cutoff:
            candidate = archive_link(symbol, pair, prior, month, old)
            if leg is not None and prior in leg.index and np.isfinite(leg.at[prior, "close"]):
                candidate = (leg.at[prior, "close"] - old, "Yahoo dated " + DATED[symbol][str(month)])
        if candidate is None:
            if not np.isfinite(x.open.iat[i]) or x.open.iat[i] == 0:
                raise ValueError(f"Missing incoming open at {incoming} for {symbol}")
            candidate = x.open.iat[i] - old, "opening gap"
        amount, method = candidate
        links.iat[i] = amount
        check_n = ""
        if leg is not None:
            probe = x[OHLC].iloc[i:i + 3]
            check_n = int(probe.eq(leg[OHLC].reindex(probe.index)).all(axis=1).sum())
            if check_n != len(probe):
                raise ValueError(f"Inspect dated contract mismatch {symbol} {month}")
        ledger.append(dict(
            market=symbol, scheduled_last=cutoff.date(), outgoing=prior.date(),
            incoming=incoming.date(), delivery=str(month), link=method,
            incoming_ohlc_matches_of_3=check_n,
            actual_prior_before_schedule=int(prior < cutoff),
            abs_link_above_1pct=int(abs(amount) > .01 * abs(old)),
            entire_close_move_removed=int(abs((x.close.iat[i] - old) - amount) < 1e-9 and abs(amount) > 1e-9),
            missing_range=int(pd.isna(x.high.iat[i]))))
    if len({row["incoming"] for row in ledger}) != len(ledger):
        raise ValueError("Ambiguous calendar splice")
    x[OHLC] = x[OHLC].sub(links.cumsum(), axis="index")
    np.testing.assert_allclose(x.close.diff().iloc[1:], (x.front.diff() - links).iloc[1:],
                               atol=1e-8, rtol=0)
    return x, ledger


def delivery_months(symbol, ix):
    """Scheduled delivery, including both sides of the Jan 2016 Brent change."""
    cuts, following = zip(*schedule(symbol, ix))
    labels = pd.PeriodIndex([following[0] - 1, *following])
    return labels[pd.DatetimeIndex(cuts).searchsorted(ix, side="left")]


def term_history(symbol, frame, pair, dated):
    """Two contemporaneous dated quotes only. No carry forward or interpolation."""
    months = delivery_months(symbol, frame.index)
    parts = []
    if symbol in ("WTI", "NATGAS"):
        q = pair.rename(columns={"f1": "front", "f2": "second"}).dropna()
        parts.append(q.assign(source="EIA F1/F2"))
    elif symbol in SPREADS:
        raw = pair.reindex(frame.index)
        out = pd.DataFrame(index=frame.index)
        for col, offset in (("front", 0), ("second", 1)):
            delivery = (months + offset).strftime("%Y%m00").astype(int)
            aligned = pd.DataFrame({
                leg: raw[leg].where(raw[leg + "_CONTRACT"].eq(delivery))
                for leg in ("CARRY", "PRICE", "FORWARD")}, index=frame.index)
            out[col] = aligned.max(axis=1).where(aligned.count(axis=1).eq(1))
        q = out.loc[(out.front - frame.close).abs().le(TOL[symbol])].dropna()
        parts.append(q.assign(source=SPREADS[symbol] + " matched months"))
    for key, leg in dated.items():
        ix = frame.index[(months + 1) == pd.Period(key)]
        second = leg.close.reindex(ix)
        q = pd.DataFrame({"front": frame.close.reindex(ix), "second": second}).dropna()
        if len(q):
            contract = (DATED[symbol] | NEXT[symbol])[key]
            parts.append(q.assign(source="Yahoo front plus " + contract))
    out = pd.concat(parts).sort_index(kind="stable")
    return out.loc[~out.index.duplicated(keep="first")]


def write_term(symbol, term, metadata):
    if (not term.index.is_unique or not term.index.is_monotonic_increasing
            or term.index.min() < START or term.index.max() > DAY
            or not np.isfinite(term[["front", "second"]]).all().all()):
        raise ValueError(f"Invalid simultaneous prices for {symbol}")
    path = WORK / "extra" / "term" / (symbol + ".csv")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    term[["front", "second"]].to_csv(tmp, index_label="date", date_format="%Y-%m-%d", float_format="%.14g")
    digest = sha256(tmp.read_bytes()).hexdigest()
    tmp.replace(path)
    for source, g in term.groupby("source"):
        metadata.append(dict(market=symbol, source=source, first=g.index.min().date(),
                             last=g.index.max().date(), n=len(g),
                             max_calendar_step=int(g.index.to_series().diff().dt.days.fillna(0).max()),
                             term_sha256=digest))


def build(symbol, frame, urls, term_metadata):
    pair = None
    if symbol in ("WTI", "NATGAS"):
        pair = eia(symbol, urls)
        err = (frame.close - pair.f1).abs().dropna().tail(1250)
        if len(err) < 1250 or err.le(TOL[symbol]).mean() < .90:
            raise ValueError("Unverified EIA and Yahoo front")
    elif symbol in SPREADS:
        pair = carver(symbol, urls)
    legs = dated_legs(symbol, urls)
    write_term(symbol, term_history(symbol, frame, pair, legs), term_metadata)
    return splice(symbol, frame, pair, legs)
