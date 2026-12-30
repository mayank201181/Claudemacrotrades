"""Assemble the short note, quoteable digest and requirement-level coverage ledger."""
from pathlib import Path
import json
import re
from common import ROOT
D=ROOT/'detail'
INDEX=range(1,11)
DIGEST=['topic','headline','n','base_rate','caveat','assets','as_of','why_rejected']
LINK=re.compile(r'(\]\()(?:\.\./)?(charts|code|detail|data)/')


def relative(text,child=False):
    """Section generators use report-root links. Also make each fragment independently readable."""
    return LINK.sub(lambda m:m[1]+('../' if child else '')+m[2]+'/',text)


def section(i,suffix=''):
    source=D/f't{i:02d}{suffix}.md'
    original=source.read_text()
    local=relative(original,True)
    if original!=local:
        source.write_text(local)
    return relative(local).strip()


TOP="""# D13 · 27 December 2026

## What stands out for the next two weeks

- **[Brent reopening](detail/t01_tables.md) · THIN.** After an attack report and a gap ≥1% above Friday, Tuesday still held at least half in **9/10** vs **26/55** such gaps. Six were in 2026. On 24 Dec daily BZ matched February and hourly BZ matched March.
- **[China support](detail/t03_tables.md).** From the prior close through +2, CSI rose **6/18** after formal backing without new funds vs **1,504/2,910** overall. Explicit Huijin endorsements alone gave **3/5** (THIN) against that base, all after a down month.
- **[Gas cutoff](detail/t08_tape.md).** TTF rose from the prior close through the second close on **2/13** preannounced cuts vs **2,606/5,361** all dates. Seven cluster in 2022. January 2025 was one of the two rises.
- **[31 Dec PMI](detail/t07_tables.md).** After a manufacturing beat below 50, copper rose from the prior close to matched D0 dates in **9/12** Shanghai and **3/12** COMEX observations vs **74/142** and **68/142**. The closing hours differ.
- **[WTI and US 10y](detail/t04_extra.md).** The rolling gap more than halved while the fixed-start gap widened on 8–24 Dec. That happened in **1/59** episodes vs **29/1,276** wide dates. The 12-session horizon was chosen after the fact.
- **[January equities](detail/t05_extra.md) · THIN.** With DXY above its 50-day mean at year-end, leaders lagged over 20 local closes in **9/10** vs **13/25** Januaries. All ten spill into February somewhere. At five closes it was **6/10** vs **11/26**.
- **[Malaysia](detail/t10_extra.md) · THIN.** From the pre-shock mark through +2, MYR weakened against USD **5/7** times vs **2,479/4,819**, but against equal SGD/CNH only **2/6** vs **1,573/3,033**. Two dates share one crisis.
- **[India VIX](detail/t09_tape.md) · THIN.** From January’s first close to the eve of a 1 Feb budget it rose **10/10** times vs **16/17** complete Januarys. The distinction was on budget day, up just **1/22** vs **2,181/4,646** ordinary sessions.

**Window ahead · 28 Dec 2026–29 Jan 2027.** Data through the 24 or 25 Dec close where available. The [calendar and coverage audit](completeness.md) identifies stale marks, blocked sources and unverified dates. Every result is descriptive. A plus sign counts local sessions after the first responsive close. THIN marks small groups. The chance figures use independent draws at the displayed reference rate, which can overstate the surprise when events cluster.

[Digest](codex_research.json) · [Candidate rules](confirm_candidates.md) · [Data clocks](data/market_dates.csv) · [Rebuild and checks](code/README.md)
"""

COVER="""# D13 coverage · 27 December 2026

**How to read this.** “Done” applies to the specified calculation on the documented observations. “Partial” means the intended history, timing, market, source or verification has a material gap. “Not done” identifies a requested result for which no defensible observation was available. The gaps are part of the result.

[Short note](stands_out.md) · [Digest](codex_research.json) · [Frozen candidates](confirm_candidates.md) · [Rebuild](code/README.md)

## Shared checks

| Scope | Item | Status | Evidence or limitation |
|---|---|---|---|
| All | Input control | done | Fetched main, verified the task blob at 9c165acd67e6403f3b6f64e9d5028fac84828e91 before reading it. SHA-256 3ab2470360c8c742a2f7df9e6a19d24202a4a900eeb9ab7deaac963fd530584d. |
| 1 | Prioritise oil | done | First commit c2cf0fe isolates the weekend study and shared inputs. Later checks keep minute quotes separate. |
| All | Scope and horizon | done | Descriptive scan for 28 Dec 2026–29 Jan 2027. No confirmatory exercise or trade recommendation. Outcomes stop at completed marks. |
| All | Public data and source records | done | Dated ledgers link to the public evidence used. [Common source receipts](data/source_receipts.csv) include coverage checks. The topic files below hold additional source records. References quoted by an archive are identified as such. |
| All | Check 22, 23, 24 and 25 Dec before use | done | [Common audit](data/market_dates.csv) plus [capacity](data/t02_marks.csv), [equity support](data/t03_marks.csv), [oil and yields](data/t04_sources.csv), [ranks](data/t05_dates.csv), [forecasts](data/t06_dates.csv), [gas](data/t08_sources.csv) and [India](data/t09_sources.csv). |
| All | Last close and recency | partial | Some series end before 24 Dec. The clock table below and individual source files distinguish the observation dates from the report date. |
| All | Missing marks | done | Explicit unresolved blanks invalidate the affected return or state. A non-session is excluded only on a documented clock. Absent records can still be indistinguishable from holidays in a source without a calendar. |
| All | FX bar dating | done | ECB dates use same-date EUR legs, H.10 its publication series’ observation date, dealer bars the completed minute or NY close. Yahoo hourly labels are bar starts. No unadjusted Yahoo daily FX bar is assumed to be the New York close. |
| All | C12 definitions | done | [Adapted code](code/states.py) and the publication calendar from ba4d863e9534369c48c5da76053eee7df9c95d18. Per-market availability and deviations are recorded below. |
| All | 31 Dec boundary | done | Split legs use the last actual close on or before 31 Dec. Where a calculation is restricted to same-year paths, no year-crossing total enters it. A pre-year-end leg can be zero when the entry itself is the last December close. [Prior-price and US 2y legs](data/pre_event_turns.csv) record the source file, one-based data row excluding headers, field, session count and both marks. Additional topic files cover formation and outcome windows on their own clocks. |
| All | Event windows and reference counts | done | The tables name the prior mark and horizons. Detailed files give dates, counts or dated row keys. Longer shock windows are background, not caused by the event. Comparisons include eligible event dates unless otherwise specified. |
| All | Thin groups | done | THIN for the highlighted groups of ten or fewer, with dates and one-sided binomial reference chances in the topic notes or split files. Overlap, non-independence and selection limit interpretation. |
| All | Reader outputs | done | Eight ranked observations, ten sections with tables and one chart each, ten digest entries, three written rules, topic checks and sources wanted. |

## By request

| Topic | Item | Status | Evidence or limitation |
|---|---|---|---|
"""

BOTTOM="""
## Cutoff and date conventions

- **Oil.** Daily CL and BZ, OVX, gold and Treasury futures through 24 Dec. Nikkei through 25 Dec, KOSPI through 24 Dec. Monday-session daily open and Sunday New York hourly marks are different observations. The [older quote experiment](detail/t01_quotes.md) ends by December 2025. The 25 Dec 2026 tanker report is pending because the holiday preceded the reopening.
- **China.** Mainland cash and active domestic futures through 25 Dec where listed. Hong Kong, US futures and dealer NY marks through 24 Dec. Chinese night sessions are assigned to the trading date. Zero-volume thermal coal and suspensions do not create live readings. The 31 Dec PMI forecast comes from a calendar dated 26 Dec. No release value is assumed.
- **Rates and ranks.** US Treasury par rates and WTI through 24 Dec. German and Swedish yields end on 23 Dec. UK par is stale by 7 days and Australian F2 by 8 days relative to 24 Dec. Both are omitted from the current ranking. [Local final dates](data/t05_current.csv) range from 23 to 25 Dec for timely constituents.
- **FX forecasts.** Same-date ECB reference crosses through 24 Dec. A 2026 year-end or 2027 forecast with no realised endpoint cannot enter a full-year score.
- **Gas.** The full curve ends 12 Nov, stale by 42 days versus 24 Dec. December named contracts through 24 Dec are separate. The EU18 storage series ends 21 Dec, stale by 3 days. The US EIA statement is dated 21 Dec.
- **India.** Budget responses use local sessions including the special weekend cash markets. FX is the ECB reference date. The secondary date for 2027 is provisional. January flows, the future budget and borrowing forecasts are unobserved at this cutoff.
- **Malaysia.** KLCI and FX through 24 Dec. The MGS sheet ends 16 Dec, stale by 8 days. CNH is marked at 14:00 Berlin for the ECB-based comparison and at 17:00 Kuala Lumpur for the local check. The political updates run through 25 Dec.

## Sources wanted

| Topic | Missing evidence and effect |
|---|---|
| 1 | [Weekend sources](detail/oil_sources.md) and [market clocks](detail/t01_tables.md). First wire and exchange prints, uninterrupted same-contract history, second-side and throughput records. Cboe OVX 403, FRED graph 503, Dukascopy timeouts or 503, expired Yahoo contracts 404. The 15 Sep 2019 WTI day file returned 503 and was excluded from the minute comparison. |
| 2 | [Official releases](detail/t02_notes.md) with first-publication time, precise provincial dispatch orders, lithium orders, enforcement and tradable product contracts. |
| 3 | [Huijin, PBoC and CSRC records](detail/t03_notes.md) with operation dates and amounts, first wires and execution evidence, including earlier stabilisation days. |
| 4 | [Curve details](detail/t04_extra.md). Pre-2003 daily inflation pricing, longer complete MOVE history and unresolved WTI observations. FRED graph requests returned 503. |
| 5 | [Ranking gaps](detail/t05_extra.md). Later BoE and RBA closes, consistent global yields and unresolved index marks. RBA F17 returned 404. Stooq requested browser verification. |
| 6 | [Forecast evidence](detail/t06_extra.md). Original vintage Reuters panels, missing house forecasts and respondent distributions. A single house cannot establish consensus. |
| 7 | [Release clocks](detail/t07_tables.md). Standalone services consensus, Hong Kong opening auction and longer metals minute history. TIO had no usable intraday timestamps and FEF lacked a usable series. |
| 8 | [Official scope](detail/t08_extra.md). EU implementing text and exceptions, operator notices, flows and complete ICE/GIE histories. EU legal hosts were outside the allowlist. EIA confirms the aggregate Russian LNG import cutoff. |
| 9 | Original Finance Ministry or Parliament announcement for the 2027 budget, a dated series of comparable gross borrowing forecasts and matching local closing records. Indian government hosts were outside the allowlist. |
| 10 | [Federal episode evidence](detail/t10_extra.md). Dated party withdrawals and parliamentary support letters, unbroken BNM benchmark records and authenticated Bursa clocks. Direct Malaysian government sources were outside the allowlist. |
"""


def assemble():
    pieces=[TOP.rstrip()]
    records=[]
    lines=[COVER.rstrip()]
    for i in INDEX:
        s=section(i)
        assert s.startswith(f'## {i}.') and s.count('![')==1 and '\n|' in s
        pieces.append(s)
        q=json.loads((D/f't{i:02d}.json').read_text())
        assert set(q)==set(DIGEST) and q['topic']==i and type(q['n']) is int
        records.append({k:q[k] for k in DIGEST})
        row=section(i,'_audit')
        assert all(re.match(r'^\| '+str(i)+r' \| .*? \| (done|partial|not done) \| ',v) for v in row.splitlines())
        lines.append(row)
    (ROOT/'stands_out.md').write_text('\n\n'.join(pieces)+'\n')
    (ROOT/'codex_research.json').write_text(json.dumps(records,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
    counts={status:sum(block.count(f' | {status} | ') for block in lines[1:])
            for status in ('done','partial','not done')}
    summary=(f"**{sum(counts.values())} topic checks** · {counts['done']} done · {counts['partial']} partial · "
             f"{counts['not done']} not done. These counts exclude the shared checks. The official 2027 Indian budget date remains unverified.")
    lines[0]=lines[0].replace('## Shared checks',summary+'\n\n## Shared checks')
    (ROOT/'completeness.md').write_text('\n'.join(lines)+'\n'+BOTTOM)


if __name__=='__main__':
    assemble()
