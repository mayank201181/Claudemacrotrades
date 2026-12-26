"""Timed ISM moves and directional attribution. Run after predictions, or --saved.

Each asset has one tape per path. No clock substitution, price filling or
extrapolation. Baselines with no side report raw moves, never dummy zero payoffs.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "tables"
NY = "America/New_York"
MODELS = ("ridge", "level", "news", "change", "components")
# Futures moves are PRICE bp. No fixed duration approximations to yield bp.
EXPOSURE = {"TU": -1, "TY": -1, "DX": 1, "DXY": 1, "SPX": 1, "US10Y": 1}
EXCEPTIONS = {("M", "2014-06-02"), ("M", "2015-08-03"), ("S", "2014-03-05")}
POST = ("m30", "m60", "close")
DRIFTS = ("regional", "regional_5", "mfg", "mfg_5")
KEY = ["target", "month"]


def write(frame, name):
    frame.to_csv(TABLES / f"market_{name}.csv", index=False, float_format="%.10g")


def signals():
    p = pd.read_csv(TABLES / "predictions.csv")
    p = p.loc[(p.stage == "final") & p.model.isin(MODELS) & p.surprise.notna()].copy()
    for field in ("release_utc", "anchor_utc"):
        p[field] = pd.to_datetime(p[field], utc=True, format="mixed")
    p = p[p.release_utc.dt.year.between(2010, 2026)]
    assert p.target.isin(["M", "S"]).all() and len(p)
    assert not p.duplicated(KEY + ["vintage", "model"]).any()
    assert p[["side", "own_side"]].isin([-1, 0, 1]).all().all()
    # A missing model and a scored "no lean" can have different meanings.
    assert p.groupby(KEY)[["release_utc", "surprise", "sd"]].nunique(dropna=False).le(1).all().all()
    return p


def signed_move(asset, start, end):
    """Market units. Orientation is applied later, independently for each lean."""
    if asset == "US10Y":
        return 100 * (end - start)
    return 10_000 * (end / start - 1)


def drift(tape, dt, anchor, pre, label):
    """Include the anchor reaction, then strip its first five minutes separately."""
    out = {label: np.nan, label + "_5": np.nan}
    if pd.isna(anchor):
        out[label + "_status"] = "no anchor"
        return out
    assert anchor < dt
    a = anchor.tz_convert(NY)
    start, end = a.date(), dt.date()
    sessions = tape.sessions
    n = sessions.searchsorted(end, side="right") - sessions.searchsorted(start)
    out[label + "_sessions"] = n
    if start not in sessions or end not in sessions:
        out[label + "_status"] = "outside session grid"
    elif n > 2:
        out[label + "_status"] = "over two sessions"
    elif a.minute % tape.width or a.second or a.microsecond:
        out[label + "_status"] = "off grid"
    else:
        prior = tape.prices.get(a - pd.Timedelta(minutes=tape.width), np.nan)
        if pd.isna(prior):
            out[label + "_status"] = "no pre-anchor bar"
        else:
            out[label + "_status"] = "observed"
            out[label] = signed_move(tape.asset, prior, pre)
            if tape.width == 5 and a + pd.Timedelta(minutes=5) < dt:
                out[label + "_5"] = signed_move(tape.asset, tape.prices.get(a, np.nan), pre)
    return out


def path(target, month, utc, anchor, mfg, asset, alternatives):
    """UTC from the calendar. Tapes are indexed by NY bar OPEN, including DST."""
    dt = utc.tz_convert(NY)
    out = dict(target=target, month=month, asset=asset, release_ny=dt.isoformat(),
               anchor_ny=anchor.tz_convert(NY).isoformat() if pd.notna(anchor) else "",
               mfg_ny=mfg.tz_convert(NY).isoformat() if pd.notna(mfg) else "",
               unit="yield bp" if asset == "US10Y" else "price bp",
               status="outside tape or incomplete hour")
    if ((target, str(dt.date())) in EXCEPTIONS or
            dt.strftime("%H:%M:%S") != "10:00:00"):
        return dict(out, status="intraday corrections" if str(dt.date()) == "2014-06-02" else "exceptional clock")
    for tape in alternatives:
        assert tape.asset == asset and tape.width in (5, 15, 60)
        delta = pd.Timedelta(minutes=tape.width)
        idx = pd.date_range(dt - delta, periods=1 + 60 // tape.width, freq=delta)
        if idx[0] < tape.prices.index[0] or idx[-1] > tape.prices.index[-1]:
            continue
        bars = tape.prices.reindex(idx)
        if bars.isna().any():
            continue
        pre = bars.iloc[0]
        if tape.daily is not None:
            close = tape.daily.get(dt.date(), np.nan)
            close_label = "official daily index"
        else:
            close = tape.prices.get(dt.replace(hour=tape.end_hour) - delta, np.nan)
            close_label = f"{tape.end_hour:02}:00 NY"
        out.update(status="observed", tape=tape.name, bar_minutes=tape.width,
                   pre_bar_open_ny=idx[0].isoformat(), close_clock=close_label,
                   m30=signed_move(asset, pre, bars.iloc[30 // tape.width]) if tape.width <= 30 else np.nan,
                   m60=signed_move(asset, pre, bars.iloc[-1]), close=signed_move(asset, pre, close))
        if asset == "TY":
            out.update(ticks30=(bars.iloc[6] - pre) * 64 if tape.width == 5 else np.nan,
                       ticks60=(bars.iloc[-1] - pre) * 64)
        out.update(drift(tape, dt, anchor, pre, "regional"))
        out.update(drift(tape, dt, mfg, pre, "mfg"))
        break
    return out


def dated_calendar(p):
    """Verify the forecast handoff independently against the observed release log."""
    times = p[KEY + ["release_utc", "anchor_utc"]].drop_duplicates().sort_values(KEY)
    assert not times.duplicated(KEY).any(), "expect one common calendar per target/month"
    log = pd.read_csv(TABLES / "timing.csv")
    regional = log.key.isin(["NY", "PHL", "RIC", "DAL", "KC", "chicago"])
    last = log[regional & log.eligible & (log.vintage == "first")].copy()
    last["utc"] = pd.to_datetime(last.utc, utc=True, format="mixed")
    latest = last.sort_values("utc").drop_duplicates(KEY, keep="last")
    latest = latest[KEY + ["key", "utc", "clock"]].rename(columns={"key": "anchor_source"})
    times = times.merge(latest, on=KEY, how="left", validate="one_to_one")
    observed = times.utc.where(times.clock == "exact")
    assert observed.equals(times.anchor_utc), "anchor differs from latest regional or Chicago clock"
    assert (times.utc.isna() | times.utc.lt(times.release_utc)).all()
    times.loc[times.clock.ne("exact"), "anchor_source"] = "unverified"
    return times


def events(p, tapes):
    assert set(tapes) == set(EXPOSURE)
    times = dated_calendar(p)
    m_dates = times[times.target == "M"].set_index("month").release_utc
    rows = []
    for t in times.itertuples():
        mfg = m_dates.get(t.month, pd.NaT) if t.target == "S" else pd.NaT
        if pd.notna(mfg) and (mfg >= t.release_utc or
                               ("M", str(mfg.tz_convert(NY).date())) in EXCEPTIONS):
            mfg = pd.NaT
        for asset, alternatives in tapes.items():
            result = path(t.target, t.month, t.release_utc, t.anchor_utc, mfg, asset, alternatives)
            rows.append(dict(**result, anchor_source=t.anchor_source))
    return pd.DataFrame(rows)


def stats(group, field, oriented=True):
    """Positive payoff = market moved in the direction associated with the lean."""
    x = group[field].to_numpy()
    available = ~np.isnan(x)
    raw = x[available]
    y = raw * group.direction.to_numpy()[available] if oriented else np.empty(0)
    return dict(n=len(raw), raw_mean_bp=raw.mean() if len(raw) else np.nan,
                raw_median_bp=np.median(raw) if len(raw) else np.nan,
                abs_mean_bp=np.abs(raw).mean() if len(raw) else np.nan,
                abs_median_bp=np.median(np.abs(raw)) if len(raw) else np.nan,
                aligned_mean_bp=y.mean() if len(y) else np.nan,
                aligned_median_bp=np.median(y) if len(y) else np.nan,
                positive=int((y > 0).sum()) if len(y) else np.nan,
                zero=int((y == 0).sum()) if len(y) else np.nan)


def attribution(p, e):
    assert e.groupby(KEY).asset.nunique().eq(len(EXPOSURE)).all()
    assert not e.duplicated(KEY + ["asset"]).any()
    a = p.merge(e, on=KEY, how="left", validate="many_to_many")
    assert len(a) == len(p) * len(EXPOSURE) and a.asset.notna().all()
    a["direction"] = a.side * a.asset.map(EXPOSURE)
    a["result"] = np.sign(a.side * a.surprise)
    rows, priced, periods = [], [], []
    for keys, g in a.groupby(["target", "vintage", "model", "asset"], sort=True):
        base = dict(zip(["target", "vintage", "model", "asset"], keys))
        yes = g[g.side.abs() == 1]
        no = g[(g.side == 0) & g.forecast.notna() & g.threshold.notna()]
        ordinary = g[g.surprise.abs() < g.sd]
        groups = {"all": g, "ordinary": ordinary, "no lean": no, "lean": yes,
                  "right": yes[yes.result > 0], "wrong": yes[yes.result < 0],
                  "tie": yes[yes.result == 0],
                  "lean ordinary": yes[yes.surprise.abs() < yes.sd]}
        for name, group in groups.items():
            for field in ("regional", *POST):
                rows.append(dict(**base, group=name, horizon=field,
                                 **stats(group, field, name not in ("all", "ordinary", "no lean"))))
        # Attribution by release year uses the same splits as the survey test.
        yr = yes.year
        for period, mask in (("early", yr.between(2010, 2018)), ("late", yr >= 2019),
                             ("ex_20_21", ~yr.isin([2020, 2021])),
                             ("late_ex_20_21", (yr >= 2019) & ~yr.isin([2020, 2021])),
                             ("2020_21", yr.isin([2020, 2021]))):
            sub = yes[mask]
            for horizon in ("regional", *POST):
                periods.append(dict(**base, period=period, horizon=horizon,
                                    **stats(sub, horizon)))
        for field in DRIFTS:
            if field.startswith("mfg") and base["target"] != "S":
                continue
            case = yes.dropna(subset=[field])
            samples = {"all": case}
            if field.startswith("regional") and base["asset"] in ("TY", "TU"):
                risk = case.anchor_ny.str[5:7].isin(["02", "05", "08", "11"])
                samples["excluding roll months"] = case[~risk]
            if base["asset"] == "DX":
                # The futures file has no contract IDs. Drop the whole
                # quarterly delivery month rather than infer a roll date.
                quarterly = ["03", "06", "09", "12"]
                stamp = case.anchor_ny if field.startswith("regional") else case.mfg_ny
                risk = stamp.str[5:7].isin(quarterly) | case.release_ny.str[5:7].isin(quarterly)
                samples["excluding roll months"] = case[~risk]
            for sample, sub in samples.items():
                aligned = sub[field] * sub.direction > 0
                for name, part in [("both", sub), ("priced", sub[aligned]),
                                   ("unpriced", sub[~aligned])]:
                    for horizon in (field, *POST):
                        priced.append(dict(**base, anchor=field, sample=sample, drift=name,
                                           horizon="drift" if horizon == field else horizon,
                                           **stats(part, horizon)))
    return pd.DataFrame(rows), pd.DataFrame(priced), pd.DataFrame(periods)


def check_counts(payoff, pricing, periods):
    """Reconstruct all leaned means from disjoint subsets, including ties."""
    keys = ["target", "vintage", "model", "asset", "horizon"]

    def subtotal(frame, fields):
        sums = frame.assign(total=(frame.n * frame.aligned_mean_bp).fillna(0))
        return sums.groupby(fields)[["n", "total"]].sum().sort_index()

    full = subtotal(payoff[payoff.group == "lean"], keys)
    hit = subtotal(payoff[payoff.group.isin(["right", "wrong", "tie"])], keys)
    halves = subtotal(periods[periods.period.isin(["early", "late"])], keys)
    for computed in (hit, halves):
        assert computed.index.equals(full.index)
        np.testing.assert_allclose(full, computed, atol=1.e-8, rtol=1.e-10)
    fields = [*keys, "anchor", "sample"]
    both = subtotal(pricing[pricing.drift == "both"], fields)
    parts = subtotal(pricing[pricing.drift != "both"], fields)
    assert parts.index.equals(both.index)
    np.testing.assert_allclose(both, parts, atol=1.e-8, rtol=1.e-10)


def influence(p, e):
    """Descriptive influence of a single date. Never feeds back to the signal."""
    calls = p[(p.model == "ridge") & (p.vintage == "first")].merge(e, on=KEY)
    rows = []
    for gate, column in (("surprise", "side"), ("forecast", "own_side")):
        for (target, asset), g in calls[calls[column] != 0].groupby(["target", "asset"]):
            for horizon in POST:
                z = g.dropna(subset=[horizon])
                if len(z) < 2:
                    continue
                moves = z[horizon] * z[column] * EXPOSURE[asset]
                first, last = moves.idxmin(), moves.idxmax()
                rows.append(dict(gate=gate, target=target, asset=asset, horizon=horizon, n=len(z),
                                 sum_bp=moves.sum(), mean_bp=moves.mean(),
                                 worst=z.loc[first, "release_ny"][:10], worst_bp=moves[first],
                                 mean_without_worst=moves.drop(first).mean(),
                                 best=z.loc[last, "release_ny"][:10], best_bp=moves[last],
                                 mean_without_best=moves.drop(last).mean()))
    write(pd.DataFrame(rows), "influence")


def render(payoff, pricing, events, alt, signals):
    """Refresh the first-print tables in place from the published statistics."""
    def primary(table):
        return table[(table.model == "ridge") & (table.vintage == "first")]

    def number(x):
        return f"{x:+.2f}" if abs(x) >= .005 else "0.00"

    def cell(row, field="aligned"):
        if row.n == 0:
            return "—"
        a = number(row[field + "_mean_bp"])
        b = number(row[field + "_median_bp"])
        return f"{a} / {b} ({row.n:.0f})"

    def line(*items):
        return "| " + " | ".join(items) + " |"

    moves = primary(payoff).set_index(["target", "asset", "group", "horizon"]).sort_index()
    both = primary(pricing)
    both = both[(both["sample"] == "all") & (both.anchor == "regional")]
    both = both.set_index(["target", "asset", "drift", "horizon"]).sort_index()
    active, asymmetry, drift, counts = [], [], [], []
    for target, name in (("M", "Mfg"), ("S", "Services")):
        for asset in ("TY", "US10Y", "TU", "DX", "DXY", "SPX"):
            data = events[(events.target == target) & (events.asset == asset)]
            label = f"{name} · {asset}"
            counts.append(line(label, *(str(data[k].count()) for k in
                                       ("regional", "regional_5", "mfg", "m30", "m60", "close"))))
            q = moves.loc[(target, asset)]
            active.append(line(label, *(cell(q.loc[("lean", h)]) for h in POST),
                               *(cell(q.loc[("ordinary", h)], "abs") for h in ("m30", "m60"))))
            if q.loc[("lean", "m60")].n:
                asymmetry.append(line(label, *(cell(q.loc[(g, h)]) for h in ("m30", "m60")
                                               for g in ("right", "wrong", "tie"))))
            g = both.loc[(target, asset)]
            if g.loc[("both", "drift")].n:
                prior = g.loc[("both", "drift")]
                drift.append(line(label, f"{prior.positive:.0f}/{prior.n:.0f}", cell(prior),
                                  *(cell(g.loc[(side, h)]) for h in ("m30", "m60")
                                    for side in ("priced", "unpriced"))))
    other, prices, periods = alt
    other = primary(other).set_index(["target", "asset", "group", "horizon"]).sort_index()
    periods = primary(periods).set_index(["target", "asset", "period", "horizon"]).sort_index()
    prices = primary(prices[prices["sample"] == "all"])
    prices = prices[prices.drift == "both"].set_index(
        ["target", "asset", "anchor", "horizon"]).sort_index()
    alternative, late = [], []
    for asset in ("TY", "TU", "DX", "SPX", "US10Y", "DXY"):
        z = other.loc[("S", asset)]
        alternative.append(line(asset, *(cell(z.loc[(g, h)]) for h in ("m30", "m60")
                                        for g in ("lean", "right", "wrong"))))
        late.append(line(asset, cell(z.loc[("lean", "close")]),
                         *(cell(periods.loc[("S", asset, "late", h)]) for h in POST),
                         cell(periods.loc[("S", asset, "late_ex_20_21", "m60")]),
                         cell(z.loc[("lean", "regional")]),
                         cell(prices.loc[("S", asset, "mfg", "drift")])))

    def hits(g):
        called = g.own_side.ne(0)
        count = (g.surprise * g.own_side > 0).sum()
        return f"{count}/{called.sum()}"

    services = primary(signals[signals.target == "S"])
    drifts = events.loc[(events.target == "S") & events.regional.notna(), "release_ny"]
    sole = (f" Only {pd.Timestamp(drifts.iloc[0]):%d %B %Y} has any regional drift "
            "under the two-session limit." if drifts.nunique() == 1 else "")
    lines = [
        "## First-print ridge immediately before release", "",
        "Each cell gives **mean / median bp (observations)**. A positive sign means a move "
        "in the direction associated with the call. Ordinary columns show absolute moves. "
        "Only US10Y is in yield bp. All other rows use price bp. A dash means no observations.", "",
        "| ISM and tape | +30 min | +60 min | Same close | Ordinary 30 min | Ordinary 60 min |",
        "|---|---:|---:|---:|---:|---:|", *active, "",
        "### How did moves differ when the call was right or wrong?", "",
        "The conditioning event is whether the ISM surprise matched the forecast direction. "
        "This breakdown uses the realized print and cannot be used as a pre-release filter.", "",
        "| ISM and tape | Right 30 | Wrong 30 | Tie 30 | Right 60 | Wrong 60 | Tie 60 |",
        "|---|---:|---:|---:|---:|---:|---:|", *asymmetry, "",
        "### Was the move already in the price?", "",
        "The fraction counts drifts in the direction of the call. Compare the response "
        "to ISM after positive drift (priced) and after flat or negative drift (unpriced). "
        "The two-session limit leaves too few services drifts for an inference.", "",
        "| ISM and tape | Aligned | Drift | Priced 30 | Unpriced 30 | Priced 60 | Unpriced 60 |",
        "|---|---:|---:|---:|---:|---:|---:|", *drift, "",
        "## Services sensitivity using the model’s own forecast SD", "",
        "The alternative uses half the past SD of the model forecast as its threshold. "
        "The primary tables above use half the past SD of the ISM surprise. "
        f"The alternative called the correct side on **{hits(services)}** releases and "
        f"**{hits(services[services.year >= 2019])}** since 2019. "
        "Prices, timing and the treatment of exact prints are unchanged. "
        "Every cell below is mean / median aligned bp (observations).", "",
        "| Tape | All 30 | Right 30 | Wrong 30 | All 60 | Right 60 | Wrong 60 |",
        "|---|---:|---:|---:|---:|---:|---:|", *alternative, "",
        "Late covers 2019–26. The 60-minute comparison excludes 2020 and 2021 from that period. "
        "All close and both drift columns cover 2010–26." + sole, "",
        "| Tape | All close | Late 30 | Late 60 | Late close | Late 60 ex 2020–21 | From final regional | From manufacturing |",
        "|---|---:|---:|---:|---:|---:|---:|---:|", *late, "",
        "See [alternative payoffs](tables/market_payoff_forecast.csv), "
        "[drift](tables/market_pricing_forecast.csv) and "
        "[time splits](tables/market_splits_forecast.csv) for both sectors, "
        "all five rules and all available vintages. "
        "[Single-date sensitivity](tables/market_influence.csv) reports the effect of "
        "omitting the best or worst day for each first-print ridge horizon under both gates.", "",
        "## Timed observations before conditioning on a call", "",
        "Counts per 204 releases in each sector. The manufacturing anchor applies only to services.", "",
        "| ISM and tape | Regional drift | Start 5 min later | From manufacturing | +30 min | +60 min | Close |",
        "|---|---:|---:|---:|---:|---:|---:|", *counts,
    ]
    path = ROOT / "markets.md"
    begin = "<!-- market tables -->"
    end = "<!-- end market tables -->"
    prefix, remainder = path.read_text().split(begin)
    _, suffix = remainder.split(end)
    path.write_text(prefix + begin + "\n" + "\n".join(lines) + "\n" + end + suffix)


def main(saved):
    p = signals()
    if not saved:
        from markets_data import load_tapes, reconcile

        book = load_tapes()
        e = events(p, book)
        reconcile(e)
        write(e, "events")
    # Always use the saved precision so both modes are identical.
    e = pd.read_csv(TABLES / "market_events.csv")
    calendar = dated_calendar(p)
    matched = e.merge(calendar, on=KEY + ["anchor_source"], how="left", validate="many_to_one")
    for recorded, expected in (("release_ny", "release_utc"), ("anchor_ny", "anchor_utc")):
        saved_time = pd.to_datetime(matched[recorded], utc=True, format="mixed")
        assert saved_time.equals(matched[expected]), "stale market ledger, rerun without --saved"
    for label in ("regional", "mfg"):
        ok = e[label].notna()
        assert e.loc[ok, label + "_sessions"].between(1, 2).all()
        assert (~e[label + "_5"].notna() | ok).all()
    assert e.loc[e.bar_minutes == 60, "m30"].isna().all()
    assert e.loc[e.status != "observed", [*DRIFTS, *POST]].isna().all().all()

    def score_and_save(signals, suffix):
        a, b, c = attribution(signals, e)
        check_counts(a, b, c)
        write(a, "payoff" + suffix)
        write(b[b.n > 0], "pricing" + suffix)
        write(c[c.n > 0], "splits" + suffix)
        return a, b, c

    a, b, _ = score_and_save(p, "")
    alt = score_and_save(p.assign(side=p.own_side, threshold=p.own_threshold), "_forecast")
    influence(p, e)
    render(a, b, e, alt, p)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--saved", action="store_true", help="reuse dated market_events.csv")
    main(parser.parse_args().saved)
