"""Reconcile C23 tapes to exchange calendars without inventing closes.

Run after sources.py. Primary comparison uses 252 expected dates. A second
comparison counts calendar sessions skipped between the first and last
actual observations used by today's 252-session range. Keep the plain
venue baseline, publication lags and exceptional calendars separate.
"""
from __future__ import annotations

from functools import lru_cache
from hashlib import sha256
import json
from urllib.parse import quote, urlencode

import exchange_calendars as xc
import holidays
import numpy as np
import pandas as pd
import QuantLib as ql

if __package__:
    from .source_fetch import AS_OF, BARS, NY, OUT, RECEIPTS, TICKERS, get
else:
    from source_fetch import AS_OF, BARS, NY, OUT, RECEIPTS, TICKERS, get

from scripts.freshness import is_session, symbol_calendar

FIRST = "2025-10-01"
END = pd.Timestamp(AS_OF)
HOURS = {"EURBRL", "EURKRW", "USDKRW", "USDTWD", "USDTHB"}
LAGS = {
    "AU10Y": ("2026-12-16", "RBA F2 weekly table. Aug 3 is a published observation despite AUD holiday."),
    "UK10Y": ("2026-12-17", "BoE Dec 18 release, Christmas pause until Jan 4."),
    "EU10Y": ("2026-12-23", "ECB AAA curve T+1 noon Brussels."),
    "EU2Y": ("2026-12-23", "ECB AAA curve T+1 noon Brussels."),
}
# Identity of the comparison is recorded even when the exchange trades
# overnight without a new published settlement for that trade date.
EXCHANGE = {"CMES", "ICE", "XBOM"}
EXCEPTIONS = {"TAIEX": ["2026-07-10", "2026-10-23"], "NIFTY": ["2026-01-15"],
              "VIX": ["2026-05-25", "2026-09-07", "2026-11-26"]}
CLOCK_DATES = pd.to_datetime(["2026-10-29", "2026-10-30", "2026-11-02"])


@lru_cache
def sessions(name):
    if name in EXCHANGE:
        return xc.get_calendar(name, start=FIRST, end=AS_OF).sessions
    return pd.DatetimeIndex([t for t in pd.bdate_range(FIRST, END) if is_session(name, t.date())])


def stamps(days):
    return " ".join(days.strftime("%Y-%m-%d"))


def chart(ticker, interval, start="2025-12-01", end="2026-12-25", zone=None):
    params = dict(period1=int(pd.Timestamp(start, tz="UTC").timestamp()),
                  period2=int(pd.Timestamp(end, tz="UTC").timestamp()), interval=interval)
    url = "https://query2.finance.yahoo.com/v8/finance/chart/" + quote(ticker, safe="") + "?" + urlencode(params)
    doc = json.loads(get(url))["chart"]["result"][0]
    tz = doc["meta"]["exchangeTimezoneName"]
    if interval == "1d" and tz != NY:
        raise ValueError("Unexpected futures clock")
    idx = pd.to_datetime(doc["timestamp"], unit="s", utc=True).tz_convert(zone or tz).tz_localize(None)
    return pd.DataFrame(doc["indicators"]["quote"][0], index=idx).sort_index()


def scope(market, row, obs):
    """Return baseline calendar, adjusted calendar and exception explanation."""
    name = "XNYS" if row.asset_class == "Fund" else symbol_calendar(market, "technicals")
    if row.future:
        name = "CMES"
    elif market in {"XAGUSD", "XAUUSD"}:
        name = "CMES"
    elif market == "DXY":
        name = "ICE"
    elif row.asset_class == "FX":
        name = {"FX": "FX", "EUROPE": "XECB", "US": "XFED"}[obs.clock.iat[-1]]
    elif market == "SX5E":
        name = "XPAR"
    dates = sessions(name)
    note = ""
    if row.future:
        # Use the desk's market-pack convention for US settlement holidays.
        dates = dates.intersection(sessions("XNYS"))
        note = ("NYMEX/COMEX. Globex trades on abbreviated holidays without a fresh Yahoo "
                "daily settlement. XNYS holiday filter. Oct 29 and 30 verified in NY.")
    elif market in {"XAGUSD", "XAUUSD"}:
        note = "Spot OTC. CMES electronic sessions used as proxy, including shortened days."
    elif market == "DXY":
        dates = dates.intersection(sessions("XNYS"))
        note = "NYB underlying index. Yahoo has neither daily nor hourly prints on XNYS holidays."
    elif market == "NIFTY":
        closed = pd.to_datetime(EXCEPTIONS[market])
        if (closed.intersection(sessions("XBOM")).size or
                not ql.India(ql.India.NSE).isHoliday(ql.Date(15, 1, 2026))):
            raise ValueError("Check Jan 15 local holiday")
        dates = dates.difference(closed)
        note = "Jan 15 closed per QuantLib India NSE and XBOM. No weekend specials on Yahoo."
    elif market == "TAIEX":
        closed = pd.to_datetime(EXCEPTIONS[market])
        for day in closed:
            url = ("https://www.twse.com.tw/rwd/en/afterTrading/FMTQIK?"
                   f"date={day:%Y%m}01&response=json")
            rows = json.loads(get(url))["data"]
            active = pd.to_datetime([x[0] for x in rows])
            if day in active or len(rows) < 15 or not (active.month == day.month).all():
                raise ValueError("Check TWSE exceptional closures")
        dates = dates.difference(closed)
        note = "TWSE FMTQIK cash trading records exclude Jul 10 and Oct 23."
    elif market == "VIX":
        extra = pd.to_datetime(EXCEPTIONS[market])
        dates = dates.union(extra)
        note = "Cboe index prints during shortened global hours. Cross-checked intraday."
    elif market == "SX5E":
        note = ("XPAR proxy for pan-European calculation. Yahoo Zurich route misses three Swiss "
                "holidays. Changed 18:00 CET Dec 24 daily retained without high/low. Unverified against STOXX.")
    elif market in HOURS:
        note = "Observed NY 17:00 hours only. Missing or zero-range final hour omitted."
    elif name == "FX":
        note = "Global OTC weekdays except Jan 1 and Dec 25. 17:00 New York."
    elif row.asset_class == "FX" and name == "XECB":
        note = "ECB publication days for reference fixings."
    elif market in LAGS:
        note = LAGS[market][1]
    return name, dates, note


def inspect(market, row, x, missing, extra, ledger):
    def issue(days, action, evidence):
        for date in days:
            ledger.append(dict(market=market, date=date.date(), action=action, evidence=evidence))

    if row.future:
        daily = chart(TICKERS[market], "1d", "2026-10-28 20:00", "2026-11-03")
        daily.index = daily.index.normalize()
        if not np.allclose(daily.loc[CLOCK_DATES].close, x.loc[CLOCK_DATES].close, rtol=1e-8):
            raise ValueError(f"Autumn futures dates disagree for {market}")
        issue(CLOCK_DATES, "keep NY dates", "Narrow Yahoo daily request agrees on either side of the DST change.")
    if market in EXCEPTIONS or market in ("SX5E", "DXY"):
        bars = chart(TICKERS[market], "1h").dropna(subset=["close"])
        if market in EXCEPTIONS:
            for day in pd.to_datetime(EXCEPTIONS[market]):
                actual = bars.loc[bars.index.normalize() == day]
                if market == "VIX":
                    if actual.close.nunique() < 2:
                        raise ValueError("Unconfirmed VIX date")
                    issue([day], "keep shortened session", f"{len(actual)} nonempty hourly Cboe index bars.")
                else:
                    if not actual.empty:
                        raise ValueError(f"Unexpected {market} session")
                    issue([day], "closed", "See calendar exception source. No competing Yahoo hourly bar.")
        if market == "DXY":
            off = sessions("ICE").difference(sessions("XNYS"))
            if not off[off >= "2025-12-01"].intersection(bars.index.normalize()).empty:
                raise ValueError("DXY hourly data found on cash holiday")
        if market == "SX5E":
            if (missing.intersection(bars.index.normalize()).size or
                    missing.intersection(sessions("XSWX")).size):
                raise ValueError("Unresolved additional SX5E session")
            issue(missing, "omit absent quote", "Swiss holiday on Zurich feed, XPAR open. Daily and hourly absent.")
            if x.close.iat[-1] == x.close.iat[-2] or x.index[-1] != END:
                raise ValueError("Missing changed December 24 SX5E close")
            issue([END], "keep changed daily quote", "Yahoo 18:00 CET. XPAR open, XSWX closed. No daily range.")
    if market in HOURS and len(missing):
        hours = chart(market+"=X", "60m", zone=NY)
        for day in missing:
            hour = day + pd.Timedelta(hours=16)
            z = hours.loc[hours.index == hour]
            if (z.high.gt(z.low) & z.close.between(z.low, z.high)).any():
                raise ValueError(f"Check new NY print for {market}")
            why = "Missing" if z.close.dropna().empty else "Zero range"
            local = "open" if is_session(market[-3:], day.date()) else "closed"
            issue([day], "omit absent NY cut", f"{why} on second Yahoo 60m query. Local calendar {local}.")
    if market == "AU10Y":
        issue(extra, "retain publisher date", "RBA F2 reports a yield on the AUD settlement holiday.")
    if market == "SILVER_FUT":
        if "1983-02-05" in x.index:
            raise ValueError("Saturday silver row")
        issue([pd.Timestamp("1983-02-05")], "exclude bad date", "Saturday in LBMA public copy.")
    if market in ("USDBRL", "EURBRL"):
        if "2000-02-11" in x.index:
            raise ValueError("Unresolved BRL discrepancy")
        issue([pd.Timestamp("2000-02-11")], "quarantine", "ECB versus Fed H.10 discrepancy over 15%.")
    if market == "USDCNH":
        day = pd.Timestamp("2026-01-07")
        def quote_on_cut(symbol):
            z = pd.read_csv(BARS / f"{symbol}.csv", index_col="date", parse_dates=True).loc[day]
            if z.clock != "FX":
                raise ValueError("Non-simultaneous cross-check")
            return z.close

        routes = np.array([quote_on_cut("EURCNH")/quote_on_cut("EURUSD"),
                           quote_on_cut("AUDCNH")/quote_on_cut("AUDUSD"),
                           quote_on_cut("SGDCNH")*quote_on_cut("USDSGD")])
        if (not np.isclose(routes[0], x.at[day, "close"], atol=0, rtol=1e-8)
                or (np.abs(routes/routes[0]-1) > .0015).any()
                or not x.loc[day, ["high", "low"]].isna().all()):
            raise ValueError("Unconfirmed CNH repair")
        issue([day], "use synchronous cross", "EURCNH / EURUSD, AUD and SGD within 15 bp. No high/low.")


def audit(market, row, ledger):
    result = dict(market=market, status=row.status, start=row.start, source=row.source)
    if row.status == "excluded":
        return dict(result, comparison="not tested", note=row.notes)
    path = BARS / (market+".csv")
    if sha256(path.read_bytes()).hexdigest() != row.tape_sha256:
        raise ValueError(f"Stale local tape for {market}")
    x = pd.read_csv(path, index_col="date", parse_dates=["date"])
    if (not x.index.is_unique or not x.index.is_monotonic_increasing or len(x) != row.n
            or str(x.index[-1].date()) != row.end or len(x) < 252 or x.index[-1] > END):
        raise ValueError(f"Bad range calendar for {market}")
    name, adjusted, note = scope(market, row, x)
    raw = sessions(name)[-252:]
    base = x.index[x.index >= raw[0]]
    cutoff = pd.Timestamp(LAGS[market][0]) if market in LAGS else END
    expected = adjusted[adjusted <= cutoff][-252:]
    if len(expected) != 252:
        raise ValueError("Calendar too short")
    seen = x.index[x.index >= expected[0]]
    missing = expected.difference(seen)
    extra = seen.difference(expected)
    observed = x.index[-252:]
    span = adjusted[(adjusted >= observed[0]) & (adjusted <= observed[-1])]
    inspect(market, row, x, missing, extra, ledger)
    return dict(result, comparison="review" if len(missing) or len(extra) else "match",
                calendar=name, calendar_from=raw[0].date(), calendar_missing=stamps(raw.difference(base)),
                calendar_extra=stamps(base.difference(raw)), publication_gap=stamps(adjusted[adjusted > cutoff]),
                expected_from=expected[0].date(), expected_end=expected[-1].date(), expected_n=len(expected),
                available_n=len(seen), missing_n=len(missing), missing=stamps(missing),
                extra_n=len(extra), extra=stamps(extra), range_from=observed[0].date(),
                range_end=observed[-1].date(), sessions_in_range_span=len(span),
                skipped_in_range=stamps(span.difference(observed)), extras_in_range=stamps(observed.difference(span)),
                on_dec24=int(END in x.index), note=note)


def main():
    meta = pd.read_csv(OUT / "data_sources.csv", keep_default_na=False).set_index("market")
    ledger = []
    rows = [audit(market, row, ledger) for market, row in meta.iterrows()]
    pd.DataFrame(rows).to_csv(OUT / "calendar_audit.csv", index=False, float_format="%.0f")
    pd.DataFrame(ledger).sort_values(["market", "date"]).to_csv(OUT / "corrections.csv", index=False)
    pd.DataFrame(list(RECEIPTS.values())).sort_values("url").to_csv(OUT / "calendar_receipts.csv", index=False)
    print(f"holidays {holidays.__version__}, exchange_calendars {xc.__version__}, QuantLib {ql.__version__}")


if __name__ == "__main__":
    main()
