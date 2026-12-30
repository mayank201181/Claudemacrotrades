"""Ex-post carry scale and rollover checks, separate from the unpriced executable trade."""
from __future__ import annotations

import QuantLib as ql
import pandas as pd
import numpy as np

from cash import cash_dv01, read_cash
from inputs import HERE


def qdate(date):
    return ql.Date(date.day, date.month, date.year)


def settle(date, days):
    return pd.Timestamp(ql.TARGET().advance(qdate(date), days, ql.Days).ISO())


def funding(df, events, fixed, cache):
    """Size the contribution of imperfect funding inputs on the overlap only.

    Reverse repo receives the German collateral lending rate. Financing and
    swap accrual use different day counts. No bid/offer, issue borrow or actual
    swap close-out is inferred from these supplementary averages.
    """
    repo = pd.read_csv(cache / "ecb_de_reverse.csv", parse_dates=["TIME_PERIOD"])
    repo = repo.set_index("TIME_PERIOD").OBS_VALUE.sort_index()
    float6 = pd.read_csv(cache / "ecb_de_month.csv").set_index("TIME_PERIOD").OBS_VALUE
    cash = read_cash(cache, pd.read_csv(HERE / "sources.csv"))
    cash = cash.sort_values(["date", "maturity"]).groupby("date").tail(1).set_index("date")
    rows = []
    for ev in events.loc[events.variant == "same_isin"].itertuples():
        r = fixed.loc[ev.event]
        # First complete repo period ending on/after exit. It must span the
        # entire settlement interval. The published averages are ex post.
        start, end = settle(ev.entry, 2), settle(ev.exit, 2)
        j = repo.index.searchsorted(end)
        assert repo.index[j - 1] < start <= end <= repo.index[j]
        rp, eur = repo.iloc[j], float6.loc[ev.entry.strftime("%Y-%m")]
        # Current-year August maturity means no coupon falls in these windows.
        assert r.maturity.month == 8 and start.month in [12, 1] and end.month == 1
        assert r["isin"] == cash.loc[ev.entry, "isin"]
        same, next_bond = r["isin"], cash.loc[ev.exit]
        assert next_bond["isin"] != same
        gap = 100 * (next_bond.yield_pct - r.end_yield_pct)
        accrued = r.dirty - r.clean
        dv, implied = cash_dv01(start, r.maturity, r.coupon, r.yield_pct, accrued)
        assert abs(implied - r.dirty) < .01, (start, r["isin"], implied, r.dirty)
        s0 = df.EUR_10Y.loc[ev.entry]
        disc = 1 / (1 + s0 / 100)
        swap_dv = sum(disc**i for i in range(1, 11)) / 100
        actual = (end - start).days / 360
        fixed_yf = ql.Thirty360(ql.Thirty360.BondBasis).yearFraction(qdate(start), qdate(end))
        repo_pv = r.dirty * (rp / 100) * actual / dv
        accrual = (s0 * fixed_yf - eur * actual) / swap_dv
        # Dirty price includes the accrued coupon owed by a short seller.
        # The residual to the yield change includes small convexity effects.
        short_dirty = (r.dirty - r.end_dirty) / dv
        clean_move = 100 * (r.end_yield_pct - r.yield_pct)
        carry = short_dirty - clean_move + repo_pv + accrual
        rows.append(dict(report=ev.event, entry=ev.entry, exit=ev.exit, held_isin=same,
                         successor=next_bond["isin"], successor_gap_bp=gap, fixed_proxy_bp=ev.bp,
                         rolling_proxy_bp=events.loc[(events.event == ev.event) &
                                                    (events.variant == "annual"), "bp"].item(),
                         settle_in=start, settle_out=end, cash_dv01_per_100=dv,
                         swap_dv01_per_100=swap_dv, swap_per_cash=dv / swap_dv,
                         short_accrual_per_100=accrued - (r.end_dirty - r.end_clean),
                         repo_period_end=repo.index[j], reverse_repo_pct=rp,
                         euribor_month=ev.entry.strftime("%Y-%m"), euribor_6m_pct=eur,
                         short_dirty_residual_bp=short_dirty - clean_move,
                         reverse_repo_bp=repo_pv, swap_accrual_bp=accrual, carry_scale_bp=carry,
                         cash_cost_per_3_price_bp=.03 / dv, cash_cost_per_4_5_price_bp=.045 / dv))
    out = pd.DataFrame(rows)
    assert np.isfinite(out.select_dtypes("number")).all().all()
    return out


def live_dates(df):
    """A projection, conditional on D0 and the actual joint market schedule."""
    calendar = ql.JointCalendar(ql.Germany(ql.Germany.Eurex), ql.TARGET())
    d0 = ql.Date(17, 12, 2026)
    projected = [calendar.advance(d0, i, ql.Days).ISO() for i in (2, 5, 20)]
    assert projected == ["2026-12-21", "2026-12-28", "2027-01-20"]
    assert df.index[df.index.get_loc("2026-12-17") + 2] == pd.Timestamp(projected[0])
    return projected


def print_cost(cache):
    """Roll spread estimator from consecutive EUR IRS outright prints, no side inferred."""
    import json

    receipts = pd.read_csv(HERE / "sources.csv")
    files = receipts.loc[receipts.url.str.contains("/data/dtcc/EUR/"), "file"]
    rows = []
    for file in files:
        d = json.loads((cache / file).read_text())
        assert d["ccy"] == "EUR" and d["base"] == d["day"]
        keep = []
        for i, t in enumerate(d["t"]):
            # All selected periods are on CET. First use the source flags.
            if not (7 * 3600 <= t < 17 * 3600 and d["idx"][d["i"][i]] == "EURIBOR 6M"
                    and d["starts"][d["s"][i]] == "spot" and d["labels"][d["n"][i]] == "10Y"
                    and d["types"][d["y"][i]] == "outright"):
                continue
            flags = d["flags"]
            if not d["x"][i] & flags["std"] or any(
                d["x"][i] & flags[z] for z in ("pkg", "upf", "spr", "pp", "unc")):
                continue
            keep.append((t, d["r"][i] * 100))
        prints = pd.DataFrame(keep, columns=["time", "bp"]).groupby("time").bp.median()
        dev = (prints - prints.median()).abs()
        prints = prints[dev <= max(5, 8 * dev.median())]
        diff = prints.diff().where(prints.index.to_series().diff() <= 900)
        pairs = pd.concat([diff.shift(), diff], axis=1).dropna().to_numpy()
        rows.append((d["day"], len(prints), pairs))
    results = []
    for label, start, end in [("Prior turn", "2025-12-30", "2026-01-22"),
                              ("Recent", "2026-12-07", "2026-12-18")]:
        block = [(n, a) for day, n, a in rows if start <= day <= end]
        pairs = np.concatenate([a for n, a in block])
        cov = np.cov(pairs.T, ddof=1)[0, 1]
        results.append(dict(period=label, start=start, end=end, files=len(block),
                            timestamps=sum(n for n, a in block), eligible_triples=len(pairs),
                            lag_one_cov_bp2=cov, roll_full_spread_bp=2 * np.sqrt(-cov) if cov < 0 else np.nan))
    return pd.DataFrame(results)


def live_basis(df, cache):
    """Independently date the current issue and show timing risk around the ECB decision."""
    import json

    issue = json.loads((cache / "aux_DE.json").read_text())
    assert issue["asOf"] == "2026-12-21"
    ten = next(v for v in issue["benchmarks"] if v["tenor"] == 10)
    assert ten["id"] == "DE000BU2Z072"
    bond = next(v for v in issue["bonds"] if v["id"] == ten["id"])
    assert bond["coupon"] == 3 and bond["maturity"] == "2036-08-15"
    tape = pd.read_csv(cache / "aux_DE.csv", parse_dates=["date"]).set_index("date")[ten["id"]]
    assert tape.loc[issue["asOf"]] == ten["yield"]
    mark = df.loc["2026-12-16":, ["DE_10Y", "EUR_10Y", "DE"]].copy()
    mark.columns = ["late_pct", "swap_pct", "swap_less_late_bp"]
    mark["noon_pct"] = tape.reindex(mark.index)
    mark["swap_less_noon_bp"] = (100 * (mark.swap_pct - mark.noon_pct)).round(6)
    mark["noon_isin"] = ten["id"]
    mark["cash_utc_report"] = [
        pd.Timestamp(next(v for v in json.loads(
            (cache / f"t09_{d.date()}.json").read_text())["items"] if v["id"] == code)["time"]
        ).tz_convert("UTC").isoformat() for d, code in zip(mark.index, ["fee8ei", "1s7lqkk", "1neu7e5", "1fjezq7"])
    ]
    return mark.reset_index()
