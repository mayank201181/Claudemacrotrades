"""D07 topic 5. Rebuild from research/d07 with python code/t05.py after shared markets."""
from collections import OrderedDict

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import t05_inputs as src
from common import (BRICK, GREY, INK, NAVY, TEAL, finish, fmt, nearest, price, publish, record,
                    split, states, table)
from sources import CODE, END, OUTPUT

T = 5
TITLE = "Oil export attacks and late-December EIA reports"
HORIZONS = [1, 5, 20]
OUT = [f"+{n}" for n in HORIZONS]
POS = ["report", "released", "net", "pctile", "change"]
TIME = ("Last observed Brent close before the located report to first, fifth and twentieth "
        "affected closes, cumulative %. Event labels give the first close. Day-only news uses "
        "that date or the next observed session. Timed news at or after 14:30 NY moves to "
        "the next session. Net is NYMEX Brent managed money. WTI ranks are in the oil audit.")
EIA_TIME = ("WPSR releases on 18–31 December 2011–25. D0 is the return in % from the preceding "
            "observed close to the issue-date close. The inferred 29 Dec 2025 release falls after the mark. "
            "Next is the separate D0 to following session return. Each asset uses its own NYMEX managed money.")


def markets():
    px = {a: price(a) for a in ["Brent", "WTI"]}
    panel = {a: states(a) for a in px}
    tape = pd.read_csv(OUTPUT / "positions.csv", parse_dates=POS[:2])
    tape = tape.loc[tape.asset.eq("WTI"), POS + ["rank_n"]]
    tape = tape.set_index("released", verify_integrity=True, drop=False)
    # A UK-trading day can lack a US oil mark. Query WTI report dates directly
    # on the Brent clock and test the common dates against the shared WTI state.
    for asset, z in panel.items():
        assert px[asset].index.max() == END
        f = tape.reindex(z.index - pd.Timedelta(days=1), method="ffill")
        f.index = z.index
        assert (f.released.isna() | f.released.lt(z.index)).all()
        if asset == "WTI":
            np.testing.assert_allclose(f.pctile, z.pctile, equal_nan=True)
        panel[asset] = z.join(f.add_prefix("wti_"))
    assert tape.released.max() == END
    return px, panel, tape.iloc[-1]


def path(px, pre_idx):
    """Convention +h is the h-th close after entry. Also give D0+h for an alternate clock."""
    base = px.iloc[pre_idx]
    t0 = px.index[pre_idx]
    rec = {}
    first = np.sign(px.iloc[pre_idx+1] - base)
    for h in HORIZONS:
        j = pre_idx + h
        valid = j < len(px)
        rec[f"end{h}"] = px.index[j] if valid else pd.NaT
        rec[f"px{h}"] = px.iloc[j] if valid else np.nan
        rec[f"+{h}"] = 100 * (rec[f"px{h}"] / base - 1)
        rec[f"D0_plus{h}_day"] = px.index[j+1] if j+1 < len(px) else pd.NaT
        rec[f"D0_plus{h}"] = 100 * (px.iloc[j+1] / base - 1) if j+1 < len(px) else np.nan
        if h == 1:
            continue
        rec[f"first_to_{h}"] = 100 * (rec[f"px{h}"] / rec["px1"] - 1)
        for label in ["held", "unbroken", "full"]:
            rec[f"{label}{h}"] = np.nan
        if valid and first:
            signed = first * (px.iloc[pre_idx+1:j+1] - base)
            rec[f"held{h}"] = int(signed.iloc[-1] > 0)
            rec[f"unbroken{h}"] = int(signed.gt(0).all())
            rec[f"full{h}"] = int(signed.iloc[-1] >= signed.iloc[0])
            assert rec[f"unbroken{h}"] <= rec[f"held{h}"] >= rec[f"full{h}"]
    assert t0 < rec["end1"] <= END
    return rec


def episodes(news, px, z):
    """One price path per first affected session."""
    rows = []
    positions = px.index.searchsorted(news.eligible)
    assert (positions > 0).all() and (positions < len(px)).all()
    for j, batch in news.groupby(positions, sort=True):
        entry, d0 = px.index[j-1], px.index[j]
        state = z.loc[entry]
        assert state.pre == entry and state.wti_released < entry and state.released < entry
        assert (batch.eligible > entry).all() and (batch.eligible <= d0).all()
        assert batch.date.le(d0).all() and state.wti_rank_n >= 150
        vals = state.to_dict()

        def identity(field):
            return " + ".join(dict.fromkeys(batch[field]))

        vals.update(event=d0, news_date=batch.date.min(), context=identity("place"),
                    keys=" ".join(batch.key), kinds=identity("kind"), region=identity("region"),
                    scopes=identity("scope"), clock_NY=" ".join(t for t in batch.clock_NY if t),
                    timed=batch.timed.all(), weekend_or_timed=(batch.timed | batch.date.dt.weekday.ge(5)).all(),
                    quarantined=batch.metadata_flag.any(), flow=batch.flow.any(), pre_index=j-1,
                    reports=len(batch), **path(px, j-1))
        rows.append(vals)
    result = pd.DataFrame(rows)
    assert result.pre.is_unique and (result.event == result.end1).all()
    result["since_previous"] = result.pre_index.diff()
    result["wti_age_days"] = (result.pre - result.wti_report).dt.days
    return result


def release_panel(calendar, asset, z):
    rows = []
    for day, item in calendar.iterrows():
        pre = item[asset + "_pre"]
        state = z.loc[pre].to_dict()
        assert pre < day < item[asset + "_next_day"] <= END
        state.update(event=day, context=f"{day.day_name()[:3]} · week to {item.week_ending:%d %b}",
                     week_ending=item.week_ending, first_week=item.early,
                     non_wed=item.non_wed, commercial_mmbbl=item.commercial_mmbbl,
                     PADD3_mmbbl=item.PADD3_mmbbl, volume_ratio=item[asset + "_vol_ratio"],
                     D0=item[asset + "_D0"], Next=item[asset + "_next"],
                     after_close=item.late_clock, first_affected=item[asset + "_first_affected"],
                     commercial_surprise=item.commercial_surprise,
                     next_day=item[asset + "_next_day"])
        rows.append(state)
    return pd.DataFrame(rows)


def mm_frames(frame, target):
    z, ref = frame.copy(), target.copy()
    for c in POS:
        z[c], ref[c] = z["wti_" + c], ref["wti_" + c]
    return z, ref


def register(reports, calendar, px, panel):
    base = episodes(reports[reports.scope.eq("direct")], px["Brent"], panel["Brent"])
    wider = episodes(reports[~reports.scope.eq("transit")], px["Brent"], panel["Brent"])
    extra = wider[~wider.pre.isin(base.pre)].copy()
    sea = episodes(reports[reports.scope.eq("transit")], px["Brent"], panel["Brent"])
    assert set(wider.pre) == set(base.pre) | set(extra.pre)
    assert set(sea.event.dt.year) == {2024}
    ref = panel["Brent"].iloc[-1]
    labels = [(base, "Brent · export facilities", "Export infrastructure reports including Abqaiq."),
              (extra, "Brent · additional claims and alerts",
               "Additional attacker claims and upgraded alerts, omitting days already in the main set."),
              (sea, "Brent · 2024 Red Sea shipping",
               "Separate Red Sea and adjacent maritime reports including attempted tanker attacks.")]
    for frame, label, why in labels:
        record(T, "Brent", frame, ref, OUT, why + " " + TIME, label=label)
    brent_wti, wti_target = mm_frames(base, ref)
    ranked = [nearest(brent_wti, wti_target, OUT).assign(comparison="Brent with WTI MM")]
    separate = [split(brent_wti, OUT).assign(comparison="Brent with WTI MM")]
    eia = {}
    for asset in ["WTI", "Brent"]:
        z = panel[asset]
        d = release_panel(calendar, asset, z)
        eia[asset] = d
        record(T, asset, d, z.iloc[-1], ["D0", "Next"], EIA_TIME, label=asset + " · EIA 18–31 Dec")
        for flag, days in [(True, "18–24"), (False, "25–31")]:
            period, label = d[d.first_week == flag], f"{asset} EIA {days} Dec"
            subset = nearest(period, z.iloc[-1], ["D0", "Next"])
            ranked.append(subset.assign(comparison=label))
            separate.append(split(period, ["D0", "Next"]).assign(comparison=label))
    pd.concat(separate, ignore_index=True).to_csv(CODE / "t05_extra_splits.csv", index=False,
                                                  float_format="%.10g")
    additional = pd.concat(ranked, ignore_index=True)
    additional.to_csv(CODE / "t05_extra_nearest.csv", index=False, date_format="%Y-%m-%d",
                      float_format="%.10g")
    return base, wider, extra, sea, eia, additional


def cuts(x):
    p, w = x.wti_pctile, x.w
    assert p.notna().all() and w.notna().all()
    cohorts = OrderedDict([("All", x), ("Prior five up", x[w > 0]), ("Prior five down", x[w < 0]),
                           ("Prior five flat", x[w == 0])])
    groups = [("≤10", p <= 10), ("≤25", p <= 25), ("25–75", (p > 25) & (p <= 75)),
              (">75", p > 75), ("≤50", p <= 50), (">50", p > 50)]
    for label, mask in groups:
        cohorts["WTI " + label] = x[mask]
        for sign, prior in [("up", w > 0), ("down", w < 0), ("flat", w == 0)]:
            cohorts[f"WTI {label} · prior {sign}"] = x[mask & prior]
    return cohorts


def stats(sample, label, series):
    for n in HORIZONS:
        h = f"+{n}"
        start = series["+1"]
        d = series[h].dropna()
        row = dict(sample=sample, bucket=label, horizon=n, n=len(d), up=d.gt(0).sum(),
                   flat=d.eq(0).sum(), median=d.median(), mean=d.mean(), q25=d.quantile(.25),
                   q75=d.quantile(.75))
        if n != 1:
            for side, mask in [("all", start.ne(0)), ("up", start.gt(0)), ("down", start.lt(0))]:
                y = series.loc[mask & series[h].notna()]
                row[side + "_n"] = len(y)
                row[side + "_first_to_end_median"] = y[f"first_to_{n}"].median()
                for metric in ["held", "full", "unbroken"]:
                    row[side + "_" + metric] = y[f"{metric}{n}"].sum()
                    assert y[f"{metric}{n}"].count() == len(y)
        yield row


def breakdown(x, wide, added, sea):
    cells = []
    for label, series in [("Core", x), ("With claims and updates", wide), ("Claims and updates", added),
                          ("Red Sea 2024", sea)]:
        for name, row in cuts(series).items():
            cells.extend(stats(label, name, row))
    controls = OrderedDict([
        ("All", x), ("Through 2025", x[x.event.dt.year <= 2025]),
        ("2026", x[x.event.dt.year == 2026]), ("Colombia", x[x.region.eq("Colombia")]),
        ("Russia and CPC only", x[x.region.eq("Russia")]),
        ("Gulf producers only", x[x.region.eq("Gulf")]),
        ("Outside Colombia", x[x.region.ne("Colombia")]),
        ("Excluding Abqaiq", x[~x.kinds.eq("plant")]),
        ("Lines only", x[x.kinds.eq("line")]), ("Terminals only", x[x.kinds.eq("terminal")]),
        ("Anchored or docked only", x[x.kinds.eq("anchor")]),
        ("Reported flow hit", x[x.flow]), ("No same-day hit to flows specified", x[~x.flow]),
        ("Time available", x[x.timed]), ("Time or weekend", x[x.weekend_or_timed]),
        ("Omit archive quarantine flags", x[~x.quarantined]),
        ("WTI snapshot ≤10 days old", x[x.wti_age_days <= 10]),
        ("First after ≥5 sessions", x[x.since_previous.fillna(np.inf) >= 5]),
        ("First after ≥20 sessions", x[x.since_previous.fillna(np.inf) >= 20]),
        ("Same month through +5", x[x.pre.dt.to_period("M") == x.end5.dt.to_period("M")]),
        ("First close higher", x[x["+1"] > 0]), ("First close lower", x[x["+1"] < 0]),
        ("Add claim and alert dates", wide), ("2024 shipping only", sea)])
    for name, row in controls.items():
        cells.extend(stats("Checks", name, row))
    for label, subset in controls.items():
        if label == "2024 shipping only":
            continue
        mask = (subset.w > 0) & (subset.wti_pctile <= 25)
        cells.extend(stats("WTI ≤25 and Brent up", label, subset[mask]))
    pd.DataFrame(cells).to_csv(CODE / "t05_conditioning.csv", index=False, float_format="%.9g")
    return controls


def matched_bars(x, px):
    """Check on an overlapping nearby series. Strictly require the same sequence of dates."""
    other = price("BrentAlt")
    rows = []
    for r in x.itertuples(index=False):
        ix = px.index[r.pre_index:r.pre_index + 21]
        if len(ix) != 21 or not ix.equals(other.loc[ix[0]:ix[-1]].index):
            continue
        rec = dict(event=r.event, pre=r.pre, context=r.context)
        for h in HORIZONS:
            rec[f"base_{h}"] = 100 * (px[ix[h]] / px[ix[0]] - 1)
            rec[f"alt_{h}"] = 100 * (other[ix[h]] / other[ix[0]] - 1)
            rec[f"end{h}"] = ix[h]
        rows.append(rec)
    df = pd.DataFrame(rows)
    df.to_csv(CODE / "t05_matched.csv", index=False, float_format="%.9g", date_format="%Y-%m-%d")
    return df


def adverse_clock(x, px):
    """The Friday Saudi story explicitly dated the hit to Thursday."""
    item = x.loc[x["keys"].eq("F9759757")].iloc[0]
    assert item.news_date == pd.Timestamp("2026-09-11") and item.pre == pd.Timestamp("2026-09-10")
    ix = px.index.get_loc(item.pre) - 1
    before = path(px, ix)
    return item, px.index[ix], before


def qret(v):
    return "—" if pd.isna(v) else fmt(v) + "%"


def clock_date(v):
    return "—" if pd.isna(v) else str(pd.Timestamp(v).date())


def ratio(x, key):
    n = x[key].count()
    return f"{int(x[key].sum())}/{n}" if n else "—"


def ups(r):
    return f"{r.gt(0).sum()}/{r.count()}" if r.count() else "—"


def med(r):
    return f"{qret(r.median())} ({r.count()})" if r.count() else "— (0)"


def triplet(x):
    counts = x[OUT].count()
    if counts.nunique() == 1:
        return " / ".join(fmt(x[k].median()) for k in OUT) + f" ({counts.iloc[0]})"
    return " / ".join(f"{fmt(x[k].median())} ({counts[k]})" for k in OUT)


def table_held(cohorts):
    return table(["Selection", "+1 / +5 / +20 % (n)", "+1 up", "+5 up", "Sign +5", "Sign +20",
                  "Whole move +5", "Whole move +20"],
                 [[name, triplet(g), ups(g["+1"]), ups(g["+5"]), ratio(g, "held5"),
                   ratio(g, "held20"), ratio(g, "full5"), ratio(g, "full20")]
                  for name, g in cohorts.items()])


def eia_periods(z):
    """Calendar subperiods, not inferred Wednesdays. Keep the release-period alternatives separate."""
    early, late = z[z.first_week], z[~z.first_week]
    return OrderedDict([
        ("All releases", z), ("18–24 Dec", early), ("25–31 Dec", late),
        ("18–24 · prior five up", early[early.w > 0]),
        ("18–24 · prior five down", early[early.w < 0]),
        ("25–31 · prior five up", late[late.w > 0]),
        ("25–31 · prior five down", late[late.w < 0]),
        ("18–24 · WTI rank ≤10", early[early.wti_pctile <= 10]),
        ("18–24 · WTI rank ≤10 and prior five up", early[(early.wti_pctile <= 10) & (early.w > 0)]),
        ("25–31 · WTI rank ≤10", late[late.wti_pctile <= 10]),
        ("25–31 · WTI rank ≤10 and prior five up", late[(late.wti_pctile <= 10) & (late.w > 0)]),
        ("18–24 · WTI rank >10", early[early.wti_pctile > 10]),
        ("25–31 · WTI rank >10", late[late.wti_pctile > 10]),
        ("18–24 · Wed", early[~early.non_wed]), ("25–31 · Wed", late[~late.non_wed]),
        ("25–31 · other weekdays", late[late.non_wed]),
        ("22–24 · last three calendar days", early[early.event.dt.day >= 22]),
        ("Commercial draw", z[z.commercial_mmbbl < 0]),
        ("Commercial build", z[z.commercial_mmbbl > 0]),
        ("Gulf Coast draw", z[z.PADD3_mmbbl < 0]),
        ("Gulf Coast build", z[z.PADD3_mmbbl > 0])])


def calendar_controls(px, issue_dates, eia):
    """Non-release days in the identical calendar bands and first-half December issues."""
    assert all(item in issue_dates for item in eia.index)
    out = []
    for a, prices in px.items():
        d = prices.index
        dec = (d.year >= 2011) & (d.year <= 2025) & (d.month == 12)
        for name, take in [("1–17 Dec WPSR", dec & (d.day < 18) & d.isin(issue_dates)),
                           ("18–24 Dec other", dec & (d.day >= 18) & (d.day < 25) & ~d.isin(issue_dates)),
                           ("25–31 Dec other", dec & (d.day >= 25) & ~d.isin(issue_dates))]:
            idx = np.flatnonzero(take)
            assert not d[idx].isin(eia.index).any()
            for j in idx:
                out.append(dict(asset=a, sample=name, pre=d[j-1], event=d[j],
                                D0=100*(prices.iloc[j] / prices.iloc[j-1] - 1)))
    data = pd.DataFrame(out)
    data.to_csv(CODE / "t05_calendar_controls.csv", index=False, date_format="%Y-%m-%d",
                float_format="%.10g")
    return data


def forecasts(data):
    rows = []
    for prefix, asset in [("commercial", "Crude"), ("gasoline", "Gasoline"), ("distillates", "Distillates")]:
        g = data[data[prefix + "_surprise"].notna()]
        assert g[prefix + "_surprise"].ne(0).all()
        for early, days in [(True, "18–24"), (False, "25–31")]:
            group = g[g.early.eq(early)]
            for tight, label in [(True, "Lower"), (False, "Higher")]:
                p = group[group[prefix + "_surprise"].lt(0).eq(tight)]
                w, b = p.WTI_first_affected, p.Brent_first_affected
                rows.append([asset, days, label, med(w), ups(w), med(b), ups(b)])
    return table(["Stocks", "Dec", "Vs forecast", "WTI (n)", "Up", "Brent (n)", "Up"], rows)


def eia_note(eia, data, controls, ranking, inventory):
    wt, bz = [eia_periods(eia[a]) for a in ("WTI", "Brent")]
    comparison = []
    for name, g in wt.items():
        b = bz[name]
        comparison.append([name, med(g.D0), ups(g.D0), med(g.Next), med(b.D0), ups(b.D0), med(b.Next)])
    for name in controls["sample"].unique():
        sub = controls[controls["sample"] == name]
        g, b = [sub[sub.asset == a] for a in ("WTI", "Brent")]
        comparison.append([name, med(g.D0), ups(g.D0), "—", med(b.D0), ups(b.D0), "—"])
    stats_table = table(["2011–25", "WTI D0 (n)", "Up", "WTI Next (n)", "Brent D0 (n)", "Up",
                         "Brent Next (n)"], comparison)
    analogues, check = [], []
    for active, days in [(True, "18–24"), (False, "25–31")]:
        p = data[data.early == active]
        for k, label in [("WTI_D0", "WTI nearby"), ("WTI_spot", "EIA Cushing spot"),
                         ("WTI_1", "EIA 1st future"), ("WTI_2", "EIA 2nd future")]:
            g = p[k].dropna()
            check.append([days, label, med(g), ups(g), qret(g.min()), qret(g.max())])
        for a in ("WTI", "Brent"):
            sample = ranking[ranking.comparison.eq(f"{a} EIA {days} Dec")]
            analogues.append([a, days, med(sample.D0), ups(sample.D0), med(sample.Next),
                              ", ".join(sample.event.dt.strftime("%Y-%m-%d"))])
    e = data[data.early]
    l = data[~data.early]
    late_issue = data[data.late_clock].iloc[0]
    assert late_issue.WTI_pre == late_issue.Brent_pre == pd.Timestamp("2025-12-26")
    assert late_issue.WTI_next_day == late_issue.Brent_next_day == pd.Timestamp("2025-12-30")
    assert inventory["change"] < 0 and inventory["gap"] < 0
    count_draws = lambda x: f"{(x < 0).sum()}/{x.count()}"
    return f"""## EIA releases around Christmas

[Issue dates and endpoints](t05_calendar.csv) · [Other December sessions](t05_calendar_controls.csv) · [EIA archive](https://www.eia.gov/petroleum/supply/weekly/archive/) · [Release schedule](https://www.eia.gov/petroleum/supply/weekly/schedule.php)

**23 and 30 December 2026** follow the normal Wednesday schedule at **10:30 New York / 23:30 Singapore**. The [16 December update](https://www.eia.gov/dnav/pet/hist/RCLC1d.htm) listed 23 December next. EIA posted no December exceptions as of the scan. A late federal closure notice could alter those times.

**The latest draw coincided with Gulf headlines.** [EIA on 16 December](https://www.eia.gov/petroleum/supply/weekly/archive/2026/2026_12_16/wpsr_2026_12_16.php) reported a {abs(inventory["change"]):.3f} million barrel weekly commercial draw to {inventory["stock"]:.3f} million for 11 December. That leaves stocks {abs(inventory["gap"]):.1f}% below the {inventory["avg"]:.3f} million mean for the Friday nearest 11 December in 2021–25 (n=5). WTI gained {inventory["wti"]:.2f}% from the 15 to 16 December close. The [Capital Futures calendar archive](t05_sources.csv) at {inventory["clock"]:%H:%M} New York on 18 December showed a +{inventory["forecast"]:.3f} million forecast for the 16 December issue and a blank forecast for 23 December. That is a retrospective comparison.

I matched the 18–31 December calendar window to all {len(data)} issues in 2011–25 and verified each date in its archived edition. {int(data.non_wed.sum())}/{len(data)} were outside Wednesday, including Monday 29 December 2025 before the Wednesday 31 December issue. **D0** runs from the preceding observed close to the release-day close, including the overnight move. **Next** runs from that close to the next session. Both show medians and sample sizes. The two prior-week splits use each instrument’s own five-session change through entry. The WTI percentile uses the public managed-money report at entry. The final three control rows use the preceding close to the named day’s close.

{stats_table}

Only {len(wt["18–24 · WTI rank ≤10 and prior five up"])} pre-Christmas releases paired a rising WTI price with a bottom-decile net. The weekly price condition needs rechecking at the 22 December close.

### Inventory and liquidity

The original [table 4 issue files](t05_sources.csv) showed weekly commercial crude draws excluding the SPR on **{count_draws(e.commercial_mmbbl)}** releases on 18–24 December and **{count_draws(l.commercial_mmbbl)}** on 25–31 December. Gulf Coast draws were **{count_draws(e.PADD3_mmbbl)}** and **{count_draws(l.PADD3_mmbbl)}**. Draw and build rows label the issue dates retrospectively. The separate forecast table adjusts for the archived estimate. [EIA’s 28 December 2023 discrepancy notice](https://www.eia.gov/petroleum/supply/weekly/archive/2023/2023_12_28/wpsr_2023_12_28.php) explains the prior-week revision. I retained the published difference, which uses a revised base.

**Why draws are plausible.** The [EIA explanation dated 19 February 2013](https://www.eia.gov/todayinenergy/detail.php?id=10031) describes incentives to cut taxable crude stocks ahead of 31 December in parts of Texas and Louisiana. A seasonal draw can accompany routine inventory management. That mechanism alone cannot explain the stronger first week. The median CL=F release-day volume was **{data.WTI_vol_ratio.median():.2f}×** the prior 20-session median across {data.WTI_vol_ratio.count()} observations, with {data.WTI_vol_ratio.lt(1).sum()} below it. Prompt rolls change that measure too. The volume series covers one vendor contract at a time.

### How much did the inventory forecast matter?

I paired [archived calendar forecasts](t05_sources.csv) with the EIA change in millions of barrels. Lower means less stock accumulation or a deeper draw than forecast. Forecast vintages and poll composition are unverified. This split uses the realized print and cannot select trades at the prior close. The XAUUSD Calendar Agent archive covers 2011–25 for crude and gasoline and 2013–25 for distillates. In all three series the EIA difference and the calendar’s reported actual put the surprise on the same side, including on 28 December 2023.

**Timing check.** Subtracting 13 hours from the archive’s December clocks matches every EIA issue date and gives 10:30 NY on all {int((~data.non_wed).sum())} Wednesday releases. The inferred time on 29 December 2025 is 17:00 NY. I keep all issue dates in the calendar tables and chart. For the forecast comparison only, I use the last close before the inferred release through the first following close. That replaces 26→29 December 2025 with 29→30 December for one report. WTI goes from {qret(late_issue.WTI_D0)} to {qret(late_issue.WTI_first_affected)} and Brent from {qret(late_issue.Brent_D0)} to {qret(late_issue.Brent_first_affected)}. Across 25–31 December 2011–25, this leaves WTI up {ups(l.WTI_first_affected)} with a {qret(l.WTI_first_affected.median())} median and Brent up {ups(l.Brent_first_affected)} with a {qret(l.Brent_first_affected.median())} median.

{forecasts(data)}

### WTI price checks

Prior close to issue-day close on exactly the same two dates as the main WTI comparison. EIA first and second monthly histories stop in April 2024, so they cover 2011–23 here. The spot series lacks 24 December 2014, a down day in futures. Futures can switch months and spot and futures can use different daily marks.

{table(["Dec days", "Series", "D0 (n)", "Up", "Low", "High"], check)}

### What I would price

A small February WTI call spread over 23 December avoids the January contract switch. A proposed limit of one-third of strike width risks the debit for twice that amount in maximum net payoff at expiry, before costs. I have no executable option quote. I would skip it if that price is unavailable and close by the issue-date settlement. A build above expectations alongside a weakening February–March spread would remove the reason to hold even that long. The comparison includes price changes before the release.

### Seven closest releases within each week

Distances use the same C12 state blocks as the [full sample](t05_states.md) but standardize within each week. The reference is the 18 December 2026 close. The two live entry states will change before the respective issues.

{table(["Asset", "Dec days", "D0 (n)", "Up", "Next (n)", "Release dates in distance order"], analogues)}

[Each comparison with pre-state and outcome](t05_extra_nearest.csv) · [All within-week and WTI-based splits](t05_extra_splits.csv)"""


def contract_note(c, panel, latest):
    z = panel["Brent"].iloc[-1]
    rows = []
    for a, r in c.iterrows():
        rows.append([a, r.nearby, f"{r.front:.2f}", qret(r.front_week), r.following, f"{r.second:.2f}",
                     qret(r.next_week), qret(r.switch)])
    w = c.loc["WTI"]
    return f"""## Mark the delivery month first

[Market inputs](market_sources.csv) · [Named contract checks](t05_sources.csv) · [CFTC calendar and positions](t04_reports.csv)

From 3 through 18 December 2026 each generic daily close matched the first named contract in all {int(c.n.min())} observations. Prices are USD/bbl on 18 December. The five-session change is 11–18 December, same delivery on both dates. A mechanical switch compares Friday’s next delivery with Friday’s nearby price assuming no market move. It makes no prediction about roll timing.

{table(["Asset", "Nearby", "18 Dec", "5 days", "Next", "18 Dec", "5 days", "Flat switch"], rows)}

The WTI February–March spread moved from **{w.spread11:+.2f}** on 11 December to **{w.spread15:+.2f}** on 15 December. It was **{w.spread16:+.2f}** at the 16 December close despite the draw and **{w.spread18:+.2f}** by 18 December. The 18 December March leg was **{w.march:.2f}** (CLH27.NYM). All are USD/bbl from the same daily close series.

At the Friday oil close, WTI managed money net was **{int(z.wti_net):+,}** contracts at the **{z.wti_pctile:.2f}** percentile. That uses the {z.wti_report:%d %b} snapshot released on {z.wti_released:%d %b}. After the oil mark, the {latest.report:%d %b} report posted on {latest.released:%d %b} put net at **{int(latest.net):+,}** and rank at **{latest.pctile:.2f}**. Both ranks use {int(latest.rank_n)} observations. The latest net is close to flat even though the three-year rank is low. The WTI contract is NYMEX 067651. The separate Brent managed-money control is NYMEX 06765T. Both control series use the conservative prior-day publication gate described in the [shared conventions](README.md)."""


def attack_note(x, wide, add, sea, checks, matched, px, ranked):
    bins = cuts(x)
    aged = x[x.wti_age_days > 10]
    up_low = bins["WTI ≤10 · prior up"]
    table_groups = OrderedDict((k, bins[k]) for k in [
        "All", "Prior five up", "Prior five down", "Prior five flat",
        "WTI ≤10", "WTI ≤10 · prior up", "WTI ≤10 · prior down",
        "WTI ≤25", "WTI ≤25 · prior up", "WTI ≤25 · prior down",
        "WTI 25–75", "WTI 25–75 · prior up", "WTI 25–75 · prior down",
        "WTI >75", "WTI >75 · prior up", "WTI >75 · prior down"])
    current = ["All", "Through 2025", "2026", "Outside Colombia", "WTI snapshot ≤10 days old",
               "First after ≥5 sessions", "First after ≥20 sessions", "Add claim and alert dates"]
    selected = OrderedDict((k, cuts(checks[k])["WTI ≤25 · prior up"]) for k in current)
    counts = [
        [label, med(row["+1"]), med(row.first_to_5), med(row.first_to_20), ratio(row, "unbroken5"),
         ratio(row, "unbroken20"), ratio(row, "full5"), ratio(row, "full20")]
        for label, row in [("All", x), ("First rose", x[x["+1"] > 0]),
                           ("First fell", x[x["+1"] < 0]), ("Claims and upgrades only", add),
                           ("2024 tanker routes", sea)]]
    analogues = ranked[ranked.comparison.eq("Brent with WTI MM")]
    matches = [[clock_date(r.pre), r.context, fmt(r.w), fmt(r.wti_pctile, signed=False),
                fmt(r.distance, signed=False)] + [fmt(r[k]) for k in OUT]
               for _, r in analogues.iterrows()]
    other = [[f"+{h}", med(matched["base_" + str(h)]), med(matched["alt_" + str(h)]),
              f"{(np.sign(matched['base_' + str(h)]) != np.sign(matched['alt_' + str(h)])).sum()}/{len(matched)}"]
             for h in HORIZONS]
    late, first_pre, alternative = adverse_clock(x, px)
    last_alert = add[add["keys"].eq("U249a")].iloc[0]
    assert last_alert.pre == pd.Timestamp("2026-12-15") and last_alert.event == pd.Timestamp("2026-12-16")
    assert pd.isna(last_alert["+5"])
    clock = pd.Timestamp(last_alert.clock_NY).strftime("%H:%M")
    by_friday = 100*(px.loc[END] / px.loc[last_alert.pre]-1)
    alt_means = " / ".join(fmt(x[f"D0_plus{n}"].median()) for n in HORIZONS)
    assert x[[f"D0_plus{n}" for n in HORIZONS]].notna().all().all()
    ledger = []
    for _, r in x.iterrows():
        legs = [f"{r[f'end{h}']:%Y-%m-%d} · {fmt(r[f'+{h}'])}" for h in HORIZONS]
        ledger.append([f"{r.news_date:%Y-%m-%d}", r.context, clock_date(r.pre), fmt(r.w),
                       fmt(r.wti_pctile, 1, signed=False), *legs])
    return f"""## First responses to reports of export attacks

[Individual reports and exclusions](t05_review.csv) · [Dates and archive keys](t05_evidence.csv) · [Event rows and clocks](t05_events.csv) · [Counts and holding tests](t05_conditioning.csv)

The {int(x.reports.sum())} qualifying reports from January 2019 to 18 December 2026 give **{len(x)} unique first affected closes**. I merged reports mapping to the same close and retained repeated strikes on later trading days. There are {int(x.timed.sum())} timed observations and {int((~x.timed).sum())} dated without an intraday clock. These are selected public reports. Coverage varies sharply across conflicts.

- The base requires an identified export pipeline, an oil terminal at a port or a tanker at anchor or alongside in an oil loading area. Port-area strikes without an identified oil asset or link to oil loading stay outside. Some tankers could have been awaiting other operations. **Abqaiq and Khurais** form the single exception for upstream production and processing. [EIA, 23 September 2019](https://www.eia.gov/todayinenergy/detail.php?id=41413) dates the strike to 14 September and describes how stocks and alternative fields supported exports.
- Added cases are direct targeting claims citing only the attacking side, plus two maritime warnings subsequently classified as attacks. There are {len(add)} additional distinct dates. The 2024 shipping comparison has {len(sea)} reported tanker attacks or attempts along the Red Sea, Aden and adjacent routes, including Houthi reports without exact coordinates. [EIA, 11 October 2024](https://www.eia.gov/todayinenergy/detail.php?id=63446) describes the impact on routing. Port, pipeline, transit and refinery incidents carry different implications for deliverable barrels.
- **+1 / +5 / +20** count the first, fifth and twentieth observed Brent closes after the preceding close. Each cumulative return uses the same pre-report close. One flat first close has no direction. **Sign** means the later close is strictly on the same side of entry as +1. **Whole move** means at least the +1 gain or loss remains in that direction. **Unbroken** requires every close through the horizon to stay strictly on that side. Incomplete horizons are left blank.
- WTI buckets are three-year percentiles of reported net managed-money futures at the prior Brent close. The middle band is above 25 through 75 inclusive. The bottom decile is inside the bottom quartile. Prior five is the five-session Brent move through entry. {len(aged)}/{len(x)} public WTI snapshots were over 10 calendar days old, including {int((up_low.wti_age_days > 10).sum())}/{len(up_low)} in the up-week bottom-decile comparison.

{table_held(table_groups)}

### Was there anything left after the first move?

The first column runs from the prior close to the first affected close. Next two columns start at that first affected close and end at +5 and +20. Ratios use only a non-flat initial move and an observed endpoint. Up and down directions are determined after the event.

{table(["Brent", "Prior → +1 (n)", "+1 → +5 (n)", "+1 → +20 (n)", "Unbroken +5",
        "Unbroken +20", "Whole +5", "Whole +20"], counts)}

### Sensitivity to overlapping events and coverage

The same cumulative returns start at the last close before the report. The quiet-period rows require the previous identified direct report’s first close to be at least that many sessions earlier. Other shocks and overlapping wars remain. The one-month row is a calendar check for the +5 window, with no guarantee of a constant delivery month. A flow hit means the captured coverage mentions lower production, a load interruption or a pumping outage, sometimes only after the first report. These labels describe the sample retrospectively.

{table_held(checks)}

With WTI in its bottom quartile and Brent up over five sessions, **{ups(selected["All"]["+5"])}** were higher at the fifth close. The March and July clusters in 2026 account for {int(selected["All"].event.dt.to_period("M").astype(str).isin(["2026-03", "2026-07"]).sum())}/{len(selected["All"])} entries in this comparison.

{table_held(selected)}

### Similarity with WTI positioning instead of Brent positioning

Equal-block C12 distances to the 18 December 2026 reference replace only the three Brent positioning features with WTI managed money. Returns run from the displayed pre-close to the named session. The seven closest comparisons give **{med(analogues["+5"])}** at +5, with {ups(analogues["+5"])} positive. The [standard comparison](t05_states.md) uses Brent’s own NYMEX series. These neighbours can have the opposite prior-week direction. [Full rows](t05_extra_nearest.csv).

{table(["Pre", "Asset hit", "Prior 5 %", "WTI rank", "Distance", "+1 %", "+5 %", "+20 %"], matches)}

### Timestamps, flags and a second price history

The clock starts at a located report. W records are dated by publisher day only, assigned to that day’s close or the next observed date on a holiday or weekend. F and U publication times convert to New York. Reports at or after 14:30 NY use that day’s close if available, then the next session for +1. This is a settlement-time proxy. A publication day can lag an attack or include an earlier market move. The evidence file distinguishes context published later. No later report enters the numerical pre-state.

The 11 September 2026 Saudi report dates the strike to 10 September. The report window begins {clock_date(late.pre)} and gives **{qret(late["+1"])}** to {clock_date(late.end1)}. Dating the physical incident one day earlier gives **{qret(alternative["+1"])}** from {clock_date(first_pre)} to {clock_date(alternative["end1"])}. This sign change is a reason to avoid reading the panels as isolated event effects. With the first affected close instead called D0, cumulative medians from the same entry to D0 plus 1 / 5 / 20 sessions are **{alt_means}%** (n={len(x)} each). The event file contains both sets of endpoints.

**The 16 December 2026 overlap is material.** The Iraqi government reported strikes targeting contracted tankers. The captured material did not establish loading status. The first Fujairah warning was logged at {clock} NY, just after the scheduled 10:30 EIA release. It became an attack classification on 17 December. In the expanded sample Brent moved {qret(last_alert["+1"])} from the 15 to 16 December close and {qret(by_friday)} from the same base to 18 December. Its fifth close is still ahead. These reports establish neither lost loadings nor the cause of the move.

The [alternative nearby chain](t05_matched.csv) matches every required date from entry to +20 through its final 10 July 2026 quote. It shares some holiday marks with the primary series. A different calendar or contract can change the result.

{table(["Horizon", "Primary (n)", "Alternative (n)", "Different signs"], other)}

### Primary Brent paths

The first column gives the earliest report date in each merged observation. See the [evidence file](t05_evidence.csv) for every exact timestamp available. Returns in the final three columns are percentages from the printed pre-close. The WTI percentile and prior five-session Brent change are measured through that close.

{table(["News", "Target", "Pre", "Prior 5 %", "WTI rank", "+1 date · %", "+5 date · %", "+20 date · %"], ledger)}"""


def notes(x, wide, add, sea, checks, c, px, panel, latest, eia, data, weekdays, ranked, inventory):
    audit = [
        "# 05 · Oil, export attacks and the EIA calendar",
        "[Scan](../stands_out.md) · [Rebuild](t05.py) · [Data checks](t05_inputs.py) · "
        "[Receipts](t05_sources.csv) · [Complete C12 splits](t05_states.md)",
        contract_note(c, panel, latest),
        eia_note(eia, data, weekdays, ranked, inventory),
        attack_note(x, wide, add, sea, checks, matched_bars(x, px["Brent"]), px["Brent"], ranked),
        """## Source selection

The [news screen](t05_inputs.py) combines asset or location terms with physical-action and disruption terms, leaving compact candidate keys in the external cache. The [review](t05_review.csv) contains the manual classifications and selected exclusions. Each key links to the [dated evidence](t05_evidence.csv) and the corresponding [source file](t05_sources.csv). The set is incomplete. The [EIA Colombia profile dated 31 March 2022](https://www.eia.gov/international/analysis/country/COL) cites 42 attacks on Caño Limón in 2019 alone. The selected headlines cover only a fraction of the incidents.

W keys identify the first 12 characters of the v7 article ID. This archive ends in August 2026 and flags some publisher metadata as quarantined. F keys use the FinancialJuice archive’s guid and publication timestamp from July 2026. U keys identify UKMTO warning numbers in the 2026 public incident compilation. Warning 249 uses suffixes a and b for successive updates. E and country keys refer to EIA commentary or country analysis. None of these archives provides a continuous record of barrels lost, restoration times or market expectations. Run `python code/t05.py` after the shared market build."""]
    (CODE / "t05_audit.md").write_text("\n\n".join(audit) + "\n")


def vertical_slots(values, step=.14):
    """Offset dots vertically to keep a dense interval legible. Never move the return axis."""
    used = []
    for x in sorted(values):
        for k in [0, 1, -1, 2, -2, 3, -3, 4, -4]:
            if not any(abs(x - old) < .29 and k == lane for old, lane in used):
                used.append((x, k))
                break
        else:
            raise ValueError("More point lanes needed")
    return np.array([k*step for _, k in used])


def figure(x, eia, ref):
    fig = plt.figure(figsize=(10.75, 4.75))
    a = fig.add_axes([.138, .221, .291, .515])
    b = fig.add_axes([.63, .221, .343, .515])
    groups = []
    for asset, color in [("WTI", TEAL), ("Brent", NAVY)]:
        z = eia[asset]
        for early, days in [(True, "18–24"), (False, "25–31")]:
            g = z.loc[z.first_week.eq(early), "D0"].sort_values()
            groups.append((g, color, f"{asset}   {days}"))
    first = groups[0][0]
    fig.text(.028, .934, f"WTI rose on {first.gt(0).sum()} of {len(first)} EIA days in the week before Christmas",
             fontsize=15, weight="bold")
    fig.text(.028, .873, "Daily nearby futures, unadjusted for contract switches. Each dot shows one observation.",
             color=GREY, fontsize=9.5)
    fig.text(.028, .807, "EIA releases   /   December 2011–25", fontsize=11, weight="bold")
    fig.text(.028, .764, "Prior close to issue-date close    ·    %", fontsize=9, color=GREY)
    fig.text(.456, .764, "Median", ha="center", fontsize=9, color=GREY)
    fig.text(.579, .807, "Brent after export attacks   /   2019–26", fontsize=11, weight="bold")
    fig.text(.579, .764, "Prior close to fifth affected close    ·    %", fontsize=9, color=GREY)
    a.set_axisbelow(True)
    a.grid(axis="x", alpha=.9)
    a.axvline(0, color="#8b9ca7", lw=.9, zorder=1)
    a.axhline(1.5, color="#e4ebed", lw=.7, zorder=1)
    levels = [3, 2.05, .95, 0]
    for (g, color, name), y in zip(groups, levels):
        a.scatter(g, y + vertical_slots(g), s=28, color=color, alpha=.68,
                  edgecolors="white", linewidths=.45, zorder=3)
        a.vlines(g.median(), y-.30, y+.30, color=color, lw=2.3, zorder=4)
        a.text(-4.48, y+.10, name, color=color, va="center", ha="right",
               weight="bold", fontsize=9.3, clip_on=False)
        a.text(-4.48, y-.14, ups(g) + " rose", color=GREY, ha="right", va="center",
               fontsize=8.3, clip_on=False)
        a.text(5.06, y, fmt(g.median()), ha="center", va="center", color=color, weight="bold",
               fontsize=9.4, clip_on=False)
    a.set(yticks=[], ylim=(-.49, 3.5), xlim=(-4.3, 4.3), xticks=[-4, -2, 0, 2, 4])
    a.set_xlabel("Day of December shown at left", fontsize=8.5)
    fig.add_artist(plt.Line2D([.536, .536], [.156, .831], color="#d7e1e4", lw=.9,
                             transform=fig.transFigure))
    b.set(xlim=(-18.8, 19.1), ylim=(-16, 31), xticks=[-15, -10, -5, 0, 5, 10, 15],
          yticks=[-10, 0, 10, 20, 30])
    b.set_xlabel("Brent over five sessions into entry    ·    %", fontsize=8.5)
    b.grid(axis="y")
    b.axhline(0, color="#8b9ca7", lw=.9, zorder=1)
    b.axvline(0, color="#8b9ca7", lw=.75, zorder=1)
    b.axvline(ref.w, color=BRICK, lw=.9, ls=(0, (3, 2)), zorder=1)
    b.text(ref.w+.4, -14.1, f"18 Dec {fmt(ref.w)}%", color=BRICK, fontsize=7.6)
    bottom = x.wti_pctile.le(25)
    for group, color, label in [(x[bottom], TEAL, "WTI rank ≤25"), (x[~bottom], "#94a7b6", "WTI rank >25")]:
        b.scatter(group.w, group["+5"], label=f"{label}  ({len(group)})", color=color, s=35,
                  edgecolor="white", linewidth=.5, alpha=.91, zorder=3)
    b.legend(loc="upper left", bbox_to_anchor=(.002, .989), borderaxespad=0, fontsize=8.1,
             handletextpad=.3, handlelength=1.1)
    finish(fig, T, "Bars mark medians. One issue on 29 Dec 2025 may have arrived after the close. "
           "WTI ranks use three years of reported net positions. Attack windows overlap and some reports lack times.")


def summary(x, sea, eia, panel, latest, contracts):
    feb = contracts.loc["WTI"]
    a, b = (eia_periods(eia[name]) for name in ("WTI", "Brent"))
    w, l = a["18–24 Dec"].D0, a["25–31 Dec"].D0
    early, late = b["18–24 Dec"].D0, b["25–31 Dec"].D0
    last = panel["Brent"].iloc[-1]
    first = a["18–24 Dec"]
    assert ups(a["25–31 Dec"].first_affected) == ups(b["25–31 Dec"].first_affected)
    tighter, looser = first.D0[first.commercial_surprise < 0], first.D0[first.commercial_surprise > 0]
    bins = cuts(x)
    rows = []
    for label, key in [("All", "All"), ("WTI ≤25 · Brent up", "WTI ≤25 · prior up"),
                       ("↳ WTI ≤10 · Brent up", "WTI ≤10 · prior up"),
                       ("WTI ≤25 · Brent down", "WTI ≤25 · prior down")]:
        g = bins[key]
        assert g[OUT].notna().all().all()
        rows.append([label, len(g)] + [qret(g[k].median()) for k in OUT] +
                    [ratio(g, "held5"), ratio(g, "held20")])
    first_up = x[x["+1"] > 0]
    headline = (f"WTI rose on {ups(w)} EIA releases on 18–24 Dec 2011–25 "
                f"({qret(w.median())} median prior close to issue-date close) versus {ups(l)} on 25–31 Dec.")
    caveat = (f"Only {ups(a['18–24 · prior five up'].D0)} up after a WTI up week. "
              "Nearby rolls and overnight moves matter. One late report likely arrived after the close.")
    body = f"""**Price a February WTI call spread for 23 Dec. Pass on 30 Dec.** Both EIA releases are scheduled for 23:30 SGT. In 2011–25, from prior close to issue-date close, WTI rose {ups(w)} (median {qret(w.median())}) on 18–24 Dec and Brent {ups(early)} ({qret(early.median())}). On 25–31 Dec they rose {ups(l)} ({qret(l.median())}) and {ups(late)} ({qret(late.median())}). Moving one likely post-close release to the next close leaves both up {ups(a["25–31 Dec"].first_affected)}.

With WTI up over five sessions, it rose {ups(a["18–24 · prior five up"].D0)} in the earlier week. Add bottom-decile managed money and it rose {ups(a["18–24 · WTI rank ≤10 and prior five up"].D0)} early vs {ups(a["25–31 · WTI rank ≤10 and prior five up"].D0)} late. [Year-end inventory taxes](https://www.eia.gov/todayinenergy/detail.php?id=10031) may encourage Gulf Coast draws. Earlier releases saw {ups(tighter)} gains below archived stock forecasts and {ups(looser)} above. Poll timestamps and the 23 Dec forecast are unverified.

Friday’s February WTI close was ${feb.second:.2f}, {qret(feb.switch)} versus January. Limit debit to one-third of strike width (unquoted). Exit by the issue-date close. A larger build than expected with a softer February–March spread would invalidate the idea.

**Brent after export attacks, 2019–18 Dec 2026.** Medians from the preceding close to the first, fifth and twentieth affected closes. Split by three-year WTI managed-money percentile and prior five-session Brent direction. Held means the first move’s sign survived at the endpoint. One flat move drops out.

{table(["Pre-report state", "n", "+1", "+5", "+20", "Held +5", "Held +20"], rows)}

Brent gained {last.w:.2f}% on 11–18 Dec. WTI ranked {last.wti_pctile:.1f} at the oil close and {latest.pctile:.1f} afterward, with net just {int(abs(latest.net)):,} contracts {"short" if latest.net < 0 else "long"}. Only {ratio(first_up, "full20")} initial rallies kept their full size at +20. Clusters and day-only reports limit attribution. Separate 2024 Red Sea shipping cases gave {med(sea["+5"])} at +5. [Cases, calendar and roll checks](code/t05_audit.md) · [Sources](code/t05_sources.csv)"""
    return body, headline, len(w), caveat


def main():
    paths = src.inputs()
    news = src.sources(paths)
    dates, issues = src.releases(paths)
    px, panel, latest = markets()
    calendar = src.eia_checks(paths, dates, px)
    c = src.contract_check(paths, px)
    x, wide, add, sea, eia, ranked = register(news, calendar, px, panel)
    checks = breakdown(x, wide, add, sea)
    weekdays = calendar_controls(px, issues, calendar)
    inventory = src.inventory_snapshot(paths, px)
    notes(x, wide, add, sea, checks, c, px, panel, latest, eia, calendar, weekdays, ranked, inventory)
    figure(x, eia, panel["Brent"].iloc[-1])
    body, headline, n, caveat = summary(x, sea, eia, panel, latest, c)
    publish(T, TITLE, body, headline, n, caveat, ["Brent", "WTI"], wanted=[
        "Timestamped first alerts, terminal-level lost loadings and restoration times. "
        "Timestamped WPSR poll vintages, a 23 Dec forecast and fixed-delivery prices around releases. "
        "Yahoo’s expired CLG25.NYM and EIA’s old table4.csv path for 16 Dec 2026 returned HTTP 404. EIA published that week in psw00.csv. Its WTI futures history ends in April 2024."])
    print(headline, caveat)


if __name__ == "__main__":
    main()
