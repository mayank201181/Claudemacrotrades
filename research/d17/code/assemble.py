"""Assemble the editorial and machine-readable study from reviewed topic pages."""
import argparse
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
NOTES = ROOT / "notes"
TITLE = "# 31 December 2026 · What survives the comparison?"
SUBHEAD = "## Claims at a glance"
BULLETS = [
    "**The S&P’s 8/9 is almost entirely distance.** Breakout close → record or lower low, 7.83 wins expected without drift, P(≥8) 67%. THIN. The 24 Dec entry had worse starting odds than all nine.",
    "**Waiting one close erased the January 10y narrower.** Last December close → fifth US bond close earned +2.07 vs −0.81 bp net (11 / 114). First close → fifth earned −0.96 vs −0.95. Ten used LIBOR and the payroll screen was retrospective.",
    "**January’s distinction was in the laggards.** Low minus high momentum won 11/11 vs 51/76 from December close to January session 10. The sort skips the latest month and p=.013 adjusts to 1.",
    "**The Nikkei premium depends on the opening print.** Half-ATR up gap → second subsequent close earned +34.3 vs −3.3 bp net (925 / 7,013). Starting at that day’s close left +1.6 vs −0.03 bp. Index open hard to replicate.",
    "**The European gap narrowed briefly.** From the later equity high / euro low, EURUSD beat shares in EUR in 10/15 vs 2,382/5,171 by US close +5, just 3/15 vs 2,077/5,171 by +63. Same complete paths, staggered opens.",
    "**One month drives the leverage warning.** First 10% debt/M2 retreat, next month-end → +21 sessions, mean worst fall −6.17% vs −4.17% matched (10 / 231). Excluding February 2020 leaves −4.16% vs −3.89% (9 / 230).",
    "**AUDUSD rose 6/6 after December metal lows.** NY mark → year-end median +0.50% vs +0.63% in 132 duration-matched windows across 22 other Decembers. THIN, 15.6% chance of six gains.",
    "**Two 2018 episodes dominate the sub-17 VIX result.** First close below 17 within ten sessions of a correction low → +21, median realised less VIX +3.04 vs −5.23 vol points (3 / 529). THIN, spot VIX proxy.",
]
CLAIMS = """| Claim | What we found | Usable or not | Count |
|---|---|---|---:|
| 1 · S&P record before lower low | 8 wins vs 7.83 expected on closes. Net +63 sessions +2.22% vs +2.19% above both means. | D · No extra long signal | 9 / 10,555 ordinary dates |
| 1 · Daily highs and lows | 8 records first vs 7.48 expected in different races. No December undercut. | D · No current trigger | 9 resolved |
| 2a · First pullback or rally | Six indices, 20-session extreme then 2-day break, close → +5. Long +31 vs +16 bp, short −13 vs −22 bp. | C · Small long excess, adjusted p=1 | 2,304 longs, 1,718 shorts / 51,894 |
| 2b · Strong closes | Top decile twice / three times, close → +1. Long −6.7 vs −0.5 / −15.6 vs −0.2 bp. | D · No sustained continuation | 1,727 / 53,510 and 282 / 54,684 |
| 2b · Last hour aligned | Up day and up final hour, close → +1, long −25 vs −30 bp on cash indices. | D · Short intraday history | 100 / 149 |
| 2c · Gaps | Nikkei half-ATR up gap, published open → +2 closes, +34 vs −3 bp. Starting at 10:00 Tokyo in CME futures → 15:00 on T+2, −3 vs +19 bp. | C · Opening measurement risk | 925 / 7,013 and 61 / 353 |
| 2d · NR7 then an upside close | Breakout close → +2. Gross absolute move 130 vs 141 bp. Long earns +4.2 vs +3.4 bp net. | C size, D direction · No case for buying expansion | 3,110 / 50,192 |
| 2e · 20-day intraday high, weak close | Short from bottom-quartile close → +5 earned −31 vs −23 bp on other highs. | D · No reversal advantage | 1,618 / 8,830 |
| 3 · Margin debt / M2 off its peak | First 10% breach, next month-end close → +63. S&P +2.70% vs +3.12% price-matched. | D · Weak timing, 9 non-overlapping | 10 / 231 |
| 3 · Extreme leverage or slowing growth | Same +63 window. Top 5% +1.80% vs +2.58% matched. Growth spread below zero +1.72% vs +2.40%. | No stand-alone warning | 26 / 267 and 20 / 310 |
| 4 · 10y January spread, D16 screen | Last December close → fifth US bond close. Wider 1/11 vs 55/114 other months. The reported 56/125 includes January. Two flat. | D · Payroll filter retrospective, ten LIBOR | 11 / 114 |
| 4 · Narrower after 0.50 bp friction | Unfiltered prior close → fifth bond close, +1.92 vs −0.52 bp. Same test on SOFR only, −1.09 vs −0.81 bp. | D · No consistent SOFR edge | 26 / 284 and 8 / 85 |"""
CLOCK = """**Read the counts as events / comparisons.** Returns are simple price moves, net of assumed round-trip costs where indicated. Index pools give each market one vote. The quoted controls are trend-matched for chart rules and price-matched where stated for leverage. Cross-market counts include correlated days. THIN denotes fewer than ten independent observations or time blocks. Adjusted probabilities refer to the corresponding topic’s search.

**Cutoff and calendar.** Latest completed close 30 Dec 2026. The window ahead runs from 31 Dec through 31 Mar 2027. There are 60 scheduled NYSE sessions from the 31 Dec close to 31 Mar. A 63-session exit from 31 Dec falls on 5 Apr. Year-crossing returns in the ledgers split at the last tradable close of December. [Dates and data checks](notes/common.md) · [Frozen rules](rules_frozen.md) · [Coverage and gaps](completeness.md) · [Machine-readable results](codex_research.json)"""
COMMON = """| G.01 · Task digest and branch | done | Main `817e782`, byte-verified [brief](../../astra_tasks/D17_daily_2026-12-31.md). The [freeze](rules_frozen.md) is the first commit, `130efe1`. |
| G.02 · First-wave priority | done | Topics 1–3 completed in the first results commit, `a97d4a0`. Later topics use separate commits. |
| G.03 · Source scope and end dates | done | [Public receipts](cases/common_sources.csv), [first and last dates](cases/common_coverage.csv) and each topic’s supplement. FINRA is pinned to `55fe615` on codex-inputs. [Byte checks and excluded inputs by ledger](cases/receipt_checks.csv). |
| G.04 · 22–30 Dec grid, weekends and missing marks | done | [Calendar audit](cases/common_close_audit.csv), [terminal timestamps](cases/common_terminal_checks.csv), [unresolved older gaps](cases/common_missing_sessions.csv). Missing marks never become flat returns. Additional clocks have topic-level checks. |
| G.05 · FX day and publisher timing | done | [FX and regime clock](notes/common.md). Broker 17:00 New York session ends and separate intraday bars. Macro publication gaps are identified by topic. |
| G.06 · Forward calendar and turn convention | done | [Reference dates](cases/forward_clock.csv), with the 31 Dec 2026 close pending. Event ledgers below link to annual legs. |
| G.07 · Counts, controls and conditioning | done | Event and comparison denominators are in the topic tables and split CSVs, with missing statuses retained. Pooled index estimates use equal market weights. |
| G.08 · Reproduction and verification | done | [Run order](code/README.md), [independent checks of 1–3](code/verify_priority.py) and [4–8](code/verify_later.py), [package audit](code/verify_delivery.py). |
| G.09 · Positioning context | done | [CFTC participant data](notes/positioning.md) released 30 Dec, [six contracts and daily publication status](cases/positions_audit.csv). This context never selects cases. |
| G.10 · Additional market data and trading calendars | done | [Scan inputs](notes/scan_inputs.md), [19 series](cases/scan_coverage.csv), [all dates](cases/scan_close_audit.csv), [clock checks](cases/scan_fx_clocks.csv). HY through 29 Dec. |"""
WANTED = """## Sources wanted

- [Shared market inputs](notes/common.md#sources-wanted) and [scan feeds](notes/scan_inputs.md#sources-wanted) document unavailable Cboe and FRED endpoints, holidays and unresolved closes.
- [1](notes/t01_evidence.md) · The original chart’s nine-date roster and uninterrupted early index high/low histories. [2](notes/t02_evidence.md#source-coverage-and-exceptions) · Historical auction fills, rolls, exact final-hour cash marks and option premiums.
- [3](notes/t03_method.md#sources-wanted) · FINRA publication vintages and a definition-consistent NYSE panel before 1997. [4](notes/t04_evidence.md#next-turn-and-sources-wanted) · Synchronous SOFR/Treasury quotes, historical payroll schedules, issue pricing and swapped fractions.
- [5](notes/t05_evidence.md) · Tradable volatility and linked series before inception. [6](notes/t06_evidence.md) · Holiday FX closes and early European opens. [7](notes/t07_evidence.md#sources-wanted) · Longer metal histories, publication vintages and verified fixing times. [8](notes/t08_evidence.md#sources-wanted) · Point-in-time stocks including delistings and evidence of the motive for January flows.

Unavailable observations stay missing. The topic notes list access failures and their impact. All sources are public or staged on the designated inputs branch."""
KEYS = {"topic", "headline", "n", "base_rate", "grade", "caveat", "assets", "as_of", "why_rejected"}


def normalize(n):
    """Make source fragments navigable inside notes/ and usable from the root."""
    for suffix in ("check", "section"):
        path = NOTES / f"t{n:02}_{suffix}.md"
        text = path.read_text().strip()
        text = re.sub(r"\]\((?=(?:cases/|notes/|charts/|code/|rules_frozen\.md|completeness\.md))",
                      "](../", text)
        if suffix == "check" and text.startswith("|"):
            text = f"# Topic {n} coverage\n\n| Item | Status | Evidence or limit |\n|---|---|---|\n" + text
        path.write_text(text+"\n")


def fragment(n, suffix):
    text = (NOTES / f"t{n:02}_{suffix}.md").read_text().strip().replace("](../", "](")
    if suffix == "check":
        text = "\n".join(x for x in text.splitlines() if re.match(r"^\|\s*[0-9]", x))
        assert text
    return text


def assemble(limit, standardize):
    topics = range(1, limit+1)
    for n in topics:
        if standardize:
            normalize(n)
    data = [json.loads((NOTES/f"t{n:02}_result.json").read_text()) for n in topics]
    assert all(set(d) == KEYS and d["topic"] == n for d, n in zip(data, topics))
    (ROOT/"codex_research.json").write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False)+"\n")
    page = [TITLE, "\n".join("- "+x for x in BULLETS), SUBHEAD, CLAIMS, CLOCK]
    page.extend(fragment(n, "section") for n in topics)
    (ROOT/"stands_out.md").write_text("\n\n".join(page)+"\n")
    ledger = ["# D17 · Coverage and data gaps", "", "The table links each requirement to the underlying evidence. A partial row names the missing input or unverified inference.", "",
              "| Item | Status | Evidence or limit |", "|---|---|---|", COMMON]
    ledger.extend(fragment(n, "check") for n in topics)
    ledger.extend(["", WANTED])
    (ROOT/"completeness.md").write_text("\n".join(ledger)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--topics", type=int, default=8)
    parser.add_argument("--standardize", action="store_true")
    args = parser.parse_args()
    assemble(args.topics, args.standardize)
