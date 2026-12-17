"""D01. Fed language in equity drawdowns, December 2026.

The pairs below record analyst readings. No price change is used to pick a
hawkish speech. The separate SEP panel uses the previous table's projection
for the same calendar year. Run with --verify to check primary passages.
"""
import argparse
import html
import json
import os
import re
import time
from pathlib import Path

import lxml.html
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import requests

from prices import CUT, daily, url
from treasury import treasury, curve_url

OUT = Path(__file__).resolve().parents[1]
WORK = Path(os.environ.get("D01_WORK", "/tmp/d01"))
CACHE = WORK / "t7"
FED = "https://www.federalreserve.gov"
SPEECHES = FED + "/json/ne-speeches.json"
CALENDAR = FED + "/monetarypolicy/fomccalendars.htm"
FUTURES = ("https://raw.githubusercontent.com/pst-group/pysystemtrade/"
           "bbf5cf823e16be1cca27493a94099eb8cf33f6e7/data/futures/multiple_prices_csv/FED.csv")
INSTRUMENT = FUTURES.replace("multiple_prices_csv/FED.csv", "csvconfig/instrumentconfig.csv")
WATCH = ("https://raw.githubusercontent.com/zuowood1234/cme-fedwatch-tracker/"
         "1d1e9beb175e4e048ce1ae50f2b9376d40c2def5/data/fedwatch_history.csv")
TOPIC = ("econom|inflat|monetar|employ|labor market|interest rate|hike|tighten|data|outlook|"
         "polic|mandate|stability|covid|price|navigating|something|hot housing|opening remarks|brief remarks")

# Prior, new, short text anchors, interpretation. A numeric key is a Chair
# press conference. An alphanumeric key is a Board speech. Links below.
PAIRS = [
    ("brainard20170905a", "brainard20180306a", "cautious about tightening policy further",
     "continued gradual increases in the federal funds rate", "Caution gives way to backing gradual hikes"),
    ("20211215", "20220126", "until labor market conditions have reached",
     "raise the federal funds rate at the March meeting", "Names March for conditional liftoff"),
    ("waller20211217a", "waller20220224a", "shortly after our asset purchases end",
     "100 basis points by the middle of this year", "Liftoff becomes 100bp by midyear"),
    ("20220126", "20220316", "raise the federal funds rate at the March meeting",
     "ongoing increases in the target range", "Liftoff becomes a series"),
    ("20220316", "powell20220321a", "move more quickly to remove accommodation",
     "more than 25 basis points at a meeting or meetings", "Specifies increments over 25bp as an option"),
    ("powell20220321a", "20220504", "more than 25 basis points at a meeting or meetings",
     "additional 50-basis-point increases should be on the table", "Several 50s in play, but rules out an active 75bp debate"),
    ("waller20220224a", "waller20220530a", "100 basis points by the middle of this year",
     "another 50 basis points for several meetings", "Repeated 50s and above neutral by year-end"),
    ("20220504", "20220615", "a 75-basis-point increase is not something the Committee is actively considering",
     "either a 50 basis point or a 75 basis point increase", "75bp becomes a live next move"),
    ("waller20220530a", "waller20220618a", "another 50 basis points for several meetings",
     "support a similar-sized move at our July meeting", "Would repeat June’s 75bp in July if data hold"),
    ("bowman20220221a", "bowman20220623a", "additional rate increases will be appropriate",
     "an additional rate increase of 75 basis points", "75bp next, then at least 50bp several times"),
    ("20220727", "powell20220826a", "appropriate to slow the pace of increases",
     "maintaining a restrictive policy stance for some time", "Emphasis shifts to duration and premature easing"),
    ("brainard20220405a", "brainard20220907a", "more neutral position later this year",
     "restrictive for some time", "Neutral gives way to sustained restraint"),
    ("waller20220714a", "waller20220909a", "a pace that is dependent on the incoming data",
     "until at least early next year", "Extends guidance for hikes into 2023"),
    ("20220921", "20221102", "4.6 percent at the end of next year",
     "ultimate level of interest rates will be higher than previously expected", "Higher terminal despite scope to slow"),
    ("20230503", "20230614", "no longer saying that we anticipate",
     "nearly all Committee participants view it as likely", "Further hikes likely despite the pause"),
    ("waller20230524a", "waller20230713a", "whether we should hike or skip",
     "two more 25-basis-point hikes", "Reveals a 50bp higher year-end path"),
]
# Quarterly SEP publications with the prior and event-date S&P drawdowns both
# >5% since the September 2015 table. Keep non-rises in the audit trail.
SEPS = ("20150917 20180321 20181219 20200610 20200916 20220316 20220615 20220921 "
        "20221214 20230322 20230614 20230920 20250319 20261209").split()


def load(path, link):
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        time.sleep(1)
        r = requests.get(link, timeout=50, allow_redirects=False)
        if r.status_code != 200:
            raise ValueError(f"Missing source {link}, HTTP {r.status_code}")
        path.write_bytes(r.content)
    return path


def source(key):
    if key.isdigit():
        return f"{FED}/mediacenter/files/FOMCpresconf{key}.pdf"
    return f"{FED}/newsevents/speech/{key}.htm"


def table_url(key):
    stem = "fomcprojtable" if key == "20220316" else "fomcprojtabl"
    return f"{FED}/monetarypolicy/{stem}{key}.htm"


def check_text(key, phrase):
    if key.isdigit():
        from pypdf import PdfReader
        pdf = PdfReader(load(CACHE / f"FOMCpresconf{key}.pdf", source(key)))
        body = " ".join(page.extract_text() for page in pdf.pages)
    else:
        raw = load(CACHE / f"{key}.htm", source(key)).read_text(encoding="utf-8-sig")
        body = lxml.html.fromstring(raw).text_content()
    def plain(s):
        return re.sub(r"[^a-z0-9]", "", s.lower())
    if plain(phrase) not in plain(body):
        raise ValueError(f"Check {phrase} in {source(key)}")


# Archived Board press conferences under the same drawdown filter. Older
# links roll off the current calendar. Preserve the dates and check the screen.
CONFERENCES = (
    "20110427 20110622 20111102 20120125 20120425 20120620 20120913 20121212 "
    "20150917 20180321 20181219 20190130 20200303 20200315 20200429 20200610 "
    "20200916 20220126 20220316 20220504 20220615 20220727 20220921 20221102 "
    "20221214 20230201 20230322 20230503 20230614 20230920 20231101 20250319 "
    "20250507 20261209"
).split()


def index(draw):
    for key in CONFERENCES:
        day = pd.Timestamp(key)
        assert draw.asof(day) < -5 and draw.asof(day - pd.Timedelta(days=1)) < -5
    # March 2020 emergency meetings had no published projections.
    assert set(SEPS) == {k for k in CONFERENCES if k >= "20150917" and k[4:6] in ("03", "06", "09", "12")
                         and k not in ("20200303", "20200315")}
    obj = json.loads(load(CACHE / "speeches.json", SPEECHES).read_text(encoding="utf-8-sig"))
    docs = pd.DataFrame([p for p in obj if p.get("d")])
    docs["d"] = pd.to_datetime(docs.d, format="mixed")
    docs = docs[docs.d.dt.normalize().between("2006-01-01", CUT)]
    days = pd.DatetimeIndex(docs.d.dt.normalize())
    drawdown = (draw.reindex(days, method="ffill").to_numpy() < -5) & (
        draw.reindex(days - pd.Timedelta(days=1), method="ffill").to_numpy() < -5)
    screened = docs[drawdown & docs.t.map(html.unescape).str.contains(TOPIC, case=False)]
    refs = dict(zip(screened.l.str.extract(r"/speech/(.*)\.htm")[0], screened.d))
    print("Speech entries, in drawdown, title screen:", len(docs), drawdown.sum(), len(screened))
    assert (len(docs), drawdown.sum(), len(screened)) == (1362, 634, 290)
    return refs


def futures():
    """Keep the vendor's 20–22 clock tags. Never subtract across different expiries."""
    raw = pd.read_csv(load(WORK / "public" / "pst_FED.csv", FUTURES), parse_dates=["DATETIME"])
    stamps = raw.DATETIME
    raw = raw[(stamps.dt.hour.between(20, 22)) & (stamps.dt.minute == 0) & (stamps.dt.second == 0)]
    lookup = {}
    for col in ("CARRY", "PRICE", "FORWARD"):
        month = pd.to_datetime((raw[col + "_CONTRACT"] // 100).astype(str), format="%Y%m")
        for dt, contract, price in zip(raw.DATETIME, month.dt.to_period("M"), raw[col]):
            if pd.notna(price):
                lookup[dt, contract] = 100 - price
    return lookup


def fedwatch():
    snap = load(WORK / "public" / "zuowood1234_cme-fedwatch-tracker_data_fedwatch_history.csv", WATCH)
    df = pd.read_csv(snap)
    rows = []
    for day in ["2026-12-09", "2026-12-10", "2026-12-14"]:
        for contract in ["ZQF7", "ZQH7", "ZQM7"]:
            group = df[(df.snapshot_date == day) & (df.contract == contract)]
            assert group.mid_price.nunique() == 1 and abs(group.prob_now.sum() - 100) < .3
            bounds = group.rate_range.str.extract(r"^(\d+)-(\d+)").astype(float)
            assert (bounds[1] - bounds[0]).eq(25).all() and bounds[0].is_unique
            post = np.average(bounds.mean(axis=1), weights=group.prob_now) / 100
            rows.append((day, contract, 100 - group.mid_price.iloc[0], post,
                         group.loc[bounds[0] >= 425, "prob_now"].sum()))
    return pd.DataFrame(rows, columns=["day", "contract", "avg_rate", "post", "p425"])


def match(book, earlier, anchor):
    month = anchor.to_period("M") + 6
    for hour in (22, 21, 20):
        start, end = (book.get((d + pd.Timedelta(hours=hour), month)) for d in (earlier, anchor))
        if start is not None and end is not None:
            return str(month), hour, end, round(100 * (end - start), 1)
    return "—", None, np.nan, np.nan


def projections(key):
    htmlfile = load(CACHE / f"sep{key}.htm", table_url(key))
    table = lxml.html.fromstring(htmlfile.read_text(encoding="utf-8-sig")).xpath("//table")[0]
    rows = [[" ".join(e.text_content().split()) for e in tr.xpath("./td|./th")] for tr in table.xpath(".//tr")]
    i = next(i for i, row in enumerate(rows) if row and row[0].startswith("Federal funds rate"))
    assert "projection" in rows[i + 1][0].lower() and rows[1][1] == str(int(key[:4]) + 1)
    return float(rows[i + 1][2]), float(rows[i][2])


def scan(verify=False):
    spx = daily("^GSPC")
    draw = (spx / spx.cummax() - 1) * 100
    speech = index(draw)
    ust = treasury()
    y = pd.DataFrame({"two": ust["2 Yr"], "slope": ust["10 Yr"] - ust["2 Yr"]})
    book = futures()
    print("Close, drawdown and peak", spx.iloc[-1], draw.iloc[-1], spx.idxmax(), spx.max())
    print(y.tail(5))
    assert round(spx.iloc[-1], 2) == 6984.58 and round(spx.max(), 2) == 7818.93
    assert round(draw.iloc[-1], 2) == -10.67 and spx.idxmax() == pd.Timestamp("2026-10-06")
    assert tuple(ust.loc["2026-12-14"]) == (4.72, 4.86) and tuple(ust.loc["2026-12-08"]) == (4.83, 5.01)

    def row(key, label):
        stamp = pd.Timestamp(key) + pd.Timedelta(hours=14, minutes=30) if key.isdigit() else speech[key]
        day = stamp.normalize()
        assert draw.asof(day) < -5 and draw.asof(day - pd.Timedelta(days=1)) < -5
        lag = int(stamp.hour * 60 + stamp.minute >= 15 * 60 + 30)
        pos = y.index.searchsorted(day + pd.Timedelta(days=lag))
        earlier, base = y.index[pos-1], y.index[pos]
        contract, hour, implied, move = match(book, earlier, base)
        result = dict(speaker=label, date=day, anchor=base, dd=draw.asof(day), m=contract,
                      hour=hour, ff=implied, change=move, two=y.two.loc[base],
                      slope=round(y.slope.loc[base] * 100), dy=round(100 * (y.two.loc[base] - y.two.loc[earlier])))
        # Use the same time tag as the +6 contract for every adjacent expiry.
        # Report only pairs present on BOTH days. The archive rotates its strip.
        if hour is not None:
            for n in (5, 7, 8):
                expiry = base.to_period("M") + n
                start, end = (book.get((d + pd.Timedelta(hours=hour), expiry)) for d in (earlier, base))
                if start is not None and end is not None:
                    result[f"ff{n}"] = end
                    result[f"delta{n}"] = round(100 * (end - start), 1)
        for months in [1, 3]:
            tail = y.loc[base + pd.DateOffset(months=months):]
            if len(tail):
                diff = (tail.iloc[0] - y.loc[base]) * 100
                result[f"two{months}"] = round(diff.two)
                result[f"slope{months}"] = round(diff.slope)
                result[f"end{months}"] = tail.index[0]
        return result

    speakers, dots = [], []
    for prior, key, before, after, reason in PAIRS:
        if verify:
            check_text(prior, before)
            check_text(key, after)
        name = "Powell" if key.isdigit() else re.match("[a-z]+", key).group().title()
        event = row(key, name)
        event["prior"], event["key"], event["why"] = prior, key, reason
        speakers.append(event)
    assert all(pd.notna(r["change"]) for r in speakers)
    for key in SEPS:
        old, new = projections(key)
        event = row(key, "SEP")
        event["prior"], event["key"], event["old"], event["new"] = old, key, old, new
        dots.append(event)
    talks = pd.DataFrame(speakers)
    assert talks.anchor.is_monotonic_increasing
    ends = pd.Timestamp.min
    for i, event in talks.iterrows():
        talks.loc[i, "first"] = event.anchor >= ends
        if event.anchor >= ends:
            ends = event.end1
    return talks, pd.DataFrame(dots), fedwatch()


def chart(first):
    ink, teal, red, grey = "#142F49", "#007F79", "#C24B3C", "#627587"
    fig, axes = plt.subplots(1, 2, figsize=(10.8, 5.3), dpi=170, sharey=True)
    fig.subplots_adjust(left=.218, right=.975, top=.755, bottom=.167, wspace=.14)
    fig.text(.026, .924, "Six of seven three-month flattenings came in 2022", fontsize=16,
             fontweight="bold", color=ink)
    fig.text(.027, .863, f"Firmer Fed guidance with the S&P 500 over 5% below its high   ·   {len(first)} episode starts",
             color=grey, fontsize=10.2)
    y = np.arange(len(first))
    for ax, measure, title, limits, ticks in zip(axes, ["two", "slope"], ["US 2y yield", "2s10s  ·  negative is flatter"],
                                                 [(-68, 156), (-73, 65)], [range(-50, 151, 50), range(-60, 61, 30)]):
        ax.set_xlim(*limits)
        ax.set_ylim(y[-1]+.53, -.53)
        ax.set_title(title + "   /   bp", fontsize=11.3, color=ink, loc="left", fontweight="bold", pad=9)
        ax.set_xticks(ticks)
        ax.set_axisbelow(True)
        ax.xaxis.grid(color="#D9E1E8", lw=.6)
        ax.axvline(0, color=grey, lw=1)
        marked = np.where(first.date.dt.year == 2022)[0]
        ax.axhspan(marked.min()-.5, marked.max()+.5, color="#EFF3F7", zorder=-2)
        a, b = first[measure + "1"], first[measure + "3"]
        ax.hlines(y, np.minimum(a, b), np.maximum(a, b), color="#ADBCC9", lw=1.8, zorder=2)
        ax.scatter(a, y, marker="o", facecolor="white", edgecolor=teal, lw=1.9, s=52, zorder=4, label="1 month")
        ax.scatter(b, y, marker="D", facecolor=red, edgecolor="white", lw=.7, s=58, zorder=3, label="3 months")
        ax.tick_params(axis="x", colors=grey, labelsize=9, length=0, pad=7)
        ax.tick_params(axis="y", colors=ink, labelsize=9.5, length=0, pad=10)
        ax.spines[:].set_visible(False)
    axes[0].set_yticks(y, [f"{r.date:%d %b %y}   {r.speaker}" for r in first.itertuples()])
    axes[1].legend(loc="lower right", bbox_to_anchor=(1.02, 1.13), frameon=False, ncols=2, fontsize=9.3,
                   labelcolor=ink, columnspacing=1.1, handletextpad=.3)
    fig.text(.027, .036, "Fed Board speeches and press conferences, US Treasury, S&P 500 via Yahoo  ·  Jan 2006–14 Dec 2026  ·  3m windows overlap",
             color=grey, fontsize=8.2)
    fig.savefig(OUT / "charts" / "t7_curve.png", facecolor="white")
    plt.close(fig)


def signed(x):
    return "—" if pd.isna(x) else (f"{x:+g}".replace("-", "−") if x else "0")


def report(talks, dots, watch):
    lines = [
        "# US curve | Speaker guidance, futures and the published policy path",
        "", "[Daily scan](../stands_out.md) · [Calculation](../code/t7_curve.py) · "
        "[Dated event outcomes](t7_curve.csv) · [Chart](../charts/t7_curve.png)", "",
        f"From January 2006 through 14 December 2026, I screened [Board speeches]({SPEECHES}) "
        f"and [Chair press conferences]({CALENDAR}). The S&P 500 had to close more than 5% below its running "
        f"high on both the prior session and the communication date (last close on holidays). "
        f"The [price index]({url('^GSPC')}) starts in January 1999. Out of 1,362 entries in the Board file, "
        "634 met the drawdown condition and 290 also matched the broad title filter in the code. "
        "I checked those texts for changes in the planned timing, size or persistence of tightening "
        "against earlier guidance from the same person, including press conferences for the Chair. "
        "The 34 drawdown press conferences since April 2011 are separate from the speech file.", "",
        "This is a manual selection. Ambiguous changes, inflation concern alone and simple repetitions of a vote "
        "are excluded. The date marks a change within this material. Regional bank speeches, interviews, testimony "
        "or other remarks may have delivered the message earlier. The first qualifying date starts an episode. "
        "Another can start at or after the first Treasury mark one calendar month later. Shifts within that window "
        "remain visible below. The three-month windows overlap.", "",
        "## Speaker evidence", "",
        "| Speaker | Earlier guidance | New guidance | What changed |",
        "|:--|:--|:--|:--|",
    ]
    for r, pair in zip(talks.itertuples(), PAIRS):
        def passage(name, text):
            date = pd.Timestamp(re.search(r"\d{8}", name).group())
            return f"[{date:%d %b %Y}]({source(name)}) “{text}”"
        lines.append(f"| {r.speaker} | {passage(r.prior, pair[2])} | {passage(r.key, pair[3])} | {r.why} |")
    lines += [
        "", "## Market response", "",
        f"[Treasury par yields]({curve_url(2026)}) use the first daily observation on or after the speech, "
        "moving to the next session for remarks at or after 15:30 ET. Forward observations are the first "
        "available on or after one or three calendar months from that mark. Slope is 10y less 2y. "
        "Columns marked Δ are in basis points. Positive Δ slope means steepening.", "",
        f"[30-day Fed funds futures]({FUTURES}) ([contract reference]({INSTRUMENT})) use 100 less price "
        "for the calendar month six months ahead. "
        "Δ FF is the change from the prior Treasury session for that same expiry, matching the latest common whole "
        "hour among 22, 21 and 20 in the archive. Its time zone is unspecified. I omitted the 23 tag because it "
        "sometimes appears to represent a different session. The expiry is matched across carry, price and "
        "forward columns even on roll dates. These are rounded market marks for monthly average effective rates. "
        "They include risk premia. Neither the futures nor yield move isolates the speech or removes other news.",
        "", "| Speech | First | Mark | SPX drawdown | FF expiry @ hour | FF % | Δ FF | 2y % | Δ 2y day | Slope bp | Δ 2y 1m / 3m | Δ slope 1m / 3m |",
        "|:--|:--|:--|--:|:--|--:|--:|--:|--:|--:|--:|--:|",
    ]
    def moves(r):
        return (f"{signed(r.two1)} / {signed(r.two3)} | "
                f"{signed(r.slope1)} / {signed(r.slope3)}")
    for r in talks.itertuples():
        lines.append(f"| {r.date:%Y-%m-%d} {r.speaker} | {'Yes' if r.first else '·'} | {r.anchor:%d %b} | "
                     f"{r.dd:.2f}% | {r.m} @ {r.hour:.0f} | {r.ff:.3f} | {signed(r.change)} | "
                     f"{r.two:.2f} | {signed(r.dy)} | {signed(r.slope)} | {moves(r)} |")
    lines += [
        "", "## Fed funds futures by delivery month", "",
        "Each cell gives the implied monthly average effective rate in % and the change in bp from the "
        "previous Treasury session. Month offsets start from the Treasury mark. The public file carries "
        "only three contracts at a time. A dash means no matched pair at the hour used above.", "",
        "| Speech | +5 months | +6 months | +7 months | +8 months |",
        "|:--|--:|--:|--:|--:|",
    ]
    for r in talks.itertuples():
        strip = [(r.ff5, r.delta5), (r.ff, r.change), (r.ff7, r.delta7), (r.ff8, r.delta8)]
        cells = [f"{v:.3f} / {signed(d)}" if pd.notna(v) else "—" for v, d in strip]
        lines.append(f"| {r.date:%Y-%m-%d} {r.speaker} | " + " | ".join(cells) + " |")
    lines += [
        "", "## When the projected policy path rose", "",
        "The December comparison is a separate screen. From September 2015, use Table 1 of the Summary of Economic "
        "Projections (SEP) for every publication meeting both drawdown conditions. Compare the median for the end "
        "of the following calendar year with the same year's median in the previous published projection. "
        "All qualifying dates appear here, including flat and lower revisions. The summary uses only higher "
        "revisions with mature outcomes. Some dates also feature in the speaker list. Do not add the samples.", "",
        "| SEP | SPX drawdown | Target year | Prior → new median % | Higher | Δ FF | Δ 2y day | Δ 2y 1m / 3m | Δ slope 1m / 3m |",
        "|:--|--:|--:|--:|:--|--:|--:|--:|--:|",
    ]
    for r in dots.itertuples():
        lines.append(f"| [{r.date:%Y-%m-%d}]({table_url(r.key)}) | {r.dd:.2f}% | {r.date.year+1} | "
                     f"{r.old:.1f} → {r.new:.1f} | {'Yes' if r.new > r.old else '·'} | {signed(r.change)} | "
                     f"{signed(r.dy)} | {moves(r)} |")
    lines += [
        "", "## December context", "",
        f"[Waller, 10 November]({source('waller20261110a')}) put a conditional 50bp hike on the table before the "
        "drawdown reached 5%. [Cook, 20 November](" + source("cook20261120a") + ") explained the case for "
        f"her [28 October dissent]({FED}/newsevents/pressreleases/monetary20261028a.htm). "
        f"[Warsh, 9 December]({source('20261209')}) reported the higher 2027 path but had not submitted a dot "
        f"himself (p. 1). He kept January open (pp. 9–10) and the distinction between 'tighter' and 'tight' "
        f"was already in his [28 October remarks]({source('20261028')}) (p. 2). The "
        f"[9 December decision]({FED}/newsevents/pressreleases/monetary20261209a.htm) "
        "raised the target range by 25bp to 4–4.25%.", "",
        f"At the 14 December close the S&P stood at 6,984.58, down 10.67% from the 6 October high close "
        "of 7,818.93. The 2y and 10y were 4.72% and 4.86%. On 8 December, before the decision, they "
        "had been 4.83% and 5.01%.", "",
        f"[Public CME FedWatch mirror]({WATCH}), [scheduled at 08:50 SGT]({WATCH.replace('data/fedwatch_history.csv','README.md')}). "
        "These snapshots precede the corresponding New York closes. The 9 December row predates the decision, "
        "10 December follows it. The 14 December row is an earlier observation than the Monday close. "
        "The futures columns are 100 less contract mid for monthly effective rates. Post-meeting midpoints use "
        "the weighted midpoint of each published target range, normalising rounded probabilities. "
        "The malformed current-target field is ignored.", "",
        "| Date, SGT | Jan / Mar / Jun 2027 futures % | Jan / Mar / Jun post-meeting % | Jan target ≥4.25–4.50% |",
        "|:--|--:|--:|--:|",
    ]
    for day, block in watch.groupby("day"):
        rates = " / ".join(f"{x:.4f}" for x in block.avg_rate)
        post = " / ".join(f"{x:.4f}" for x in block.post)
        lines.append(f"| {day} | {rates} | {post} | {block.p425.iloc[0]:.1f}% |")
    lines += ["", "Sources retrieved 15 December 2026. Trading dates after March 2024 are absent "
              "from the historical contract file. The December 2026 strip above uses a separate archive."]
    (OUT / "tables" / "t7_sources.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--verify", action="store_true")
    speakers, seps, fw = scan(args.parse_args().verify)
    first = speakers[speakers["first"].eq(True)]
    rising = seps[seps.new.gt(seps.old)].dropna(subset=["two1"])
    for name, cohort in [("All turns", speakers), ("Episodes", first),
                         ("FF 6m rose", first[first.change > 0]), ("FF 6m flat or lower", first[first.change <= 0]),
                         ("2022", first[first.date.dt.year.eq(2022)]), ("Higher median", rising)]:
        cols = ["change", "dy", "two1", "slope1", "two3", "slope3"]
        print(name, len(cohort), cohort[cols].median().to_dict(),
              "2y up / flatter at 3m", sum(cohort.two3 > 0), sum(cohort.slope3 < 0))
    for subdir in ("charts", "tables"):
        (OUT / subdir).mkdir(parents=True, exist_ok=True)
    fields = {"date": "date", "speaker": "speaker", "first": "episode_start", "anchor": "mark_date",
              "dd": "spx_dd_pct", "m": "ff_expiry", "hour": "ff_archive_hour", "ff": "ff_implied_pct",
              "change": "ff_day_bp", "two": "ust2_pct", "dy": "ust2_day_bp", "slope": "slope_bp",
              "end1": "end_1m", "two1": "d_ust2_1m_bp", "slope1": "d_slope_1m_bp",
              "end3": "end_3m", "two3": "d_ust2_3m_bp", "slope3": "d_slope_3m_bp"}
    for n in (5, 7, 8):
        fields[f"ff{n}"] = f"ff_{n}m_implied_pct"
        fields[f"delta{n}"] = f"ff_{n}m_day_bp"
    speakers[list(fields)].rename(columns=fields).round(4).to_csv(
        OUT / "tables" / "t7_curve.csv", index=False, date_format="%Y-%m-%d")
    chart(first)
    report(speakers, seps, fw)
