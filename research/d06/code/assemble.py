"""Assemble the 12 frozen topic outputs in task order. PM priorities are editorial."""
import json
from pathlib import Path
import re

from sources import CODE, CHARTS, END, WORK, verify

# A deliberately short ranked list. Links go to the dated evidence for each judgment.
LEADS = [
    ("t01_note", "Wait on a USDCNH short",
     "Below its 200-day mean, USDCNH fell 8/8 from the last NY close before 22 Dec to the last by 30 Dec "
     "(n=8, median −0.22%). All eight started below the 50-day mean and down over 21 sessions. Friday met neither."),
    ("t05_audit", "Match Brent contracts on Monday",
     "Feb and Mar closed at 90.02 and 87.80 USD/bbl on 18 Dec. Switching would show a spurious −2.47%. "
     "After ≥6.19% gains in five sessions to Friday, Brent rose by Monday’s close in 3/8 strike weekends "
     "(n=8, six in 2026)."),
    ("t03_korea", "Use +72.3% y/y as Korea’s workday hurdle",
     "That 1–20 Dec headline matches the +83.4% daily pace of 1–10 Dec. Workdays changed the "
     "acceleration sign in 37/119 revised months (n=119). Only nine pairs of numerical reports were available."),
    ("t04_note", "Discount the hot PCE sensitivity",
     "With >70% priced for a hike at the next FOMC and the 2y up over five marks, one date supplied 86% of the "
     "+1.82 bp/SD 2y slope from the last pre-release mark to the first after (n=15). "
     "Only one hot print had ≤25 bp priced."),
    ("t07_audit", "Distinguish AUD touches from expiry",
     "From 21 to 24 Dec at 17:00 NY over three sessions, AUDUSD touched +1.2% in 2/5 years and "
     "USDCAD −1.2% in 1/5. All closed inside (n=5 per pair). One early close leaves AUD at 1/4 on fresh marks."),
    ("t08_audit", "Skip the late USDSGD chase",
     "After a soft Singapore core CPI print, USDSGD rose 19/20 from just before 13:00 to 13:01 SGT "
     "but 9/20 from 13:01 to 13:15 (n=20). Mixed forecasts and unknown spreads limit execution."),
    ("t02_ledger", "Wait for a dated threat on Korea",
     "The 18 Dec feed gives no troop exit deadline. Of 14 losses against USD from the last NY close before a post "
     "to D0+1, nine fully reversed by D0+10 (n=14, D0 first close after). News windows overlap."),
    ("t10_credit", "Wait for credit before fading SPX",
     "After three-session gains ≥5% with wider spreads in at least two HY rating buckets, SPX rose 16/22 "
     "from signal close to +10 sessions (n=22). Friday credit is missing. VIX closed below all prior squeeze levels."),
    ("t12_tail", "Keep Japan advisories in the tail scenarios",
     "USDJPY fell in the first hour after all three prior notices but rose in two over exactly 168 hours "
     "from the notice (n=3). Two notices overlap large quakes."),
    ("t01_note", "Treat the Nifty–KOSPI spread as a timing question",
     "With Nifty above and KOSPI below the 200-day mean, Nifty beat KOSPI 4/4 from each last pre-22 Dec "
     "close to the last by 30 Dec (n=4). Korean ex-dividend dates distort local price returns."),
]

INTRO = """**Revisit the short if USDCNH closes below 6.67450 at 17:00 NY on 21 Dec.** Matching both shorter trends would take a 0.54% drop from Friday’s 6.71082 before the seasonal window starts. Between the last NY close before 22 Dec and the last by 30 Dec, [DXY fell in six of eight years](code/t01_note.md#usdcnh-paths). When it rose, USDCNH fell only 7.09 and 0.32 return bp. Monday’s expected LPR hold adds little. Both fixing regimes had a −0.09% median move from the prior NY close to the hold-day close [across 31 holds](code/t06_audit.md).

**A soft US print could squeeze EUR shorts.** Net [leveraged EUR futures positioning](code/t04_note.md) on 16 Dec, released 18 Dec, was in the bottom 1% of its trailing three years. With >70% hike pricing and a rising 2y over the prior five marks, EURUSD rose from the last NY close before a soft core PCE release to the first after in just 1/3 cases.

**Cutoff · 18 Dec 2026, 17:00 New York** (19 Dec 06:00 Singapore). Upcoming states are provisional. Recheck at the last close before each event. D0 is the first post-event close unless specified. +k counts subsequent observed sessions. Tables use their stated entry and quote direction. A dash means unavailable. Samples overlap. This is a descriptive scan.

[Market timestamps](code/market_coverage.csv) · [Methods and source map](code/README.md) · [Digest](codex_research.json)"""

# One description per chart for screen-reader users.
CHARTS_TEXT = [
    "Higher closing prices or yields through late December and early January, by trend",
    "Currency reversals by initial direction and by date basket",
    "KOSPI response across reported pairs and revised export panels",
    "US 2y and DXY responses to core PCE by hike pricing",
    "Brent strike weekends after a prior rise as large as Friday’s",
    "USDCNH and CSI 300 moves on hold days by fixing regime",
    "Intraday high, low and final close for the five matching holiday windows",
    "Share of USDSGD gains after core CPI surprises by reaction interval",
    "Mexican equity and peso follow-through after price divergences",
    "SPX and VIX changes over 20 sessions by credit and pre-rally state",
    "India swap and liquidity overlap alongside the separate deficit-only comparison",
    "First and last closes in each advisory or large-quake week",
]
HEAD_COUNTS = [8, 33, 119, 15, 8, 31, 5, 20, 1, 22, 0, 3]


def main():
    verify()
    blocks = ["# What stands out · 21–31 December 2026",
              "\n".join(f"{i}. **[{title}](code/{doc}.md)** · {text}"
                        for i, (doc, title, text) in enumerate(LEADS, 1)), INTRO]
    digest, gaps = [], []
    for i, alt in enumerate(CHARTS_TEXT, 1):
        stem = f"t{i:02d}"
        part = json.loads((WORK / "run" / (stem + ".json")).read_text())
        row = part["digest"]
        assert part["states"] and row["as_of"] == str(END.date()) and row["n"] == HEAD_COUNTS[i-1]
        assert (CODE / (stem + "_states.md")).is_file() and (CHARTS / (stem + ".png")).is_file()
        digest.append(row)
        blocks.extend([f"## {i}. {row['topic']}", part["body"],
                       f"![{alt}](charts/{stem}.png)",
                       f"[All pre-event splits and nearest setups](code/{stem}_states.md) · "
                       f"[Source receipts](code/{stem}_sources.csv)"])
        if part["wanted"]:
            items = [re.sub(r"^(T\d\d|India|Japan|Mexico|China|US credit|FX) · ", "", v)
                     for v in part["wanted"]]
            gaps.append(f"- **{i}.** " + " ".join(items))
    gaps.append("- **Shared checks.** The ECB INR cross-check timed out or returned HTTP 500. "
                "Cboe’s VIX download redirected (HTTP 307). The NBER sitemap returned HTTP 403. "
                "These checks supplied no observations.")
    blocks.extend(["## Sources wanted", "\n".join(gaps)])
    Path("stands_out.md").write_text("\n\n".join(blocks) + "\n")
    Path("codex_research.json").write_text(json.dumps(digest, ensure_ascii=False, indent=2,
                                                       allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
