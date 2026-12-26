"""D12b item 2. Rebuild the cash ledger, comparisons, matches and path chart.

Run with the README's environment and pinned D12 objects. Chance/FDR is shared.
No inferred bars, filled paths or ex-post threshold choice.
"""
from decimal import Decimal, ROUND_FLOOR
import json

import pandas as pd
import numpy as np
from scipy.optimize import linear_sum_assignment

from i2_sources import (MFG, SVC, FLASH, NY, DIR, CURRENT, CURRENT_URL, releases, source_files, tapes, path,
                        atr_daily, scan, write, manufacturing_audit, zn_tapes, zn_path)
from i2_plot import chart

CUTOFFS = (.5, .75, 1., 1.5)
CALIPER_BP = 5.


def prior_range(day, daily):
    """Record date span, count and sum of true ranges for each side of a Dec turn."""
    previous = daily.loc[daily.index < day].tail(20)
    if len(previous) != 20 or previous.tr_bp.isna().any():
        return {}
    yr = pd.Timestamp(day).year
    dec = previous.loc[previous.index.year < yr]
    jan = previous.loc[previous.index.year == yr]
    out = dict(atr_start=str(previous.index[0].date()), atr_last=str(previous.index[-1].date()),
               atr_bp=previous.tr_bp.mean())
    if not dec.empty:
        out.update(tr_n_pre_turn=len(dec), tr_sum_pre_turn=dec.tr_bp.sum(),
                   tr_n_post_turn=len(jan), tr_sum_post_turn=jan.tr_bp.sum())
    return out


def ledger():
    x = releases()
    assets, atr, futures = tapes(), atr_daily(), zn_tapes()
    paths, atr_sessions = [], set()
    for r in x.itertuples():
        rec = path(r, assets)
        if rec:
            rec.update(prior_range(r.release, atr))
            atr_sessions.update(atr.index[atr.index < r.release][-20:])
            assert rec.get("atr_bp", 0) > 0
            for k in ("adverse", "favourable"):
                rec[k + "_atr"] = rec[k + "_bp"] / rec["atr_bp"]
            assert rec["favourable_bp"] >= max(0., -rec["bp60"])
            assert rec["adverse_bp"] >= max(0., rec["bp60"])
        if r.series in (FLASH, SVC, MFG):
            rec.update(zn_path(r, futures))
        paths.append(rec)
    x = pd.concat([x, pd.DataFrame(paths)], axis=1)
    daily = manufacturing_audit(x)
    x = x.merge(daily, on=["series", "release"], how="left", validate="one_to_one")
    x["cash_eligible"] = x.bp60.notna() & x.z.notna()
    x["lower_60"] = (x.bp60 < 0).where(x.cash_eligible)
    x["cash_status"] = np.select(
        [x.release < "2019-01-01", x.z.isna(), x.bp60.isna(), x.bp30.isna()],
        ["before cash coverage", "missing actual, consensus or SD", "no precise hour", "hour, no half-hour"],
        default="hour and half-hour")
    keep = ["series", "release", "time_ny", "source", "actual", "consensus", "error",
            "prior_n", "prior_sd", "z", "group", "cash_status", "cash_eligible", "lower_60"]
    x = x[keep + [k for k in x if k not in keep]]
    write(x, "events")
    write(atr.loc[sorted(atr_sessions)].rename_axis("day").reset_index(), "atr_sessions")
    return x


def stats(sample, measure="bp60", direction="lower", cutoff=1.):
    """Score ties as failures. Ordinary is symmetric and moves with each cut-off."""
    use = sample.loc[sample[measure].notna() & sample.z.notna()]
    out = dict(direction=direction, cutoff=cutoff, measure=measure, eligible=len(use))
    chosen = use.z <= -cutoff if direction == "lower" else use.z >= cutoff
    for name, idx in [("signal", chosen), ("ordinary", use.z.abs() < cutoff)]:
        y = use.loc[idx, measure]
        # ZN price rises when the implied rate falls. Never convert ticks to bp.
        positive = (direction == "higher") != measure.startswith("zn_ticks")
        hits = (y > 0) if positive else (y < 0)
        out[name + "_n"] = len(y)
        out[name + "_hits"] = int(hits.sum())
        out[name + "_rate"] = hits.mean()
        out[name + "_median"] = y.median() if len(y) else np.nan
        out[name + "_ties"] = int(y.eq(0).sum())
    return out


def comparisons(x):
    m = x.loc[x.series == MFG]
    recent = x.loc[x.release >= "2019-01-01"]
    services = recent.loc[recent.series == SVC]
    flash = recent.loc[recent.series == FLASH]
    early = m.loc[m.release < "2019-01-01"]
    records = [
        dict(scope="Frozen manufacturing", **stats(m)),
        dict(scope="Manufacturing pre-2019 cash", **stats(early)),
        dict(scope="Manufacturing pre-2019 ZN", **stats(early, "zn_ticks60")),
        dict(scope="2007–18 daily (weaker)", **stats(early, "daily_bp")),
        dict(scope="Services cash since 2019", **stats(services)),
        dict(scope="Services ZN, separate", **stats(services, "zn_ticks60")),
        dict(scope="Flash manufacturing cash since 2019", **stats(flash)),
        dict(scope="Flash manufacturing ZN, separate", **stats(flash, "zn_ticks60")),
        dict(scope="Mirror manufacturing", **stats(m, direction="higher")),
    ]
    assert [records[0][k] for k in ("signal_hits", "signal_n", "ordinary_hits",
                                    "ordinary_n")] == [9, 9, 34, 75]
    write(pd.DataFrame(records), "comparisons")
    fragility = []
    for label, frame in (("All timed", m[m.release >= "2019-01-01"]),
                         ("Omit 2019", m[m.release >= "2020-01-01"])):
        for cutoff in CUTOFFS:
            for measure in ("bp30", "bp60", "bp_close", "zn_ticks30", "zn_ticks60"):
                fragility.append(dict(scope=label, **stats(frame, measure, cutoff=cutoff)))
    write(pd.DataFrame(fragility), "fragility")


def controls(m):
    """One distinct ordinary date per miss, minimizing total absolute prior-week distance.

    Maximize matched cases within five basis points first. Resolve ties by proximity
    of release dates. Neither the tested one-hour return nor the close enters cost.
    """
    miss = m.loc[m.group == "Miss"].reset_index(drop=True)
    ordinary = m.loc[m.group == "Ordinary"].reset_index(drop=True)
    assert miss.week_bp.notna().all() and ordinary.week_bp.notna().all()
    gap = np.abs(miss.week_bp.to_numpy()[:, None] - ordinary.week_bp.to_numpy())
    elapsed = abs(pd.to_datetime(miss.release).to_numpy()[:, None]
                  - pd.to_datetime(ordinary.release).to_numpy()) / np.timedelta64(1, "D")
    cost = np.where(gap <= CALIPER_BP, gap + elapsed * 1e-8, 1e6)
    assignment = linear_sum_assignment(np.column_stack([cost, np.full((len(miss), len(miss)), 1e3)]))
    rows = []
    for i, j in zip(*assignment):
        selected = j < len(ordinary)
        rec = dict(matched=selected, gap_bp=gap[i, j] if selected else np.nan)
        for name, r in (("miss", miss.iloc[i]), ("ordinary", ordinary.iloc[j] if selected else None)):
            for k in ("release", "z", "week_bp", "week_to_year_end", "week_from_year_end", "bp60",
                      "lower_60", "adverse_bp", "favourable_bp", "atr_bp", "adverse_atr",
                      "favourable_atr"):
                rec[name + "_" + k] = r[k] if r is not None else None
        rows.append(rec)
    matched = pd.DataFrame(rows)
    assert matched.ordinary_release.dropna().is_unique
    assert matched.gap_bp.dropna().le(CALIPER_BP).all()
    write(matched, "matched")
    return matched


def today(x):
    """TradingView forecast for the publisher-confirmed date, FF historical error SD."""
    old = json.loads((DIR / "tv_current.json").read_text())
    raw = json.loads((DIR / CURRENT).read_text())
    assert raw["fetched"] >= old["fetched"]
    pinned = scan("schedule")
    chosen = pinned.loc[pinned.selected].iloc[0]
    t = pd.Timestamp(chosen.date_ny).tz_convert(NY)
    row, = [e for e in raw["events"] if str(e["id"]) == str(chosen.id)]
    assert row["title"] == "ISM Manufacturing PMI" and row["period"] == "Dec. 2026"
    assert row["country"] == "US" and pd.Timestamp(row["date"]).tz_convert(NY) == t
    assert row["actual"] is None and row["forecast"] is not None
    assert t.strftime("%F %R") == "2027-01-05 10:00"
    history = x.loc[x.series == MFG, "error"].dropna()
    sd = history.std(ddof=1)
    limit = Decimal(str(row["forecast"])) - Decimal(str(sd))
    print_cut = limit.quantize(Decimal("0.1"), rounding=ROUND_FLOOR)
    write(pd.DataFrame([dict(release_ny=t.isoformat(), release_sgt=t.tz_convert("Asia/Singapore").isoformat(),
                             source="TradingView", survey_utc=pd.Timestamp(raw["fetched"], unit="s",
                                                                        tz="UTC").isoformat(),
                             id=chosen.id, period=row["period"], consensus=row["forecast"],
                             error_source="ForexFactory", previous_n=len(history), previous_sd=sd,
                             unrounded_cut=float(limit), maximum_qualifying_print=float(print_cut),
                             archive=CURRENT_URL, schedule=chosen.calendar_transcription)]), "next")


def main():
    source_files()
    x = ledger()
    comparisons(x)
    m = x.loc[(x.series == MFG) & x.cash_eligible].copy()
    pairs = controls(m)
    today(x)
    chart(m, pairs)


if __name__ == "__main__":
    main()
