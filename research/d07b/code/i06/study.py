"""D07b item 6. Run from research/d07b after code/inputs_d07.py."""
from io import BytesIO

import numpy as np
import pandas as pd

from i06.inputs import OUT, acquire, d07, load_d07, policy, positioning, prices, receipts
from sources import END

TX_POINTS = 2 * 2 + 240 / 200
HORIZONS = {"tw20": ("end_20", "+20 %"), "twye": ("through_dec", "December %")}


def annual(index, year):
    """D07 Before 21 Dec. Offsets are observation counts on the given tape."""
    anchor = pd.Timestamp(year, 12, 21)
    i = index.searchsorted(anchor)
    last = index.searchsorted(pd.Timestamp(year + 1, 1, 1)) - 1
    assert 0 <= (index[i] - anchor).days <= 5 and 0 < i < last < i + 20
    assert index[i - 1].month == 12 and index[i + 19].month == 1
    return i - 1, last, i + 19


def exposures(actions, entry, end, marks):
    if entry.year < 2018:
        return "unknown", ""
    active = actions[actions.et.gt(marks[entry]) & actions.et.le(marks[end])
                     & actions.bias.ne("Bill")]
    return ("chip" if len(active) else "clear"), " ".join(active.day)


def observed(topic, px, scan, venue, acts, checks, gaps, data):
    """Reproduce the scan verbatim and test the pre-sample extension on the same clock."""
    _, early, latest = topic.seasonal(scan, venue)
    saved = pd.read_csv(BytesIO(d07("t02_events.csv")))
    saved = saved.loc[saved.context.eq("Before 21 Dec")].reset_index(drop=True)
    for day in ("pre", "through_dec", "end_20"):
        assert early[day].equals(pd.to_datetime(saved[day]))
    for key in ("w", "ma50", "ma200", "December %", "+20 %"):
        np.testing.assert_allclose(early[key], saved[key], atol=1e-8, rtol=1e-9)
    state = topic.c.fx.state(px)
    marks = pd.Series(topic.marks("TAIEX", px.index), index=px.index)
    rows = {k: [] for k in HORIZONS}
    calendar_diffs = []
    for year in range(1990, 2026):
        en, ye, jan = annual(px.index, year)
        entry = px.index[en]
        row = state.iloc[en]
        vi = annual(venue.index, year)
        if not px.index[[en, ye, jan]].equals(venue.index[list(vi)]):
            calendar_diffs.append(dict(year=year, entry=entry, year_end=px.index[ye],
                                       end_20=px.index[jan], venue_entry=venue.index[vi[0]],
                                       venue_year_end=venue.index[vi[1]], venue_end_20=venue.index[vi[2]]))
        for name, end in (("tw20", jan), ("twye", ye)):
            exit_day = px.index[end]
            assert entry not in gaps and exit_day not in gaps
            label, days = exposures(acts, entry, exit_day, marks)
            gross = 100 * (px.iat[end] / px.iat[en] - 1)
            if year >= 2011:
                ref = early.iloc[year - 2011]
                end_name, field = HORIZONS[name]
                assert entry == ref.pre and exit_day == ref[end_name]
                np.testing.assert_allclose(
                    [gross, row.fx_5d_pct, row.above_50, row.above_200],
                    [ref[field], ref.w, ref.ma50, ref.ma200], atol=1e-11)
                gross = ref[field]
            rows[name].append(dict(
                date=entry, entry=entry, exit=exit_day, era="main" if year >= 2011 else "pre",
                stratum=f"{end-en}d", gross=gross, cost=100*TX_POINTS/px.iat[en],
                w=row.fx_5d_pct, ma50=int(row.above_50), ma200=int(row.above_200),
                chip_status=label, controls_et=days, tape="Yahoo" if year >= 1997 else "TWSE archive"))
    panel = {k: pd.DataFrame(v) for k, v in rows.items()}
    assert panel["tw20"].entry.equals(panel["twye"].entry)
    checks.extend([("Replayed D07 early-entry windows", len(saved)),
                   ("Rows with at least one calendar difference", len(calendar_diffs))])
    pd.DataFrame(calendar_diffs).to_csv(OUT / "calendar_differences.csv", index=False)
    pd.DataFrame(checks, columns=["check", "n"]).to_csv(OUT / "coverage.csv", index=False)

    # The December 2026 window is open. Track what was known by the task cut.
    assert latest.pre == END and marks[END] < acts.et.iat[-1] <= pd.Timestamp("2026-12-21T03:00Z")
    current = dict(cash_cut_taipei=marks[END].tz_convert("Asia/Taipei"), cash=latest.level,
                   w_start=latest.w_start, w_pct=latest.w, m_pct=latest.m, rv_ratio=latest.rv,
                   mean50=latest.mean50, mean200=latest.mean200,
                   execution_bp=1e4*TX_POINTS/latest.level, **positioning(data, px))
    pd.DataFrame([current]).to_csv(OUT / "current.csv", index=False, float_format="%.10g")
    hit_days = set(" ".join(panel["tw20"].controls_et).split())
    subset = acts.loc[acts.day.isin(hit_days) | acts.day.eq(str(END.date()))].copy()
    assert set(subset.loc[subset.clock.eq("FR"), "day"]) == hit_days
    for docs in subset.loc[subset.clock.eq("FR"), "docs"]:
        assert docs.split()[0] + ".md" in data
    subset[["et", "taipei", "bias", "description", "clock", "docs", "news_times_et"]].to_csv(
        OUT / "chip_clocks.csv", index=False)
    return panel


def alternatives(px, all_entries, widths, first_year):
    """Allow any documentable start except a true entry. Match length before calendar."""
    start = px.index
    keep = ((start.year >= first_year) & (start.year <= 2025) & ~start.isin(all_entries))
    controls = []
    for s in sorted(widths):
        h = int(s[:-1])
        locs = np.flatnonzero(keep)
        assert locs[-1] + h < len(px)
        dates = start[locs]
        a, b = px.iloc[locs].values, px.iloc[locs+h].values
        controls.append(pd.DataFrame(dict(
            date=dates, entry=dates, exit=start[locs+h], era=np.where(dates.year < 2011, "pre", "main"),
            stratum=s, gross=100*(b/a-1), cost=100*TX_POINTS/a)))
    return pd.concat(controls, ignore_index=True)


def assemble():
    topic, src = load_d07()
    data, rows = acquire()
    px, scan, venue, checks, gaps = prices(data, rows, src)
    acts = policy(data)
    panel = observed(topic, px, scan, venue, acts, checks, gaps, data)
    receipts(rows)
    return px, panel


def run():
    from inference import evaluate, publish
    px, panel = assemble()
    results = []
    for base, ev in panel.items():
        when = "through +20" if base == "tw20" else "through December"
        for key, label in [("", "all"), ("_chip", "chip"), ("_clear", "clear")]:
            chosen = ev.loc[ev.chip_status.eq(label)] if key else ev
            null = alternatives(px, ev.date, set(chosen.stratum), 2018 if key else 1990)
            results.append(evaluate(
                base + key, chosen.reset_index(drop=True), null, direction=1,
                unit="%", lag_days=45,
                description=f"Long TAIEX from before 21 Dec {when}, {label}"))
    return publish("i06", results)


if __name__ == "__main__":
    print(run().to_string(index=False))
