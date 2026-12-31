"""Check D17 common sources, every recent calendar date and the terminal clock."""
import json

import numpy as np
import pandas as pd

from common import (AUDIT, CACHE, CASH, CORE, D, END, FIELDS, FXREF, NY, READ,
                    VENUES, daily, fetch, h15, policy, states, yahoo)

C = D / "cases"
NIKKEI = "https://indexes.nikkei.co.jp/nkave/historical/nikkei_stock_average_daily_en.csv"


def record(sym, prices, source, audit, coverage, raw=None, dates=None):
    assert prices.index.is_unique and prices.index.is_monotonic_increasing
    assert prices.index[-1] <= END
    end = prices.last_valid_index()
    coverage.append(dict(series=sym, source=source, first=prices.first_valid_index(),
                         last=end, observed=prices.count(), missing_on_grid=prices.isna().sum(),
                         calendar_days_to_cut=(END - end).days))
    for t in AUDIT:
        x = prices.get(t, np.nan)
        original = raw.get(t, np.nan) if raw is not None else x
        if pd.notna(x):
            reason = "observed" if pd.notna(original) else "repaired"
        elif t in prices.index:
            reason = "unknown"
        elif dates:
            reason = dates(t)
        else:
            reason = "weekend" if t.weekday() >= 5 else "closed"
        if reason == "repaired":
            assert t == END and sym in REPAIRS, (sym, t)
        audit.append(dict(series=sym, date=t, day=t.strftime("%a"), source=source, status=reason,
                          close=x, last_print=end, initial_daily_close=original if raw is not None else np.nan,
                          repair=REPAIRS.get(sym, "") if reason == "repaired" else ""))


REPAIRS = {}


def check(markets=CORE):
    audit, coverage, terminal, breaks = [], [], [], []
    for sym in markets:
        x = daily(sym)
        raw, venue = None, VENUES.get(sym, "XNYS")
        if sym.endswith("=X"):
            source = "OANDA D, then Yahoo H1 at NY17"
            h = yahoo(sym, True)
            close = h.loc[(h.index.hour == 16) & (h.index.minute == 0), "close"]
            close.index = close.index.tz_localize(None).normalize()
            valid = x.index.intersection(AUDIT)
            assert np.allclose(close.reindex(valid), x.close.reindex(valid), equal_nan=True)
        else:
            raw = yahoo(sym).close
            raw = raw[~raw.index.duplicated(keep="first")]
            source = "Yahoo D " + venue + (" reference grid" if sym.endswith("=F") else "")
            h = yahoo(sym, True)
            if sym.endswith("=F"):
                REPAIRS[sym] = "Yahoo 18:00 prior day to 17:00 ET. Session proxy, not settlement"
                stamp = END.tz_localize(NY) + pd.Timedelta(hours=16)
                last = h.at[stamp, "close"]
            else:
                REPAIRS[sym] = "Yahoo final intraday observation checked against dated market metadata"
                meta = json.loads((CACHE / f"Y_{sym}_1d.json").read_bytes())["chart"]["result"][0]["meta"]
                bars = h.tz_convert(meta["exchangeTimezoneName"])
                bars = bars.loc[bars.index.tz_localize(None).normalize() == END]
                stamp, last = bars.close.last_valid_index(), bars.close.dropna().iloc[-1]
            terminal.append(dict(series=sym, reference_date=END, timestamp_utc=stamp.tz_convert("UTC"),
                                 bar_close=last, accepted=x.close.get(END), raw_daily=raw.get(END),
                                 difference=last - x.close.get(END, np.nan)))
            assert np.isclose(last, x.close.get(END), rtol=2e-6), (sym, last, x.tail(1))
        for day in x.index[x.close.isna()]:
            breaks.append({"series": sym, "missing_session": day, "treatment": "unknown, no return through gap"})
        record(sym, x.close, source, audit, coverage, raw)
        coverage[-1].update(flat_ranges=int(x.high.eq(x.low).sum()),
                            out_of_range_close=int((~x.close.between(x.low, x.high) & x.close.notna()).sum()),
                            nonpositive_close=int(x.close.le(0).sum()))
    nikkei = pd.read_csv(fetch("nikkei.csv", NIKKEI), encoding="cp932", skipfooter=1, engine="python",
                         index_col=0, parse_dates=True).sort_index().loc[:END]
    n = daily("^N225").reindex(AUDIT).close
    comparison = nikkei.Close.reindex(AUDIT)
    assert comparison.notna().sum() == 7 and np.allclose(n, comparison, atol=.006, rtol=0, equal_nan=True)
    record("Nikkei reference", nikkei.Close, "Nikkei Inc., check only", audit, coverage)
    record("US policy", policy(), "BIS WS_CBPOL daily",
           audit, coverage, dates=lambda t: "after last publication")
    record("Effective federal funds", h15("RIFSPFF_N.D"), "Federal Reserve H.15 daily",
           audit, coverage, dates=lambda t: "publication lag")
    c = daily("^GSPC").close
    assert len(c) == c.count() and c.index[-1] == END
    assert states(c).iloc[-1].ne("unknown").all()
    for name, rows in [("close_audit", audit), ("coverage", coverage), ("terminal_checks", terminal),
                       ("missing_sessions", breaks)]:
        pd.DataFrame(rows).to_csv(C / f"common_{name}.csv", index=False, float_format="%.10g")
    print("Calendar checks", len(audit), pd.DataFrame(audit).status.value_counts().to_dict())
    print("Sources", len(READ))
    receipts = [json.loads((CACHE / (name + ".meta")).read_text()) for name in sorted(READ)]
    pd.DataFrame(receipts).to_csv(C / "common_sources.csv", index=False)


if __name__ == "__main__":
    check()
