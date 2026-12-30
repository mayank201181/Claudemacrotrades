"""Verify supplemental inputs and calendar prints, independent of the forecast tests.

Normal replay uses only the committed ledgers. To refresh the cross-check against
the pinned Eurostat mirror, add --verify-source and install pyarrow.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
INPUTS, TABLES = ROOT / "inputs", ROOT / "tables"
VINTAGE = "2026-10-16T21:00:00Z"
EVENT_CODES = {"TOTAL": "ea", "TOT_X_NRG_FOOD": "ec"}
CUTOFF = pd.Timestamp("2026-12-27T00:17:00Z")


def save(df, name):
    df.to_csv(TABLES / f"euro_{name}.csv", index=False, float_format="%.10g",
              date_format="%Y-%m-%dT%H:%M:%SZ")


def timing(inputs, events):
    cross = inputs.rename(columns={"time_utc": "available_utc"}).copy()
    cross["release"] = cross.series.str.split("_").str[0].replace({"core": "ec"})
    both = cross.series.isin(["ea_gas", "ea_pump", "ea_pump_first"])
    cross = pd.concat([cross, cross[both].assign(release="ec")], ignore_index=True)
    cross = cross.merge(events[["release", "period", "time_utc"]], on=["release", "period"],
                        how="left", validate="many_to_one")
    cross["lead_hours"] = (cross.time_utc - cross.available_utc).dt.total_seconds() / 3600
    cross["timely"] = cross.lead_hours > 0
    cross["late"] = cross.lead_hours <= 0
    cross["no_clock"] = cross.time_utc.isna()
    assert (cross[["late", "timely", "no_clock"]].sum(axis=1) == 1).all()
    cross["hours_if_used"] = cross.lead_hours.where(cross.timely)
    out = cross.groupby(["release", "series", "vintage"], as_index=False).agg(
        start=("period", "min"), end=("period", "max"), total=("period", "size"),
        no_clock=("no_clock", "sum"), late=("late", "sum"), timely=("timely", "sum"),
        shortest_hours=("hours_if_used", "min"), median_hours=("hours_if_used", "median"))
    assert out.timely.add(out.late).add(out.no_clock).eq(out.total).all()
    save(out, "timing")
    # A row may exist in the input ledger and still be unavailable at the flash.
    assert set(cross.loc[cross.late, "series"]) <= {"ea_unrounded_first"}
    return cross


def arithmetic(inputs, clocks, indices):
    prices = pd.read_csv(TABLES / "euro_energy.csv")
    energy = prices.merge(inputs, on=["series", "period", "source"], validate="one_to_one")
    assert len(energy) == len(prices)
    calculated = np.where(energy.change_type == "pct", (energy.current / energy.previous - 1) * 100,
                          energy.current - energy.previous)
    np.testing.assert_allclose(calculated, energy.actual, rtol=1e-7, atol=2e-7)
    pump = energy.series.str.contains("pump")
    last = pd.to_datetime(energy.last_observation, utc=True)
    assert (last.dt.day <= np.where(pump, 14, 24)).all()
    earliest = last + pd.to_timedelta(np.where(pump, 10, 1), unit="D")
    assert energy.time_utc.ge(earliest).all()
    for name, months in [("ch_rent", [2, 5, 8, 11]), ("ch_tariff", [1])]:
        month = inputs.period.str[-2:].astype(int)
        assert inputs.loc[inputs.series.eq(name) & ~month.isin(months), "actual"].eq(0).all()

    h = indices.copy()
    h["series"] = h.series + "_unrounded" + np.where(h.version == "revised", "", "_first")
    gap = (h.numerator / h.denominator - 1) * 100 - h.final_rate
    np.testing.assert_allclose(gap, h.fraction_pp, rtol=1e-7, atol=2e-7)
    assert (h.same_tenth == gap.abs().lt(.05)).all()
    active = h[h.same_tenth].merge(inputs[inputs.series.str.contains("unrounded")],
                                   on=["series", "period"], validate="one_to_one", how="outer")
    assert active.available_utc.eq(active.time_utc).all()
    np.testing.assert_allclose(active.fraction_pp, active.actual)
    # Sensitivity to recording each index to the nearest hundredth.
    # These extrema allow independent rounding, ignoring the published tenth.
    stamps = clocks.loc[clocks.series.str.contains("unrounded"),
                        ["series", "period", "time_utc", "timely"]]
    x = h.merge(stamps, how="left",
                on=["series", "period"], validate="one_to_one")
    x["rate"] = 100 * (x.numerator / x.denominator - 1)
    x["low_yoy"] = 100 * ((x.numerator-.005)/(x.denominator+.005) - 1)
    x["high_yoy"] = 100 * ((x.numerator+.005)/(x.denominator-.005) - 1)
    x["may_cross_tenth"] = ((x.low_yoy <= x.final_rate-.05) | (x.high_yoy >= x.final_rate+.05))
    x["may_reverse_sign"] = ((x.low_yoy <= x.final_rate) & (x.high_yoy >= x.final_rate))
    save(x.loc[x.same_tenth, ["series", "period", "prior", "version", "available_utc", "time_utc",
                              "timely", "final_rate", "rate", "low_yoy", "high_yoy",
                              "may_cross_tenth", "may_reverse_sign"]].rename(
                                  columns={"time_utc": "target_utc"}), "precision")


def pair_inputs(clocks):
    """Compare signs without looking at any forecast, CPI outcome or threshold."""
    keys = ["series", "period", "time_utc"]
    items = keys + ["available_utc", "actual", "vintage", "source"]
    c = clocks[clocks.timely & ((clocks.release != "ec") | clocks.series.str.startswith("core_"))]
    c = c[items]
    primary = c[c.series.str.endswith("_first")].copy()
    primary["series"] = primary.series.str.removesuffix("_first")
    paired = primary.merge(c, on=keys, suffixes=("_early", "_audit"), validate="one_to_one")
    paired["early_minus_audit"] = paired.actual_early - paired.actual_audit
    paired["opposite_sign"] = (paired.actual_early * paired.actual_audit < 0)
    save(paired.sort_values(["series", "period"]), "vintage_deltas")


def pair_surveys(events):
    """Check whether separate archives share a pre-flash quote on the same dates."""
    data = pd.concat([pd.read_csv(INPUTS / fn)
                      for fn in ("poll_vintages.csv", "euro_poll_vintages.csv")], ignore_index=True)
    for col in ("time_utc", "observed_utc"):
        data[col] = pd.to_datetime(data[col], format="mixed", utc=True)
    valid = data.actual.isna() & data.consensus.notna() & data.observed_utc.lt(data.time_utc)
    data = data[valid & data.observed_utc.le(CUTOFF)].sort_values("observed_utc")
    keys = ["release", "time_utc"]
    data = data.drop_duplicates(keys + ["provider", "observed_utc"])
    targets = events.set_index(keys).period
    clocks = events[events.release.isin(["es", "fr", "de"])].pivot(
        index="period", columns="release", values="time_utc")
    rows = []
    for (key, stamp), group in data.groupby(keys):
        if group.provider.nunique() < 2:
            continue
        period = targets[key, stamp]
        leaders = clocks.loc[period]
        assert leaders.notna().all() and leaders.max() < stamp
        shared = group.groupby("provider").consensus.last().nunique() == 1
        for provider, obs in group.groupby("provider"):
            first, last = obs.iloc[0], obs.iloc[-1]
            changed = obs[obs.consensus.ne(first.consensus)]
            change_time = changed.observed_utc.min()
            rows.append(dict(release=key, period=period, target_utc=stamp, provider=provider,
                             first_leader_utc=leaders.min(), last_leader_utc=leaders.max(),
                             first_seen=first.consensus, first_utc=first.observed_utc,
                             first_different_utc=change_time, last_seen=last.consensus,
                             last_utc=last.observed_utc, providers_agree_at_last=shared,
                             first_file=first.file,
                             first_different_file=changed.file.iloc[0] if not changed.empty else None,
                             last_file=last.file))
    save(pd.DataFrame(rows), "survey_overlap")


def original_fpd():
    source = pd.read_csv(INPUTS / "euro_sources.csv").set_index("id").loc["FPD"]
    path = ROOT / ".cache" / "europe" / source.file
    if not path.exists():
        import requests
        r = requests.get(source.url, timeout=90)
        r.raise_for_status()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(r.content)
    if hashlib.sha256(path.read_bytes()).hexdigest() != source.sha256:
        raise ValueError("Changed prc_hicp_fpd mirror")
    f = pd.read_parquet(path)
    f = f.loc[f.coicop.isin(EVENT_CODES)].copy()
    f["period"] = f.month.dt.strftime("%Y-%m")
    f["release_code"] = f.coicop.map(EVENT_CODES)
    f["vintage_utc"] = VINTAGE
    return f.rename(columns={"release": "stage", "value": "fpd_actual", "release_code": "release"})


def prints(events, indices, verify_source):
    keys = ["release", "period", "stage"]
    fields = keys + ["coicop", "flag", "vintage_utc", "fpd_actual"]
    if verify_source:
        f = original_fpd()[fields]
    else:
        f = pd.read_csv(TABLES / "euro_fpd.csv", usecols=fields)[fields]
    flashes = events[events.release.isin(EVENT_CODES.values())].copy()
    flashes["stage"] = "FLS"
    finals = indices[indices.version == "revised"].rename(columns={
        "period": "target_period", "prior": "period", "available_utc": "time_utc",
        "series": "release", "final_rate": "actual"}).copy()
    finals["release"] = finals.release.replace({"core": "ec"})
    finals["source"] = finals.source.str.split("+", regex=False).str[-1]
    finals["stage"] = "FIN"
    columns = keys + ["time_utc", "source", "actual"]
    refs = pd.concat([flashes[columns], finals[columns]], ignore_index=True)
    pairs = refs.merge(f, on=keys, validate="one_to_one")
    pairs["fpd_minus_calendar_pp"] = (pairs.fpd_actual - pairs.actual).round(5)
    assert pairs.time_utc.lt(pd.Timestamp(VINTAGE)).all()
    assert pairs.stage.eq("FLS").sum() == 18
    assert pairs.loc[pairs.stage.eq("FLS"), "fpd_minus_calendar_pp"].eq(0).all()
    save(pairs.sort_values(["stage", "release", "period"]), "fpd")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-source", action="store_true")
    args = parser.parse_args()
    inputs = pd.read_csv(INPUTS / "euro_features.csv")
    inputs["time_utc"] = pd.to_datetime(inputs.time_utc, utc=True)
    assert inputs.time_utc.le(CUTOFF).all()
    assert not inputs.duplicated(["series", "period"]).any()
    assert inputs.actual.notna().all() and inputs.consensus.isna().all()
    sources = set(pd.read_csv(INPUTS / "euro_sources.csv").id)
    assert all(set(row.split("+")) <= sources for row in inputs.source)
    events = pd.read_csv(INPUTS / "events.csv",
                         usecols=["release", "period", "time_utc", "actual", "source"])
    events["time_utc"] = pd.to_datetime(events.time_utc, utc=True)
    indices = pd.read_csv(TABLES / "euro_unrounded.csv")
    indices["available_utc"] = pd.to_datetime(indices.available_utc, utc=True)
    clocks = timing(inputs, events)
    arithmetic(inputs, clocks, indices)
    pair_inputs(clocks)
    pair_surveys(events)
    prints(events, indices, args.verify_source)
    print(f"Checked {len(inputs)} unique pre-cutoff inputs. "
          f"Target clock exclusions: {clocks.late.sum()} late and {clocks.no_clock.sum()} unmatched.")


if __name__ == "__main__":
    main()
