"""Write DESCRIPTIVE input coverage and a date-only audit ledger."""
from __future__ import annotations

import gzip

import pandas as pd

from macro_audit import audit
from macro_fetch import CACHE, CUT, EABCN, G17, NBER, ROOT


def build():
    x, e, support, checks = audit()
    paired, sp, board_n, diff, oecd_n, n_docs = checks
    dates = x[["series", "date", "available", "vintage", "clock", "eligible", "source"]]
    dates = dates.merge(support[["series", "date", "known"]], how="left",
                        on=["series", "date"], validate="one_to_one")
    assert len(dates) == len(x) and dates.known.notna().sum() == len(support)
    raw = dates.to_csv(index=False, lineterminator="\n").encode()
    (ROOT / "macro_dates.csv.gz").write_bytes(gzip.compress(raw, mtime=0))
    m = pd.read_csv(ROOT / "macro_map.csv").set_index("series")
    dated = e[e.eligible.eq(1)]
    old = pd.read_csv(ROOT / "nber_history_only.csv")
    b = e[e.instrument.eq("EABCN")]
    retro = b[b.eligible.eq(0)]
    c = x.groupby("clock").size().to_dict()
    committee = e[e.segment.eq(0)]
    table = [
        "| Calendar | Histories | References | Dated references | Turns | Dated turns |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for key, g in m.groupby("kind"):
        table.append(f"| {key} | {len(g)} | {g.n.sum():,} | {g.dated_n.sum():,} | "
                     f"{g.n_turns.sum():,} | {g.dated_turns.sum():,} |")
    for key, g in committee.groupby("instrument"):
        table.append(f"| {key} | 1 | — | — | {len(g)} | {g.eligible.sum()} |")
    no_dated = m[m.dated_n.eq(0)].index
    no_windows = m[~m.index.isin(support.series)].index
    nq = m[m.freq.eq("Q")].index
    content = f"""# Macro calendar coverage

**DESCRIPTIVE through {CUT.date()}.** Of {len(e):,} calendar entries, {len(dated):,} have dated evidence usable for walk-forward work. The other {len(e)-len(dated):,} use revised histories, assumed lags or backdated committee announcements. Their confirmation dates cannot establish what a forecaster knew at the time.

{chr(10).join(table)}

A reference is one reported month or quarter. Dated means observed in an identifiable publication, release archive or timestamped OECD edition. An edition or later article can be materially later than a national first print. The vintage field calls the earliest usable issue in this archive *first*. Delayed recaps have their own clock. We count the windows without turns when establishing coverage. [Calendar](events/macro.csv) · [Series coverage, segments and clocks](macro_map.csv) · [Observation and confirmation dates only](macro_dates.csv.gz).

## Reading the dates

- A macro peak dates the highest smoothed observation in its local window. A forecaster learns of it only after the right side of that window and the statistical release lag. The detector never revises an accepted turn. This deliberately trades timeliness and some secondary turns for reproducibility. Quarterly inputs are {", ".join(nq)}. Changes in economic coverage matter, especially where a manufacturing series stands in for all industry.
- The date ledger gives each observation’s source URL, availability and eventual test date for every complete window. A blank in the known column means no valid center. The calendar’s URL identifies the center observation, while the clock identifies the confirming publication. China manufacturing new orders use precisely the dates and sources of PMI_CHN. A recorded release is a date, with no claim to intraday access.
- {", ".join(no_dated)} have only lag assumptions or revised data. There is no complete window for {", ".join(no_windows)}. Missing data split a series, so calendar spans alone can overstate support. A zero count of confirmed turns cannot establish absence of a cycle.

## Output and leading indicators

- The [OECD STES revisions archive](macro_sources.csv) supplies {oecd_n:,} dated inputs. Following C01 and C04, the calendar uses the first day after each published edition month, with both annual comparison legs in that edition. Changes in euro membership apply to both legs. CLI is amplitude adjusted. PRVM covers industry excluding construction where the OECD publishes the total. IP_CHN uses March through December for dating because of recurring Lunar New Year publication gaps. WLD refers to OECD totals and CLI_WLD ends at {m.loc['CLI_WLD', 'last']}. The aggregate stops where OECD reporting stops.
- US IP switches at {m.loc['IP_USA', 'dated_from']} to a chain of initial monthly changes, following the Board’s [revision file instructions]({G17}revhist.htm). An annual rate constructed from twelve first estimates can differ from the annual rate in one vintage. The [Board calendar]({G17}release_dates.htm) supplied publication dates for {board_n} observations, including delayed releases. The only mismatch with the ALFRED release list was {diff}, when the Board’s date was a day earlier. We retained the originating agency’s date.
- Countries branch histories supply the retrospective Taiwan, Singapore and Philippine series. Vietnam uses a [public copy of GSO SDMX](macro_sources.csv). Malaysia uses {c['DOSM release']} DOSM releases, {c['DOSM via Malay Mail']} contemporary Malay Mail reports quoting DOSM and {c['DOSM recap']} later DOSM comparisons. For Hong Kong, {c['C&SD release']} manufacturing releases and {c['C&SD recap']} later quarter comparisons come from the government news archive. Thai OIE reports provide manufacturing growth. Their archive lacked a verified day of publication, including for the chain-linking change. We use a two-month lag after the report month, even when a table supplies an older reference.
- For revised segments only, we assume three full calendar months for CLI, four for monthly OECD IP and six for quarterly OECD IP. The corresponding lag is two full months for Asian national IP in Countries and GSO. The day after the last full lag month is the assumed availability. Revised histories supply separate early segments and India’s late IP segment. No missing first-edition observation is replaced with revised data inside an edition sequence.

## Manufacturing surveys and committee calls

- US ISM history before {m.loc['PMI_USA', 'dated_from']} uses the Financial Forecast Center mirror in the pinned Bellwether repository, with an assumed one-month lag. The dated segment uses archived ISM release texts via Bellwether and current PR Newswire reports. Capture dates bind when the release text was retrieved from the Wayback archive. Synthetic backcasts in other files are excluded. Mexico’s short IPM series comes from Countries with one month assumed.
- China uses {c['NBS issue']} National Bureau of Statistics announcements and {c['NBS recap']} later issues containing missing originals. Taiwan uses NDC open data 6100 with a fourteen-day lag before {m.loc['PMI_TWN', 'dated_from']}, when CIER began seasonally adjusted publication. Thereafter it uses {c['CIER issue and NDC calendar']} dated CIER and NDC issues, including the English NDC report where a CIER monthly page repeated a different reference month.
- Final S&P Global manufacturing releases supplied {c['S&P final']} direct national readings, {c['S&P euro area']} area readings, {c['S&P euro ranking']} national readings from area tables and {c['S&P recap']} dated comparisons from later releases. Each reading enters at the later of the publication embargo and the reference period end. Undated stories, flash indicators, composite indexes and services releases do not supply manufacturing levels. Coverage is uneven. Full, licensed survey databases were outside this public scan.
- [NBER announcements]({NBER}) agree with its published chronology for the dated sample. The [older US list](nber_history_only.csv) has {len(old)} entries with no committee announcement timestamp, outside the event calendar. [CEPR/EABCN]({EABCN}) first announced {len(retro)} old turns together on {retro.known.min().date()}. They remain visible only for retrospective comparisons.

## Source access and checks

- Direct calls to FRED and ALFRED returned gateway failures in this environment. NBER and several national release sites, including NBS, Taiwan NDC and S&P Global, were inaccessible or incomplete on the direct route. Exa supplied public page and PDF text from the URLs in the [document register](macro_documents.csv). The Board’s own G.17 history and OECD SDMX worked directly. URL and SHA-256 receipts distinguish direct downloads from the exact text excerpts used for {n_docs:,} document captures. Their hashes apply to the capture format, which can differ from a subsequent HTML or PDF download.
- From the repository root, run `python research/c08/macro_data.py`, then `python research/c08/macro_notes.py`. The Countries revision must be available locally. Rebuilds reuse the ignored release cache. On a new host the downloader tries the same public URLs and needs `pdftotext` for PDF pages. Timestamps, dynamic archive pagination, blocked hosts, historical data corrections and text extraction can prevent a byte-identical fresh download. The registers identify the exact source files to recover. No bulk release texts or raw levels are in this package.
- [Publication and calendar checks](macro_audit.py) reconstructed all {len(support):,} valid centers, including {int(support.eligible.sum()):,} eligible ones, and every accepted mechanical turn. The check compared {paired} Chinese headline and new-order pairs with annual summary tables and {sp} duplicated S&P economy-months across reports. All matched. These checks cover inputs and dating only.
"""
    (ROOT / "macro_notes.md").write_text(content, encoding="utf-8")


if __name__ == "__main__":
    build()
