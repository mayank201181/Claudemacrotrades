"""Compose the PM note and the quote-ready JSON from the same numbered sections."""
import json
import re
from pathlib import Path

from sources import CHARTS, CODE, END, WORK, verify


# Editorial ranking for the next fortnight. The linked sections give source and event clocks.
LEADS = [
    (1, "PCE · wait for growth misses", "On soft prints with IMM USD above p90, median EURUSD gains to 17:00 NY were 0.53% from the prior close and 0.06% from 30 minutes after release (n=5). None had >70% hike pricing."),
    (18, "EM · prefer BRL and ZAR", "From the last joint marks by 24 Dec to those by 8 Jan, the two highest-rate currencies beat the two lowest by a median 0.83 pp in spot (17 wins, n=21). Fixed 21 Dec weights gave 0.25 pp before costs."),
    (16, "US 10y · wait for a backup", "With yields below the 50d and above the 200d mean at D−1, the median fall from a round-level crossing to the 12th later Treasury mark was 16 bp (n=17). At 5% alone it was 4 bp (n=5)."),
    (10, "USDJPY · avoid a tight knock-out", "Quiet uptrends gained a median 0.57% from the last NY close before 24 Dec to January close five (n=8). Two traded 1% lower en route. The seven nearest setups returned −0.18% median."),
    (2, "E-mini · skip the outright fade", "With z >2, SPX down and OI up, SPX rose 12 times from publication close to +20 sessions (n=16). Spreads explain 77% of OI growth over 8–16 Dec. The rebound began after the 16 Dec position cutoff."),
    (14, "ES · keep January protection", "From the final December close, the first January session’s absolute p90 move was 0.68% at the open and 2.32% by the close (n=26). The 24–31 Dec RV comparison with 30-day VIX misses January risk."),
    (5, "Brent · price March protection", "Original M2 fell 6/9 times from D to +20 closes (median −2.89%, n=9). D is the first close per run above USD 2/bbl backwardation with M1 up over five sessions and the spread down over 21 through D−1. Three 2026 runs dominate repeat signals."),
    (7, "BoT · 23 Dec", "Reuters had 19/21 expecting a hold. After cuts against calendar holds, Thai 2y fell a median 6.7 bp from D0 to +5 and just 1 bp from +1 to +5 (n=7). Only three had Reuters hold headlines. Fixing times are unclear."),
    (8, "Tokyo CPI · 25 Dec", "The yen followed the surprise in 23/25 first minutes but only 11/25 from minute one to five (n=25). The first move includes the release and none of those prints was on Christmas Day."),
    (3, "Korea · discount the selling signal", "With USDKRW down ≥0.5% at 17:00 NY and KOSPI up from D−6 to D−1, median KOSPI gains from D+1 to D+20 were 4.53% on bottom-decile flow days (n=14) vs 8.74% otherwise (n=36). Overlapping 2025–26 windows."),
    (17, "Fed · avoid paying January", "At 17:00 NY on 21 Dec a 27 Jan hike offered 3.76 bp vs 21.24 bp risk under hold/+25. With 20–25 bp priced at the last mark by one calendar month before the vote, 14 hiked (n=17). All misses predate 2001."),
    (9, "Bund · watch the spread", "Following the two earlier reported records, the 10y swap spread over Bunds narrowed 8.7 and 3.6 bp from announcement +2 to +20 sessions (n=2). All five other December supply dates also narrowed."),
]

INTRO = """**As of 21 December 2026, New York close.** The 22 December Asian closes were still pending. FX uses 17:00 New York unless a section or the closing marks specify a different fix. Dates refer to the stated market or release timezone. A future event’s state can change before entry. [Closing marks](code/close_check.csv) · [Positioning](code/position_check.csv) · [Data and methods](code/README.md) · [Frozen questions](confirm_candidates.md)

**Reading the tables.** Medians unless labelled. Price changes are in %, yield and spread changes in bp unless noted. Each section links to all pre-event splits with counts and the nearest historical setups. Overlapping windows, revised data and simultaneous headlines limit attribution. Trade terms are proposed limits unless a quote is identified."""

ALT = [
    "Five soft core PCE prints with crowded USD and EURUSD returns from two entry times",
    "SPX and VIX after high e-mini leveraged-fund positioning",
    "USDKRW and KOSPI after won strength and heavy foreign selling",
    "Prices after the two chip statutes compared with agency rules",
    "Brent returns before and after rolling and how often the original spread halved",
    "Middle East contract probabilities against Brent on adjacent trading days",
    "Thai bonds and the baht around Bank of Thailand announcements",
    "Tokyo CPI surprises and subsequent yen and two-year JGB moves",
    "Bund yield, swap spread and EURUSD after German supply announcements",
    "Yen crosses at the turn of the year by prior trend and Bank of Japan policy",
    "Change in one-year INR OIS after repo auctions by policy overlap and starting spread",
    "Record rupiah marks by recent Bank Indonesia decisions",
    "Korea full-month export estimates from December workday ratios and recent errors",
    "Realised versus implied volatility in late December and the first January open and close",
    "Asian returns through the fifth and tenth January sessions after different Decembers",
    "US yields and SPX after the first close back above each threshold",
    "Hikes delivered by pricing bucket and absolute repricing on data and speech dates",
    "Local-currency performance around year-end by interest differential and trend",
]


SOURCE_LABELS = [
    "PCE", "E-mini", "Korea flows", "Chip controls", "Brent", "Prediction markets",
    "Thailand", "Tokyo CPI", "German supply", "Yen turn", "RBI", "Indonesia",
    "Korea exports", "Holiday volatility", "Asian equities", "US 10y", "Fed", "EM carry",
]


def slug(s):
    return re.sub(r"[^\w -]", "", s.lower()).replace(" ", "-")


def main():
    verify()
    topics = [json.loads((WORK / "run" / f"t{i:02d}.json").read_text()) for i in range(1, 19)]
    headings = [f"{i}. {t['digest']['topic']}" for i, t in enumerate(topics, 1)]
    assert len({r[0] for r in LEADS}) == len(LEADS) <= 12
    bullets = []
    for rank, (topic, label, text) in enumerate(LEADS, 1):
        dest = slug(headings[topic - 1])
        bullets.append(f"{rank}. **[{label}](#{dest})** · {text}")
    blocks = ["# What stands out · 22 Dec 2026 – 8 Jan 2027", "\n".join(bullets), INTRO]
    digest, missing = [], []
    for i, (part, heading, alt) in enumerate(zip(topics, headings, ALT, strict=True), 1):
        stem = f"t{i:02d}"
        row = part["digest"]
        assert row["as_of"] == str(END.date()) and part["states"]
        assert (CHARTS / (stem + ".png")).is_file() and (CODE / (stem + "_states.md")).is_file()
        digest.append(row)
        body = part["body"].strip()
        links = [f"[Pre-event splits and nearest setups](code/{stem}_states.md)"]
        source = stem + "_sources.csv"
        if not (CODE / source).exists():
            source = "market_sources.csv"
        if f"](code/{source})" not in body:
            links.append(f"[Source receipts](code/{source})")
        blocks.extend([f"## {heading}", body, " · ".join(links), f"![{alt}](charts/{stem}.png)"])
        if part["wanted"]:
            items = [re.sub(r"^(?:(?:T?\d{1,2}|Thailand|Korea|Holiday IV) · |Chip controls — )", "", x.strip())
                     for x in part["wanted"] if x.strip()]
            items[0] = items[0][:1].upper() + items[0][1:]
            label = SOURCE_LABELS[i - 1]
            missing.append(f"- **[{i}. {label}](#{slug(heading)})** · " + " ".join(items))
    missing.extend([
        "- **Market clocks.** The July 2019 TWSE monthly request returned HTTP 403. Earlier monthly downloads stopped there. The ^TWII archive supplies the earlier history. The 21 Dec 21:00 UTC Dukascopy USDJPY hour returned HTTP 503. INR and IDR had no final-hour Yahoo minute in the 21 Dec sample. [Available observations](code/close_check.csv)",
        "- **Position dates.** Four COMEX gold publication footers in 2009–10 were missing or inconsistent. Current direct leveraged-fund data for most Asian contracts are unavailable. [Contract coverage](code/position_check.csv)",
    ])
    blocks.extend(["## Sources wanted", "\n".join(missing)])
    Path("stands_out.md").write_text("\n\n".join(blocks) + "\n")
    Path("codex_research.json").write_text(json.dumps(digest, ensure_ascii=False, indent=2,
                                                       allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
