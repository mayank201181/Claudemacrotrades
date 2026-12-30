"""Compose the twelve topic fragments. The ranking is an editorial judgment for 21–31 Dec."""
from io import BytesIO
import json
from pathlib import Path
import re

import pandas as pd

from sources import CHARTS, CODE, END, PINS, WORK, read_git, verify

# Each link goes to the evidence behind the short line.
LEADS = [
    ("t05_audit.md#eia-releases-around-christmas", "Price February WTI call spreads for 23 Dec",
     "Prior close to EIA issue-date close in 2011–25, WTI rose 12/14 on 18–24 Dec (n=14, median +1.29%) "
     "vs 9/16 on 25–31 Dec. Only three in each week had both a five-session gain and bottom-decile positioning."),
    ("t06_spreads.md#new-york-clocks", "Fade DXY only near Friday’s 106.441",
     "Target 105.916, invalid above 106.592. Gross reward/risk is 3.5× at 17:00 NY vs 1.1× on daily marks. "
     "After a lower +2 close, 25/64 cleared the 52-week high on a close in +3 to +10 (n=64, 26 runs)."),
    ("t01_audit.md#the-date-that-can-change-the-call", "Wait for USDCNH below 6.67450 at the 21 Dec NY close",
     "Below both means and down over 21 sessions, USD fell 8/8 from the last NY close before 22 Dec to the "
     "last by 30 Dec (n=8, median −0.22%). Friday matched 0/15."),
    ("t12_releases.md#what-was-left-after-the-release", "Sell EURGBP only on a sterling-positive GDP package",
     "On a +0.1 pp revision, EURGBP fell 12/17 from release +30 minutes to 17:00 NY "
     "(n=17, median −0.08%). All had current account data alongside. Only three used today’s London clock."),
    ("t02_tape.md#december-entry-dates", "Separate Taiwan’s first reaction from the seasonal",
     "TAIEX rose 14/15 to year-end from the last close before 21 Dec, 12/15 from the first on or after "
     "21 Dec (n=15, 2011–25). The 13/15 result ends 20 sessions after the second entry, in January. Only one prior late-December tightening."),
    ("t09_audit.md", "Skip the USDINR low-RV breakout for five marks",
     "The median from low-RV breakout to +20 closes was flat (n=189). At +5 the lowest possible "
     "breakout RV is 4.40% vs a 4.23% cutoff cap. Recheck if H.10 revises the latest week."),
    ("t10_evidence.md", "Discount the Taiwan orders overshoot",
     "Calendar forecasts beat the fit on mean absolute error, 4.94 vs 6.39 pp "
     "(n=102 matched months, Jan 2017–Oct 2026). No verified poll. Dropping lagged orders cuts November’s estimate from 64.9% to 49.8% y/y."),
    ("t07_bi.md#the-calendar-and-its-risks", "Keep IDR strength tactical",
     "USDIDR fell 18/21 from the last ECB mark before 22 Dec to December’s last (n=21, median −0.31%). "
     "Friday’s NY indication was already 0.36% below the ECB mark. No past December hike matched."),
    ("t11_gold.md", "Give gold until January",
     "With 10y real yields up over 63 marks, gold rose 10/15 from the last close before 22 Dec to year-end "
     "and 14/15 by end-January (n=15). None of four matches on both yield trends had Friday’s weak gold trend."),
    ("t03_korea.md#timing-overlap-and-path-risk", "Allow for drawdown in KOSPI",
     "With day 10 of foreign selling below both means, KOSPI rose 14/16 from day 11 to +60 KRX sessions "
     "(n=16, median +6.20%). Five lost at least 5% along the way. The won strengthened in only eight."),
]

INTRO = """**Cutoff · Friday 18 Dec 2026, 17:00 New York** (Saturday 06:00 Singapore). Monday’s Asian cash closes and the 21 Dec NY close are still ahead. Upcoming entry states use Friday as a reference. Weekend headlines are separate from price outcomes.

**Singapore calendar** · Tue 22 Dec brings RBA minutes at 08:30, UK final GDP at 15:00 and Taiwan export orders at 16:00. BoT is due Wed 23 Dec at 15:00. EIA is scheduled for 23:30 on 23 and 30 Dec.

**Calendar corrections** · Malaysia’s November CPI was public on 18 Dec. There was no 15 Dec CFTC observation. The 16 Dec report released Friday showed two extremes in three-year percentile ranks, EUR at 0.96 and Nasdaq Mini at 95.22.

Returns use the stated quote and observed sessions. Shared n applies to every horizon in a cell. A dash means unavailable. Dates and paths overlap. These are descriptive comparisons.

[Market marks](code/market_coverage.csv) · [Rates and Asian references](code/reference_coverage.csv) · [Methods and evidence](code/README.md) · [Digest](codex_research.json)"""

ALT = [
    "USDCNH between the last close before 22 December and the last by 30 December by prior trend",
    "TAIEX reactions to chip restrictions alongside late December returns",
    "KOSPI and won moves after persistent foreign selling by equity trend",
    "Median moves after high and low CFTC ranks by the prior four-week price direction",
    "Oil responses after export attacks and on late December EIA releases",
    "DXY daily and New York closes alongside DXY and EURUSD returns after qualifying highs",
    "Rupiah and Indonesian ten-year yield changes after Bank Indonesia hikes and the late-December rupiah path",
    "Asian currencies and the dollar after clusters of regional hikes",
    "Minimum USDINR volatility for a breakout and historical returns by RBI activity",
    "Taiwan order growth and Malaysia inflation compared with the model and archived forecasts",
    "Gold in late December and through January by the preceding real yield move",
    "EURGBP and AUDUSD moves around UK GDP revisions and RBA minutes",
]


def d06_crosscheck():
    """Only a comparison. Both prices and returns have already been rebuilt from source."""
    old = pd.read_csv(BytesIO(read_git(PINS["d06"], "research/d06/code/t01_events.csv")))
    new = pd.read_csv(CODE / "t01_events.csv")
    columns = ["pre", "level", "ma50", "ma200", "m", "m_start", "mean50", "mean200",
               "Dec", "Dec_end", "Dec_sessions", "Jan", "Jan_end", "Jan_sessions"]
    old = old.loc[old.asset.eq("USDCNH"), columns].reset_index(drop=True)
    new = new.loc[new["sample"].eq("USDCNH · D06 year-end calendar"), columns].reset_index(drop=True)
    assert len(new) == len(old) == 15
    pd.testing.assert_frame_equal(new, old, check_exact=True, check_dtype=False)
    print("All 15 D06 CNH windows, trends and returns agree")


def main():
    verify()
    d06_crosscheck()
    intro = "\n".join(f"{j}. **[{title}](code/{path})** · {line}"
                      for j, (path, title, line) in enumerate(LEADS, 1))
    blocks = ["# What stands out · 21–31 December 2026", intro, INTRO]
    digest, missing = [], []
    for i, alt in enumerate(ALT, 1):
        stem = f"t{i:02d}"
        part = json.loads((WORK / "run" / (stem + ".json")).read_text())
        row = part["digest"]
        assert row["as_of"] == str(END.date()) and part["states"] == (i != 10)
        assert (CHARTS / (stem + ".png")).is_file()
        digest.append(row)
        links = []
        if part["states"]:
            assert (CODE / (stem + "_states.md")).is_file()
            links.append(f"[All pre-event splits and nearest setups](code/{stem}_states.md)")
        if f"](code/{stem}_sources.csv)" not in part["body"]:
            links.append(f"[Source receipts](code/{stem}_sources.csv)")
        blocks.extend([f"## {i}. {row['topic']}", part["body"], f"![{alt}](charts/{stem}.png)"])
        if links:
            blocks.append(" · ".join(links))
        if part["wanted"]:
            items = [re.sub(r"^T?\d\d? · ", "", s) for s in part["wanted"]]
            missing.append(f"- **{i}.** " + " ".join(items))
    missing.append(
        "- **CFTC archives.** Four 2009–10 gold publication footers were missing or inconsistent. "
        "Two older CFTC energy archive links returned 404. [Publication rules](code/README.md#c12-state-and-event-clocks)"
    )
    blocks.extend(["## Sources wanted", "\n".join(missing)])
    Path("stands_out.md").write_text("\n\n".join(blocks) + "\n")
    Path("codex_research.json").write_text(json.dumps(digest, ensure_ascii=False, indent=2,
                                                       allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
