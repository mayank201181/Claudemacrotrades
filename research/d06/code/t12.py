"""Japan earthquake and advisory windows. Run after shared market preparation."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from common import (BRICK, CODE, END, GREY, NAVY, TEAL, _rates, finish, fmt, price,
                    publish, record, states, table)
from sources import NY, verify
from t12_inputs import (CUT, JST, WEEK, calendar, inputs, interventions, notice_fx,
                        tohoku_low)

ASSETS = ("USDJPY", "Nikkei", "JP10Y")
LABEL = {"USDJPY": "USDJPY", "Nikkei": "Nikkei 225", "JP10Y": "JGB 10y"}
MARK = {"USDJPY": "17:00 NY", "Nikkei": "15:00 JST, 15:30 from 5 Nov 2024",
        "JP10Y": "15:00 JST MoF mark"}


def clock(asset, dates):
    if asset == "USDJPY":
        return (dates.tz_localize(NY) + pd.Timedelta(hours=17)).tz_convert(JST)
    later = dates >= pd.Timestamp("2024-11-05")
    return (dates.tz_localize(JST) + pd.Timedelta(hours=15)
            + pd.to_timedelta(30 * later * (asset == "Nikkei"), unit="min"))


def setup(asset):
    px = price(asset)
    closes = clock(asset, px.index)
    assert closes.is_monotonic_increasing and closes.max() <= CUT
    rates = price("JP2Y")
    state = states(asset, y2=rates, kind="yield" if asset == "JP10Y" else "price")
    # Japan MoF computes the curve at 15:00 but publishes at 09:30 the NEXT business day.
    # Map to its own next price date, then add the verified final Friday business day.
    last = price("Nikkei").index[-1]
    assert last == END and rates.index[-1] == END - pd.Timedelta("1D")
    publication = rates.index[1:].append(pd.DatetimeIndex([last]))
    publication = publication.tz_localize(JST) + pd.Timedelta(hours=9, minutes=30)
    r = _rates(rates)
    r["published_jst"] = publication
    r.index = publication
    known = r.reindex(closes, method="ffill")
    known.index = px.index
    known.loc[(known.index - known.ydate).dt.days > 5] = np.nan
    assert (known.published_jst.isna() | known.published_jst.le(closes)).all()
    assert (known.ydate.isna() | known.ydate.lt(known.index)).all()
    state[known.columns] = known
    state["published_jst"] = state.published_jst.map(lambda t: "" if pd.isna(t) else t.isoformat())
    return px, closes, state


def return_to(asset, start, end):
    return round(100 * (end - start if asset == "JP10Y" else end / start - 1), 9)


def observations(asset, history, active, minute):
    px, clocks, snapshot = setup(asset)
    seq = []
    for e in history.itertuples():
        t = e.trigger
        i = clocks.searchsorted(t, side="left")
        j = clocks.searchsorted(t + WEEK, side="right")
        assert clocks[i-1] < t < clocks[i] and clocks[j-1] <= t + WEEK < clocks[j]
        assert 1 <= j - i <= 5 and i+4 < len(px)
        assert clocks[i+4] <= CUT
        x = px.iloc[i-1]
        week = px.iloc[i:j]
        row = snapshot.iloc[i-1].to_dict()
        row.update(event=t.tz_localize(None).normalize(), event_jst=t.isoformat(), context=e.name,
                   cohort=e.kind, intensity=e.intensity, pre_jst=clocks[i-1].isoformat(),
                   day0_date=px.index[i], week_date=px.index[j-1], fifth_date=px.index[i+4],
                   week_end_jst=clocks[j-1].isoformat(), week_marks=j-i,
                   D0=return_to(asset, x, px.iloc[i]), week=return_to(asset, x, week.iloc[-1]),
                   C5=return_to(asset, x, px.iloc[i+4]), week_min=return_to(asset, x, week.min()),
                   week_max=return_to(asset, x, week.max()), low_date=week.idxmin(), high_date=week.idxmax())
        if e.kind == "Notice" and asset == "USDJPY":
            row.update(H1_bp=minute.at[e.name, "m60_bp"], H168_pct=minute.at[e.name, "exact_week_pct"])
        seq.append(row)

    i = clocks.searchsorted(active.trigger, side="left")
    target = snapshot.iloc[i-1].copy()
    target["event_jst"] = active.trigger.isoformat()
    target["pre_jst"] = clocks[i-1].isoformat()
    assert target.pre == (END if asset == "Nikkei" else END - pd.Timedelta(days=1))
    if asset == "USDJPY":
        assert clocks[i] == CUT and clocks[i-1] < active.trigger < clocks[i]
        target["observed_D0"] = return_to(asset, px.iloc[i-1], px.iloc[i])
    else:
        assert i == len(px)
    return pd.DataFrame(seq), target


def register(history, active, minute):
    frames, targets = {}, {}
    for asset in ASSETS:
        df, target = observations(asset, history, active, minute)
        targets[asset] = target
        for cohort, group in df.groupby("cohort"):
            group = group.copy().reset_index(drop=True)
            fields = ["D0", "week", "C5"]
            tag = "Published advisories" if cohort == "Notice" else "Shindo 6− or higher"
            units = "bp of yield" if asset == "JP10Y" else "percent"
            window = (f"{tag}. From the last {MARK[asset]} strictly before the event to the first close "
                      f"after (D0), the last by 168 hours (week) and the fifth close after (C5), in {units}. "
                      "The 2y control uses the last published MoF JGB curve. ")
            if asset == "USDJPY" and cohort == "Notice":
                fields += ["H1_bp", "H168_pct"]
                window += ("H1_bp and H168_pct use the minute close just before the notice to +60 minutes "
                           "in return bp and +168 hours in %, respectively. ")
            if asset == "JP10Y":
                window += "The reference mark is 17 Dec, stale by 1 day. "
            window += "[Event clocks and caveats](t12_tail.md)"
            record("12", asset, group, target, fields, window, label=f"{LABEL[asset]} · {tag}")
            frames[cohort, asset] = group
    return frames, targets


def section(frames, cohort):
    panel = frames[cohort, "USDJPY"][["event", "context", "intensity"]].copy()
    for asset in ASSETS:
        q = frames[cohort, asset]
        assert panel.event.equals(q.event)
        panel[asset] = q.week
        panel[asset + "_D0"] = q.D0
    return panel


def diagnostics(frames, targets):
    events = section(frames, "Quake")
    adv = section(frames, "Notice")
    assert len(events) == 24 and len(adv) == 3 and (adv.USDJPY > 0).all()
    assert events.nsmallest(2, "USDJPY").event.dt.strftime("%Y%m%d").tolist() == ["20110311", "20260728"]
    assert events.loc[events.intensity.eq("7"), "Nikkei_D0"].lt(0).sum() == 5
    # The late 8 Aug 2024 and 8–9 Dec 2025 notice windows overlap qualifying earthquakes.
    # Confirm that daily endpoints coincide before graphing those pairs once.
    for a in ASSETS:
        quake, notices = frames["Quake", a], frames["Notice", a]
        for m in (0, 1):
            c = notices.iloc[m]
            same = quake[(quake.pre == c.pre) & (quake.week_date == c.week_date)]
            assert len(same) == 1 and same.iloc[0].week == c.week
        assert not (quake.pre == notices.iloc[2].pre).any()
        assert quake.event.is_unique and notices.event.is_unique
        assert all(1 <= i <= 5 for i in quake.week_marks)
        assert quake.pre.lt(targets[a].pre).all()
        assert (quake.week_date <= quake.fifth_date).all()
    return events, adv


def show_chart(quakes, notices):
    # Suppress the two quake rows whose daily endpoints duplicate their associated notices.
    rest = quakes.loc[~quakes.event.isin(pd.to_datetime(["2024-08-08", "2025-12-08"]))]
    rows = pd.concat([notices, rest], ignore_index=True)
    assert len(rows) == 25
    y = np.arange(len(rows)) + np.where(np.arange(len(rows)) >= 3, .48, 0)
    colors = np.where(rows.intensity.eq(""), TEAL, np.where(rows.intensity.eq("7"), BRICK, NAVY))
    fig, axs = plt.subplots(1, 3, figsize=(9.6, 8.15), sharey=True)
    fig.subplots_adjust(left=.32, right=.97, top=.856, bottom=.107, wspace=.19)
    fig.text(.035, .974, "The yen weakened across all three prior advisory weeks",
             fontsize=14, weight="bold", va="top")
    fig.text(.035, .930, "From each market’s prior close to the first close (○) and last close within 168 hours (●)",
             fontsize=9.5, color=GREY)
    fig.text(.035, .879, "JST event date", fontsize=9, weight="bold")
    fig.text(.153, .879, "Location", fontsize=9, weight="bold")
    limits = [(-5.5, 3.2), (-16, 11), (-10.6, 8.5)]
    ticks = [[-5, -2.5, 0, 2.5], [-15, -10, -5, 0, 5, 10], [-10, -5, 0, 5]]
    headers = ["USDJPY  ·  %", "Nikkei 225  ·  %", "JGB 10y  ·  bp"]
    for ax, a, title, lim, loc in zip(axs, ASSETS, headers, limits, ticks, strict=True):
        ax.set_xlim(lim)
        ax.set_ylim(y[-1]+.6, -.6)
        ax.set_title(title, fontsize=9.5, pad=12, loc="center")
        ax.set_xticks(loc)
        ax.set_yticks([])
        ax.grid(axis="x", color="#e0e7e9", lw=.6)
        ax.axvline(0, color="#8799a6", lw=.9, zorder=1)
        ax.axhspan(-.6, 2.6, color="#e7f4f0", zorder=0)
        ax.axhline(2.78, color="#98adaa", lw=.7)
        for ii in range(3, len(rows)):
            ax.axhline(y[ii], color="#edf0f2", lw=.6, zorder=0)
        x0, x1 = rows[a + "_D0"], rows[a]
        ax.hlines(y, x0, x1, colors=colors, alpha=.75, lw=1.1, zorder=2)
        ax.scatter(x0, y, edgecolor=colors, facecolor="white", s=27, lw=1.1, zorder=3)
        ax.scatter(x1, y, color=colors, edgecolor="white", s=24, lw=.35, zorder=4)
        ax.tick_params(axis="x", labelsize=8.4, pad=5)
    for r in rows.itertuples():
        idx = r.Index
        props = dict(transform=axs[0].get_yaxis_transform(), va="center", clip_on=False,
                     fontsize=8.65, color=colors[idx], weight="bold" if r.intensity in ("", "7") else "normal")
        axs[0].text(-1.40, y[idx], r.event.strftime("%d %b %Y"), **props)
        tag = " *" if r.context == "Kumamoto" and r.event.year == 2026 else ""
        axs[0].text(-.81, y[idx], r.context + tag, **props)
    finish(fig, "12", "Teal = 3 notices. Brick = shindo 7. The 24 shindo ≥6− windows include two shown once as notices. "
           "* MoF bought yen. JMA-derived archive, NHK, OANDA, Yahoo and Japan MoF. Coverage after 2024 is partial.")


def triplet(df, digits):
    return " / ".join(fmt(df[k], digits) for k in ("D0", "week", "C5"))


def evidence(frames, targets, minute, low, amount):
    fx, nikkei = [frames["Quake", a] for a in ASSETS[:2]]
    notice = frames["Notice", "USDJPY"]
    records = []
    for i, row in notice.iterrows():
        asset_rows = [frames["Notice", a].iloc[i] for a in ASSETS]
        date = pd.Timestamp(row.event_jst).strftime("%Y-%m-%d %H:%M")
        dates = [f"{s.pre:%Y-%m-%d} → {s.week_date:%Y-%m-%d}" for s in asset_rows]
        assert dates[1] == dates[2]
        records.append([date + " · " + row.context, dates[0], dates[1]])
    cal = table(["Notice, JST", "FX dates, NY", "Nikkei and JGB dates, Tokyo"], records)
    rows = []
    for name, m in minute.iterrows():
        rows.append([name + " · " + m.notice_JST, *(fmt(m[k], 1) for k in
                    ("m1_bp", "m15_bp", "m60_bp", "earlier60_bp", "later60_bp")),
                    fmt(m.exact_week_pct)])
    intra = table(["Notice, JST", "+1m", "+15m", "+60m", "−1m to +59m", "+1m to +61m",
                   "+168h, %"], rows)
    panels = []
    for category, label in [("Notice", "Published advisories"), ("Quake", "High-intensity earthquake windows")]:
        rows = []
        for i, r in frames[category, "USDJPY"].iterrows():
            z = [frames[category, a].iloc[i] for a in ASSETS]
            stamp = pd.Timestamp(r.event_jst).strftime("%Y-%m-%d %H:%M")
            episode = " · ".join(x for x in (r.context, r.intensity) if x)
            rows.append([stamp, episode, " / ".join(str(s.week_marks) for s in z),
                         *(triplet(s, 1 if j == 2 else 2) for j, s in enumerate(z))])
        panels.append(f"### {label} (n={len(rows)})\n\n" +
                      table(["JST", "Event", "Marks in 168h", "USDJPY %", "Nikkei %", "JGB 10y bp"], rows))
    cohorts = []
    for asset in ASSETS:
        q = frames["Quake", asset]
        assert q.w.ne(0).all() and q.w.notna().all()
        assert q.rv.notna().all()
        samples = [q, q[q.w > 0], q[q.w < 0], q[q.rv > 1], q[q.rv <= 1]]
        cohorts.append([LABEL[asset]] + [f"{fmt(s.week.median())} ({len(s)})" for s in samples])
    conditional = table(["Asset", "All", "Prior five up", "Prior five down", "RV > median", "RV ≤ median"], cohorts)
    current = minute.loc["Hokkaido"]
    now = targets["USDJPY"]
    worst = nikkei.iloc[0]
    assert now.w < 0 and (notice.w < 0).all()
    older = notice.loc[notice.context.eq("Aomori")].iloc[0]
    assert (older.pre - older.report).days == 38 and older.released == older.pre
    assert now.report == pd.Timestamp("2026-12-14")
    assert now.released == pd.Timestamp("2026-12-16")
    assert worst.low_date == pd.Timestamp("2011-03-15")
    text = [
        "# Japan earthquake and advisory weeks",
        "[Scan](../stands_out.md) · [State splits and nearest events](t12_states.md) · "
        "[Exact timestamps and endpoints](t12_events.csv) · [Event selection](t12_calendar.csv) · "
        "[Source receipts](t12_sources.csv) · [Market receipts](market_sources.csv)",
        "## What was observable at Friday’s cutoff",
        "The Hokkaido–Sanriku notice came at **00:15 JST on 19 Dec 2026**, equivalent to **10:15 New York "
        "on Friday 18 Dec**. The archived NHK report puts the earthquake before 22:00 JST on 18 Dec, after "
        "Tokyo cash. The first post-notice Japanese closes were still pending at 17:00 NY.",
        f"- USDJPY moved {fmt(now.observed_D0)}% from 17 Dec 17:00 to 18 Dec 17:00 NY, a window that "
        f"includes the BoJ meeting. From the minute ending at the notice to 17:00 NY it moved "
        f"{fmt(current.to_ny17_bp, 1)} return bp. Starting the 60-minute window one minute earlier changes "
        f"its sign from {fmt(current.m60_bp, 1)} to {fmt(current.earlier60_bp, 1)} bp.\n"
        f"- The FX state uses the 17 Dec NY close, after a {fmt(now.w)}% five-session move. JPY leveraged "
        f"funds were net short {abs(int(now.net)):,} contracts on 14 Dec, published on 16 Dec. The 18 Dec release "
        "came later than the notice. The Nikkei state uses 18 Dec Tokyo. The latest MoF 10y mark is "
        "**17 Dec, stale by 1 day**, so its nearest setups use a provisional reference. No 18 Dec "
        "JGB move is estimated.\n"
        f"- The yen net stood at the {now.pctile:.0f}nd percentile of its trailing three years, versus "
        f"{notice.pctile.min():.0f}th to {notice.pctile.max():.0f}rd at the three previous pre-notice closes. "
        "These are last published ranks. The 28 Oct 2025 report was already 38 days old when released "
        "on 5 Dec, the FX reference close for Aomori.",
        "## Advisory timing",
        "The table uses the last one-minute close immediately before the announcement and the minute closes "
        "ending at each stated horizon. The two offset columns shift both ends of the hour. Entries are "
        "USDJPY return bp except the last column. The 2024 Nankai notice and the 2025–26 Hokkaido–Sanriku "
        "notices come from different protocols. Neither this table nor the earthquake sample estimates "
        "the probability of a subsequent disaster.",
        intra,
        "The three past one-hour changes were negative. Two of the three exact seven-day moves were positive. "
        "All three daily-close windows were positive. That discrepancy reflects both the price before the "
        "notice and the time left between the final close and hour 168.",
        cal,
        "The calendar-week convention below starts at the **last completed close strictly before the event** "
        "and ends at the **last observed close at or before event time + 168 hours**. FX uses 17:00 New York. "
        "Tokyo cash uses 15:00 JST, 15:30 from 5 Nov 2024. Japan MoF uses 15:00 JST throughout. "
        "A seven-day window is independent of the exact hour the authorities later ended a notice.",
        "## Event paths",
        "Each return triplet is **first close / last close within 168 hours / fifth close** after the "
        "event, all from the same pre-event close. Counts run in asset order. Endpoints use actual marks, "
        "including local holidays. The [ledger](t12_events.csv) gives times to the source precision, date "
        "of each endpoint and the minimum and maximum close moves through 168 hours.",
        *panels,
        "## What matters in the tails",
        f"- **Tohoku, 11 Mar 2011 at 14:46 JST.** The first Tokyo close came about 14 minutes later. "
        f"The Nikkei fell {abs(worst.week_min):.2f}% from 10 to 15 Mar Tokyo versus {abs(worst.week):.2f}% "
        f"through 17 Mar. USDJPY’s low in the first 168 hours was {fmt(low)}% from 10 Mar 17:00 NY, "
        f"in the OANDA minute starting 17 Mar 06:20 JST. The last close within that window was "
        f"{fmt(fx.iloc[0].week)}% on 17 Mar NY. MoF records yen sales dated 18 Mar. The daily intervention "
        "file does not give an execution clock.\n"
        f"- **Kumamoto, 28 Jul 2026.** USDJPY moved {fmt(fx.iloc[-1].week)}% from 27 Jul to 3 Aug "
        f"at 17:00 NY. MoF records ¥{amount:.4f}tn of yen purchases on 30 and 31 Jul and 3 Aug combined. "
        "That overlap prevents a clean attribution to the quake.\n"
        f"- **Noto, 1 Jan 2024.** Only two Tokyo closes fell within the next 168 hours. The Nikkei moved "
        f"{fmt(nikkei.loc[nikkei.context.eq('Noto'), 'week'].iloc[-1])}% from 29 Dec to 5 Jan but "
        f"{fmt(nikkei.loc[nikkei.context.eq('Noto'), 'C5'].iloc[-1])}% to the fifth close. The fifth "
        "close extends the horizon beyond the holiday week.",
        "## What was already moving",
        "Median week outcomes (n) for the high-intensity windows. Each row uses that market’s state. "
        "FX and stocks are in %, yields in bp. Both signs of the prior move and both volatility buckets "
        "contain the full stated denominator between them.",
        conditional,
        "For the three completed notices, USDJPY had fallen over the prior five closes in all three cases. "
        "No notice followed a five-close rise. See [all C12 splits and nearest comparisons](t12_states.md) "
        "for the full prior state. The JGB 2y control uses only yield curves released by the relevant "
        "pre-event close, with a five-day age cap. The [MoF timing note](https://www.mof.go.jp/english/"
        "policy/jgbs/reference/interest_rate/qa.htm) gives publication as 09:30 JST the next business day. "
        "The 10y is a retrospective market mark, which could still be unpublished when the event occurred. "
        "Positioning uses yen futures for FX and yen-denominated Nikkei futures for stocks. There is no "
        "corresponding JGB leveraged-fund series in the shared TFF data.",
        "## Inclusion and source checks",
        "- **Intensity screen.** Select maximum observed Japanese intensity (shindo) 6−, 6+ or 7. "
        "The JMA-derived archive supplies 35 rows from 2011 through 2024. Add five independently dated "
        "reports from 2025–26. Coverage in those two years is partial. The first qualifying tremor starts "
        "a 168-hour window. Later events inside it share the window, even when geographically distinct, "
        "as in Iwate and Yamanashi in June 2026. The [calendar](t12_calendar.csv) lists all 40 shocks "
        "and their 24 anchors. Shindo measures local shaking, so a high-magnitude offshore event can miss "
        "this screen.\n"
        "- **Notices.** Count a named Nankai megaquake advisory or a Hokkaido–Sanriku subsequent-earthquake "
        "notice separately from a tsunami warning. The 8 Aug 2024 and 9 Dec 2025 notices overlap the "
        "Hyuga-nada and Aomori quake windows, with identical daily endpoints. The chart shows each pair "
        "once. The 20 Apr 2026 notice adds a distinct week. The current notice contributes no weekly outcome.\n"
        "- **Evidence.** [Pinned public sources](t12_sources.csv) identify the archive files and retrieval "
        "times. The 2024 issue minute uses chronology entry s27 and the matching JMA bulletin ID "
        "in a contemporaneous link archive. The 2025 time matches an archived JMA bulletin. The 2026 times come "
        "from archived NHK reports. Entries s32, s34, s58, s62 and s63 identify the later quakes. The "
        "calendar lists the corroborating records, which do not all carry exact minutes.\n"
        "- **Intraday prices.** OANDA 16:59 NY minute closes match the daily closes in the available "
        "overlaps. In the [minute results](t12_notice_fx.csv), the December 2026 row uses Yahoo’s "
        "short-retention minute feed. Its final minute matches the shared 17:00 NY mark. A later replay "
        "without that raw response uses the [dated derived returns](t12_live_fx.csv). The live quote "
        "source differs from the historical minute source.",
    ]
    (CODE / "t12_tail.md").write_text("\n\n".join(text) + "\n")


def write_scan(frames, targets, notices, quakes, minute, amount):
    rows = []
    for r in notices.itertuples():
        rows.append([f"{r.context} · {r.event:%d %b %Y}", fmt(minute.at[r.context, "m60_bp"], 1),
                     fmt(r.USDJPY), fmt(r.Nikkei), fmt(r.JP10Y, 1)])
    for r in (quakes.iloc[0], quakes.iloc[-1]):
        rows.append([f"{r.context} · {r.event:%d %b %Y}", "—",
                     fmt(r.USDJPY), fmt(r.Nikkei), fmt(r.JP10Y, 1)])
    rows.append(["Shindo ≥6− · median (n=24)", "—", *(fmt(quakes[a].median()) for a in ASSETS)])
    summary = table(["Notice or quake, JST", "FX 1h bp", "USDJPY %", "Nikkei %", "JGB 10y bp"], rows)
    y = minute.loc["Hokkaido"]
    eq = frames["Quake", "Nikkei"]
    up, down = eq[eq.w > 0], eq[eq.w < 0]
    assert targets["Nikkei"].w > 0 and (notices.Nikkei_D0 > 0).all()
    body = [
        "**Keep the notice separate from the shock.** USDJPY fell in the first hour after all three prior "
        "notices but ended all three weeks above its prior NY close. Using the notice minute to exactly "
        "+168 hours, it rose twice. The Hokkaido notice came at 00:15 JST on 19 Dec "
        f"(10:15 NY on 18 Dec). Its first hour was {fmt(y.m60_bp, 1)} return bp. Starting one minute "
        "earlier flips the sign. Tokyo had closed. The 17 Dec JGB mark is stale by 1 day.",
        "FX 1h runs from the last minute close before the notice to +60 minutes. The other columns run "
        "from each market’s last close before the event to its last close within 168 hours.",
        summary,
        f"After a five-session Nikkei rise as on 18 Dec, its median earthquake-week move was "
        f"{fmt(up.week.median())}% (n={len(up)}) versus {fmt(down.week.median())}% after a fall (n={len(down)}). "
        "The first Nikkei close fell in 5/5 shindo 7 windows but rose after 3/3 notices. Two notices overlap "
        f"the 24 windows, and ¥{amount:.2f}tn of MoF yen buying overlapped Kumamoto in 2026. "
        "[Dates, clocks and tail paths](code/t12_tail.md).",
    ]
    publish("12", "Japan · Megaquake advisories and large shocks", "\n\n".join(body),
            "USDJPY fell in the first 60 minutes after 3/3 prior Japan notices but rose in 3/3 from "
            "the previous NY close to the last NY close within 168 hours.",
            3, "From the minute before each notice to exactly +168 hours USDJPY rose in 2/3. "
            "Two notices overlap the high-intensity quake sample. Tail context only.",
            list(ASSETS), wanted=[
                "Japan · Direct JMA and USGS catalogues and primary NHK pages are outside the allowlist. "
                "The JMA-derived intensity file ends in 2024. Five later shocks are individually sourced. "
                "The 18 Dec JGB 10y mark had yet to publish at cutoff."
            ])


def main():
    verify()
    inputs()
    history, active = calendar()
    amount = interventions()
    minute = notice_fx()
    frames, targets = register(history, active, minute)
    quakes, notices = diagnostics(frames, targets)
    low = tohoku_low(history.trigger.iloc[0])
    show_chart(quakes, notices)
    evidence(frames, targets, minute, low, amount)
    write_scan(frames, targets, notices, quakes, minute, amount)


if __name__ == "__main__":
    main()
