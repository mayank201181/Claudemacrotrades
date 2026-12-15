"""Calendar context for US equity index prices, without resampling or forecasts.

Run seasonal.py WORK OUTPUT [--cutoff ISO-UTC] after the core cash build.
The live query is the most recent known close for each instrument. The
candidate year establishes the desired calendar day, even when that day
rolls back to a close in an earlier month. Raw prices stay in WORK.
"""
from __future__ import annotations

import argparse
import base64
from calendar import monthrange
from dataclasses import dataclass
import gzip
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import exchange_calendars as xc
import numpy as np
import pandas as pd

import chartbook


MARKETS = {"SPX": "S&P 500", "NDX": "Nasdaq 100"}
MONTH = 365.2425 / 12
PRIOR = 20
RECENT = 20
GROUPS = {
    "all": "All years",
    "recent": f"Latest {RECENT} years",
    "down5": "5-session loss",
    "down20": "20-session loss",
    "both": "Both negative",
}
SEGMENTS = ("to_month_end", "next_month", "to_next_month_end")


def iso(d):
    return d.strftime("%Y-%m-%d")


def change(start, end):
    return 100. * (end-start) / start


def pct(x):
    if not np.isfinite(x):
        return "—"
    if abs(x) < .005:
        return "0.00%"
    return f"{x:+.2f}%".replace("-", "−")


def frame_csv(frame, path):
    frame.to_csv(path, index=False, float_format="%.12g", lineterminator="\n")


def source(work, asset, cutoff):
    raw = pd.read_csv(work / "core" / "bars" / (asset + ".csv"), float_precision="round_trip")
    cut = pd.to_datetime(raw.cut_utc, utc=True, format="mixed")
    known = pd.to_datetime(raw.get("available_utc", cut), utc=True, format="mixed")
    ok = cut.le(cutoff) & known.le(cutoff)
    index = pd.DatetimeIndex(raw.loc[ok, "date"])
    if index.empty or not index.is_unique or not index.is_monotonic_increasing:
        raise ValueError(f"{asset} needs distinct ordered closes")
    values = raw.loc[ok, "close"].to_numpy(float)
    if not (np.isfinite(values) & (values > 0)).all():
        raise ValueError(f"Invalid index closes in {asset}")
    if (index > cutoff.tz_convert("America/New_York").tz_localize(None)).any():
        raise ValueError(f"Future exchange date in {asset}")
    s = pd.Series(values, index=index, name=asset)
    return s, known[ok].iloc[-1].isoformat()


@dataclass
class Case:
    fields: dict
    path: dict


def path(prices, left, match, end, label, note):
    dates = prices.index[left:end+1]
    span = prices.iloc[left:end+1].to_numpy()
    x = (dates-prices.index[match]).days / MONTH
    z = change(prices.iloc[match], span)
    return chartbook.curve(label, [iso(d) for d in dates], z, match-left, x=x, note=note)


def trail(prices, left, i, n):
    if i-left < n:
        return np.nan
    return change(prices.iloc[i-n], prices.iloc[i])


def compare(prices, available):
    idx = prices.index
    t = idx[-1]
    anchor = t.to_period("M")
    first = np.zeros(len(idx), dtype=int)
    stops = np.r_[False, np.diff(idx.to_numpy(dtype="datetime64[D]")).astype(int) > 14]
    first[stops] = np.flatnonzero(stops)
    first = np.maximum.accumulate(first)
    last = len(idx)-1
    if last-first[last] < PRIOR:
        raise ValueError(f"{prices.name} has insufficient recent history")
    query = dict(asset=prices.name, data_first=iso(idx[0]), as_of=iso(t), available_utc=available,
                 target_month=str(anchor), following_month=str(anchor+1),
                 start=iso(idx[last-PRIOR]), prior_5_pct=trail(prices, first[last], last, 5),
                 prior_20_pct=trail(prices, first[last], last, 20),
                 weekend_closes=int((idx.weekday >= 5).sum()))
    live = path(prices, last-PRIOR, last, last, "Current", "")
    past, attempts = [], []
    for year in range(t.year-1, idx[0].year-1, -1):
        month = pd.Period(year=year, month=t.month, freq="M")
        wanted = pd.Timestamp(year, t.month, min(t.day, monthrange(year, t.month)[1]))
        i, a, b = (int(idx.searchsorted(d, side="right"))-1 for d in
                   (wanted, month.end_time.normalize(), (month+1).end_time.normalize()))
        reason = ""
        if i < 0:
            reason = "no close by anniversary"
        elif i == first[i]:
            reason = "no earlier contiguous close for overlay"
        elif (wanted-idx[i]).days > 14:
            reason = "last close more than 14 calendar days before anniversary"
        elif idx[a].to_period("M") != month or idx[b].to_period("M") != month+1:
            reason = "one or both target months missing"
        elif first[i] != first[b]:
            reason = "gap above 14 calendar days in continuation"
        elif b >= last-PRIOR or b+1 >= len(idx):
            reason = "incomplete or overlapping continuation"
        attempts.append(dict(asset=prices.name, year=year, nominal=iso(wanted),
                             match=iso(idx[i]) if i >= 0 else "",
                             status="excluded" if reason else "included", reason=reason))
        if reason:
            continue
        left = max(i-PRIOR, first[i])
        five = trail(prices, left, i, 5)
        twenty = trail(prices, left, i, 20)
        p, pe, pn = prices.iloc[[i, a, b]].to_numpy()
        stub = change(p, pe)
        second = change(pe, pn)
        full = change(p, pn)
        seq = prices.iloc[i:b+1]
        row = dict(asset=prices.name, as_of=query["as_of"], year=year,
                   nominal=iso(wanted), day_clipped=wanted.day != t.day,
                   roll_days=(wanted-idx[i]).days, start=iso(idx[left]), match=iso(idx[i]),
                   month_end=iso(idx[a]), next_month_end=iso(idx[b]),
                   prior_sessions=i-left, to_month_end_sessions=a-i,
                   next_month_sessions=b-a, to_next_month_end_sessions=b-i,
                   prior_5_pct=five, prior_20_pct=twenty,
                   to_month_end_pct=stub, next_month_pct=second, to_next_month_end_pct=full,
                   low_from_match_pct=change(p, seq.min()), low_date=iso(seq.idxmin()),
                   high_from_match_pct=change(p, seq.max()), high_date=iso(seq.idxmax()),
                   recent=len(past)<RECENT, down5=five<0, down20=twenty<0,
                   both=(five < 0 and twenty < 0))
        note = (f'{iso(idx[i])} to {iso(idx[a])} {pct(stub)} · '
                f'{idx[b]:%B} alone {pct(second)} · through {iso(idx[b])} {pct(full)}. '
                f'Prior 5 and 20 sessions {pct(five)} and {pct(twenty)}.')
        past.append(Case(row, path(prices, left, i, b, str(year), note)))
    if not past:
        raise ValueError(f"{prices.name} has no completed seasonal comparisons")
    return Case(query, live), past, attempts


def cohort(past, group):
    return list(past) if group == "all" else [item for item in past if item.fields[group]]


def page_id(asset, group, batch):
    return f"{asset}_{group}_{batch[0].fields['year']}_{batch[-1].fields['year']}"


def summary(asset, live, members, group, links):
    rows = []
    for part in SEGMENTS:
        values = np.array([item.fields[part+"_pct"] for item in members], float)
        stats = dict(asset=asset, as_of=live.fields["as_of"], group=group, slice=part,
                     n=len(values), up=int((values>0).sum()), flat=int((values==0).sum()),
                     down=int((values<0).sum()),
                     zero_sessions=sum(int(m.fields[part+"_sessions"]==0) for m in members),
                     first_match=members[-1].fields["match"] if members else "",
                     last_match=members[0].fields["match"] if members else "",
                     pages=len(links), chart=links[0] if links else "")
        if len(values):
            lo = members[int(np.argmin(values))].fields
            hi = members[int(np.argmax(values))].fields
            q = np.percentile(values, [0, 25, 50, 75, 100])
            stats.update(low_pct=q[0], q25_pct=q[1], median_pct=q[2], q75_pct=q[3], high_pct=q[4],
                         low_match=lo["match"], high_match=hi["match"])
        rows.append(stats)
    return rows


def pages_for(live, past, group):
    members = cohort(past, group)
    fields = live.fields
    asset = fields["asset"]
    t = pd.Timestamp(fields["as_of"])
    final = (t.to_period("M")+1).end_time
    pages, links = [], []
    for i in range(0, len(members), 5):
        block = members[i:i+5]
        key = page_id(asset, group, block)
        url = "seasonal.html#"+key
        links.append(url)
        for rank, item in enumerate(block, 1):
            item.fields[group+"_chart"] = url
            item.fields[group+"_line"] = rank
        n = len(block)
        years = str(block[0].fields["year"]) if n == 1 else (
            f'{block[-1].fields["year"]}–{block[0].fields["year"]}')
        v = [item.fields["to_next_month_end_pct"] for item in block]
        group_title = "5- and 20-session losses" if group == "both" else GROUPS[group]
        page = chartbook.page(
            key, f"{MARKETS[asset]} · {years}",
            f'{group_title} · {t:%d %b} or prior close to end of {final:%b}',
            "From match (%)", live.path, [item.path for item in block],
            category="Seasonal paths  /  "+asset, clock="Months from matched close",
            description=(f'This page only · {sum(x>0 for x in v)} of {n} higher through {final:%B}, '
                         f'median {pct(np.median(v))}. Tap a year for both month-end moves.'),
            foot=(f'The dark line ends on {iso(t)}. All paths equal zero at the matched close. '
                  'Spacing uses elapsed calendar days. Dates roll back to the last observed close.'))
        pages.append(page)
    return pages, summary(asset, live, members, group, links)

def add_context(current, episodes):
    """Describe the position of the latest moves without conditioning on outcomes."""
    q = current.fields
    q["years"] = len(episodes)
    q["rolled_back"] = sum(r.fields["roll_days"] > 0 for r in episodes)
    q["day_clipped"] = sum(r.fields["day_clipped"] for r in episodes)
    for n in (5, 20):
        key = f"prior_{n}_pct"
        flag = f"at_or_below_current_{n}"
        for r in episodes:
            r.fields[flag] = r.fields[key] <= q[key]
        q["n_compared_"+str(n)] = sum(np.isfinite(r.fields[key]) for r in episodes)
        q["n_"+flag] = sum(r.fields[flag] for r in episodes)
    for r in episodes:
        r.fields["at_or_below_current_both"] = (
            r.fields["at_or_below_current_5"] and r.fields["at_or_below_current_20"])
    q["n_at_or_below_current_both"] = sum(r.fields["at_or_below_current_both"] for r in episodes)


def cell(r):
    return f'{pct(r["median_pct"])} · {r["up"]}/{r["n"]}' if r["n"] else "—"


def periods(q):
    this = pd.Period(q["target_month"], freq="M")
    name = "year-end" if this.month == 12 else this.strftime("%B")+" end"
    return name, (this+1).strftime("%B")


def at_month_end(q):
    """Compare the actual latest close to the final scheduled US session."""
    day = pd.Timestamp(q["as_of"])
    end = day.to_period("M").end_time.normalize()
    return xc.get_calendar("XNYS").date_to_session(end, direction="previous") == day


def write_text(output, datasets, summaries, pages, cutoff):
    records = {(r["asset"], r["group"], r["slice"]): r for r in summaries}
    latest = [live.fields for live, _ in datasets.values()]
    subject = " and ".join(dict.fromkeys(pd.Timestamp(q["as_of"]).strftime("%d %B") for q in latest))
    lines = [f"# US equity seasonality from {subject}", ""]
    for q in latest:
        a = q["asset"]
        first, second = periods(q)
        complete = at_month_end(q)
        segment = "next_month" if complete else "to_month_end"
        full = records[a, "all", segment]
        recent = records[a, "recent", segment]
        when = f'rose in {second} alone' if complete else f'rose into {first}'
        lines.append(f'- **{a}** {when} in {full["up"]} of {full["n"]} years '
                     f'(median {pct(full["median_pct"])}). Over the latest {recent["n"]} years '
                     f'the median was {pct(recent["median_pct"])}.')
    closed = [q["asset"] for q in latest if at_month_end(q)]
    if closed:
        lines += ["", f'**The first month has closed for {" and ".join(closed)}.** '
                  'Use the middle column below for the next month alone. The other columns start at historical '
                  'calendar anniversaries, which can precede the last session of their month even when no '
                  'sessions remain this year.']
    if all(q["prior_5_pct"] < 0 and q["prior_20_pct"] < 0 for q in latest):
        counts = " and ".join(f'{q["n_at_or_below_current_both"]} of {q["n_compared_20"]} {q["asset"]} dates'
                              for q in latest)
        lines += ["", "**Matching the size of both declines narrows the sample.** "
                  f"On {counts}, both the five- and twenty-session returns were at least as low "
                  "as the corresponding current returns. The loss groups below match the signs "
                  "of the moves and include smaller pullbacks."]
    lines += ["", "[All dated overlays](seasonal.html) · [Year by year](seasonal_years.csv) · "
              "[Distributions](seasonal_summary.csv) · [Latest observations](seasonal_current.csv) · "
              "[Calendar audit](seasonal_coverage.csv) · [Chart index](seasonal_charts.csv) · [Checks](seasonal_checks.csv)", "",
              "**Reading the tables.** Each cell shows the median percentage change, then the number "
              "of positive years divided by all years in that row. The last column starts at the "
              "matched close. The middle column starts at the first month-end. The medians need not add up. "
              "Each row links to its first page, with up to five historical paths per page.", ""]
    for a, (current, episodes) in datasets.items():
        q = current.fields
        first, second = periods(q)
        lines += [f"## {MARKETS[a]} · {a}", "",
                  f'Close on **{q["as_of"]}**. Five sessions {pct(q["prior_5_pct"])}, '
                  f'twenty sessions {pct(q["prior_20_pct"])}. The comparison spans '
                  f'{episodes[-1].fields["match"]} to {episodes[0].fields["match"]}.', "",
                  f"| Prior moves | To {first} | {second} alone | Through {second} end |",
                  "|---|---:|---:|---:|"]
        for g, title in GROUPS.items():
            group = [records[a, g, part] for part in SEGMENTS]
            link = f'[{title}]({group[0]["chart"]})' if group[0]["n"] else title
            lines.append("| "+" | ".join([link]+[cell(r) for r in group])+" |")
        full = records[a, "all", SEGMENTS[-1]]
        negative = records[a, "both", SEGMENTS[-1]]
        lines += ["", f'Across all years, the middle half of moves through {second} end ran from '
                  f'{pct(full["q25_pct"])} to {pct(full["q75_pct"])}. The full range was '
                  f'{pct(full["low_pct"])} to {pct(full["high_pct"])}.']
        if negative["n"]:
            following = records[a, "both", "next_month"]
            lines[-1] += (f' After losses over both trailing periods, the range was '
                          f'{pct(negative["low_pct"])} to {pct(negative["high_pct"])}. '
                          f'{second} alone rose in {following["up"]} of those {following["n"]} years '
                          f'(median {pct(following["median_pct"])}).')
        empty = records[a, "all", SEGMENTS[0]]["zero_sessions"]
        if empty:
            lines += ["", f"In {empty} years the matched close was the last quote of the month. "
                      f"The move to {first} was then zero by construction."]
        pictured = "both" if (q["prior_5_pct"] < 0 and q["prior_20_pct"] < 0 and negative["n"]) else "all"
        lines += ["", f"![{a} · {GROUPS[pictured]}](seasonal_charts/{a}_{pictured}.png)"]
        if pictured == "both":
            lines += ["", f"[Most recent calendar matches](seasonal_charts/{a}_all.png)"]
        severe = [c.fields for c in episodes if c.fields["at_or_below_current_both"]]
        if q["prior_5_pct"] < 0 and q["prior_20_pct"] < 0 and 0 < len(severe) <= 8:
            lines += ["", f"**Dates with both declines at least as large as on {q['as_of']}.** "
                      "Individual outcomes illustrate the small sample.", "",
                      f"| Matched close | Prior 5 | Prior 20 | To {first} | Through {second} end |",
                      "|---|---:|---:|---:|---:|"]
            for r in severe:
                lines.append(f'| [{r["match"]}]({r["all_chart"]}) | {pct(r["prior_5_pct"])} | '
                             f'{pct(r["prior_20_pct"])} | {pct(r["to_month_end_pct"])} | '
                             f'{pct(r["to_next_month_end_pct"])} |')
        lines += [""]
    lines += ["## Dates and interpretation", "",
              f'- **Cutoff** {cutoff:%Y-%m-%d %H:%M:%S UTC}. '
              'Each market uses its last available close. A refresh in another month compares that '
              'month and the month immediately after it. The current line stops at zero.',
              '- **Calendar match.** Take the same month and day in each earlier year. '
              'Use the last calendar day for a shorter month and the last observed close on or before '
              'that date for a weekend, holiday or missing observation. Each month ends at its last '
              'observed close. The calendar audit records each attempted year, including exclusions.',
              '- **History.** '+". ".join(
                  f'{q["asset"]} begins {q["data_first"]} and {q["rolled_back"]} matches roll back'
                  for q in latest)+'. '+
              ('These files contain weekday closes only. Early US markets sometimes traded on Saturdays. '
               'We cannot recover those Saturday closes from these series. ' if
               all(q["weekend_closes"] == 0 for q in latest) else '')+
              'The S&P series includes a predecessor index. Changing constituents, exchange schedules '
              'and holidays limit comparisons. [Daily sources](../cash_notes.md).',
              '- **Measurements.** Returns use closing price indices and exclude dividends. '
              'The prior five and twenty sessions each measure the net return ending at the match. '
              'The “Both negative” row requires losses on each horizon. Missing lookbacks fail that condition. '
              'The recent group contains the latest twenty eligible years. Groups overlap. '
              'SPX and NDX also share exposure to many of the same stocks.',
              '- **Path display.** Each line begins up to twenty sessions before its match. '
              'Every value is the percentage difference from that line’s matched close. Historical '
              'lines continue through the following month-end. No missing close is filled. The x-axis '
              'uses calendar days divided by 365.2425/12. A gap above fourteen days breaks a path. '
              'Select a dated line to see the two month-end moves.',
              f'- **Coverage.** {sum(len(items) for _, items in datasets.values())} distinct market-years '
              f'appear across {len(pages)} pages. Repeated years in the subsets are the same episodes. '
              'The calendar counts describe the observed sample. They carry no forecasting-skill assessment.',
              ""]
    (output/"seasonal.md").write_text("\n".join(lines), encoding="utf-8")

def audit(output, sources):
    """Read rendered files back and compare each point with the observed closes."""
    payload = re.search(r'id="book">([^<]+)</script>', (output/"seasonal.html").read_text())[1]
    if payload.startswith("gzip:"):
        payload = gzip.decompress(base64.b64decode(payload[5:]))
    pages = json.loads(payload)["pages"]
    index = pd.read_csv(output/"seasonal_charts.csv").set_index(["chart", "rank"])
    years = pd.read_csv(output/"seasonal_years.csv")
    summary_table = pd.read_csv(output/"seasonal_summary.csv")
    trials = pd.read_csv(output/"seasonal_coverage.csv")
    checks = []

    def passed(check, detail):
        checks.append(dict(check=check, status="PASS", detail=detail))

    assert not years.duplicated(["asset", "year"]).any()
    assert not summary_table.duplicated(["asset", "group", "slice"]).any()
    assert len(years) == trials.status.eq("included").sum()
    assert len(summary_table) == len(MARKETS)*len(GROUPS)*len(SEGMENTS)
    passed("Annual coverage", f"{len(years)} eligible of {len(trials)} market-years")
    lookup = {}
    for r in years.itertuples():
        s = sources[r.asset]
        dates = s.index
        want = pd.Timestamp(r.nominal)
        last = dates[-1]
        assert want.year == r.year and want.month == last.month
        assert want.day == min(last.day, want.days_in_month)
        assert iso(dates[dates <= want].max()) == r.match
        m = want.to_period("M")
        for target, label in [(m, r.month_end), (m+1, r.next_month_end)]:
            assert iso(dates[dates.to_period("M")==target].max()) == label
        assert r.next_month_end < iso(dates[-1-PRIOR])
        p = s.loc[[r.match, r.month_end, r.next_month_end]].to_numpy()
        vals = 100 * (p[[1,2,2]] / p[[0,1,0]] - 1)
        observed = [r.to_month_end_pct, r.next_month_pct, r.to_next_month_end_pct]
        assert np.allclose(observed, vals, atol=1.e-9, rtol=0)
        j = dates.get_loc(r.match)
        for n in (5, 20):
            if r.prior_sessions >= n:
                move = 100*(s.iloc[j]/s.iloc[j-n]-1)
                assert abs(move-getattr(r, f"prior_{n}_pct")) <= 1e-9
                assert (move < 0) == getattr(r, f"down{n}")
        assert r.both == (r.down5 and r.down20)
        for group in GROUPS:
            pointer = getattr(r, group+"_chart")
            if group != "all" and not getattr(r, group):
                assert pd.isna(pointer)
                continue
            key = pointer.split("#")[1], int(getattr(r, group+"_line"))
            assert key not in lookup
            lookup[key] = r
    passed("Observed anchors and month ends", f"{len(years)} matched and both month ends checked")
    passed("Close arithmetic", f"{len(years)*3} forward moves and available prior returns")
    for r in summary_table.itertuples():
        z = years[years.asset == r.asset].sort_values("year", ascending=False)
        if r.group == "recent":
            z = z.iloc[:RECENT]
        elif r.group != "all":
            z = z[z[r.group]]
        v = z[r.slice+"_pct"]
        assert len(v) == r.n and (v>0).sum() == r.up and (v<0).sum() == r.down
        assert r.n == r.up + r.down + r.flat
        if r.n:
            assert np.allclose([r.low_pct, r.q25_pct, r.median_pct, r.q75_pct, r.high_pct],
                               v.quantile([0, .25, .5, .75, 1]), rtol=0, atol=1.e-9)
    passed("Distributions", f"{len(summary_table)} summary rows reconciled to year-by-year CSV")
    count, plotted = 0, 0
    assert index.index.is_unique
    for p in pages:
        key = p["key"]
        asset = key.split("_")[0]
        s = sources[asset]
        assert 2 <= len(p["lines"]) <= 6
        for rank, line in enumerate(p["lines"]):
            item = index.loc[(key, rank)]
            if rank == 0:
                dates = iso(s.index[-1-PRIOR]), iso(s.index[-1]), iso(s.index[-1])
            else:
                case = lookup.pop((key, rank))
                dates = case.start, case.match, case.next_month_end
            assert tuple(line[x] for x in ("start", "end", "through")) == dates
            assert (item.start, item.match, item.through) == dates
            assert item.figure == "seasonal.html#"+key
            span = s.loc[dates[0]:dates[-1]]
            expected = 100*(span/s.loc[dates[1]]-1)
            hours = span.index - pd.Timestamp(dates[1])
            assert np.allclose(line["y"], expected, atol=5.00001e-6, rtol=0)
            assert np.allclose(line["x"], hours.days*12/365.2425, atol=5.00001e-6, rtol=0)
            assert line["zero"] == span.index.get_loc(dates[1])
            count += 1
            plotted += len(expected)
    assert count == len(index) and not lookup
    passed("Every chart", f"{len(pages)} pages, {count} lines, {plotted:,} date and return coordinates")
    urls = re.findall(r"\]\((seasonal[^)]+)\)", (output/"seasonal.md").read_text())
    assert urls
    for url in urls:
        item, _, reference = url.partition("#")
        assert item == "seasonal_checks.csv" or (output/item).is_file()
        if reference:
            assert reference in set(index.index.get_level_values("chart"))
    passed("Reader links", f"{len(urls)} local file and overlay links")
    frame_csv(pd.DataFrame(checks), output/"seasonal_checks.csv")


def check_rolls(work, cutoff):
    """Use actual historical sessions to exercise leap days and earlier months."""
    examples = []
    for asset in MARKETS:
        s, _ = source(work, asset, cutoff)
        ix = s.index
        candidates = ix[ix.year < ix[-1].year]
        for dates in [candidates[(candidates.month == 2) & (candidates.day == 29)],
                      candidates[candidates.day == 1],
                      candidates[candidates.is_month_end]]:
            if dates.empty:
                continue
            here = dates[-1]
            test = s.loc[:here]
            live, past, attempts = compare(test, "historical replay")
            assert live.fields["as_of"] == iso(here)
            for case in past:
                f = case.fields
                ref = pd.Timestamp(f["nominal"])
                assert f["match"] == iso(test.loc[:ref].index.max())
                assert pd.Timestamp(f["next_month_end"]).to_period("M") == ref.to_period("M")+1
                assert f["next_month_end"] < live.fields["start"]
                assert f["day_clipped"] == (ref.day < here.day)
            examples.append((asset, iso(here), len(past), len(attempts)))
    return examples


def build(work: Path, output: Path, cutoff: pd.Timestamp) -> None:
    work, output = Path(work), Path(output)
    cutoff = pd.to_datetime(cutoff, utc=True)
    folder = output/"seasonal_charts"
    folder.mkdir(exist_ok=True, parents=True)
    pages, summaries, years, attempts = [], [], [], []
    datasets, sources = {}, {}
    for asset in MARKETS:
        prices, available = source(work, asset, cutoff)
        live, past, tried = compare(prices, available)
        add_context(live, past)
        datasets[asset] = live, past
        sources[asset] = prices
        for group in GROUPS:
            rendered, rows = pages_for(live, past, group)
            pages.extend(rendered)
            summaries.extend(rows)
            if group in ("all", "both") and rendered:
                chartbook.png(rendered[0], folder/(asset+"_"+group+".png"))
        years.extend(case.fields for case in past)
        attempts.extend(tried)
    current = pd.DataFrame([live.fields for live, _ in datasets.values()])
    history = pd.DataFrame(years)
    for group in GROUPS:
        for suffix in ("_chart", "_line"):
            column = group + suffix
            if column not in history:
                history[column] = pd.NA
        history[group+"_line"] = history[group+"_line"].astype("Int64")
    refs = [group+suffix for group in GROUPS for suffix in ("_chart", "_line")]
    history = history[[c for c in history if c not in refs]+refs]
    frame_csv(current, output/"seasonal_current.csv")
    frame_csv(history, output/"seasonal_years.csv")
    frame_csv(pd.DataFrame(summaries), output/"seasonal_summary.csv")
    frame_csv(pd.DataFrame(attempts), output/"seasonal_coverage.csv")
    chartbook.save_book(output/"seasonal.html", "US equities · calendar comparisons", pages=pages)
    chartbook.write_index(output/"seasonal_charts.csv", pages, "seasonal.html")
    write_text(output, datasets, summaries, pages, cutoff)
    audit(output, sources)


def verify_refresh(work, output, cutoff):
    """Rerun in a private directory, then replay a non-December leap day."""
    with TemporaryDirectory(dir=work) as folder:
        temp = Path(folder)
        build(work, temp, cutoff)
        artifacts = [p for p in temp.rglob("*") if p.is_file()]
        for p in artifacts:
            assert p.read_bytes() == (output/p.relative_to(temp)).read_bytes(), p.name
        print("Identical rebuilt files", len(artifacts))
        s, _ = source(work, "SPX", cutoff)
        leap = s.index[(s.index.month == 2) & (s.index.day == 29)]
        if len(leap):
            past = pd.Timestamp(leap[-1], tz="UTC") + pd.Timedelta(hours=23)
            build(work, temp/"leap", past)
            summary = pd.read_csv(temp/"leap"/"seasonal_current.csv")
            assert summary.following_month.eq(str(leap[-1].to_period("M")+1)).all()
            print("Complete leap-day replay", iso(leap[-1]))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("work", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--cutoff")
    cli.add_argument("--check-rolls", action="store_true")
    cli.add_argument("--verify-refresh", action="store_true")
    args = cli.parse_args()
    as_of = pd.to_datetime(args.cutoff or (args.work/"core/as_of.txt").read_text().strip(), utc=True)
    build(args.work, args.output, as_of)
    if args.check_rolls:
        print("Historical roll checks", check_rolls(args.work, as_of))
    if args.verify_refresh:
        verify_refresh(args.work, args.output, as_of)
