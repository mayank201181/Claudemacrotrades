"""Assemble the item-level disclosure register from reviewed per-topic TSVs."""
from collections import Counter
import csv
from pathlib import Path
import re

ROOT=Path(__file__).resolve().parents[1]
D=ROOT/'tables'
TOPICS=[
 ('Claims system failures','01_releases','01_intraday_splits','01_intraday_nearest'),
 ('Known-start trade restrictions','02_windows','02_stats','02_nearest'),
 ('Chinese purchases of US farm goods','03_windows','03_returns','03_nearest'),
 ('Chip divergence and linked markets','04_closure','04_gap_splits','04_gap_nearest'),
 ('Volatility and tail pricing','05_summary','05_risk_states','05_risk_nearest'),
 ('Asian currency dispersion','06_baskets','06_pool_setup','06_nearest'),
 ('CFETS highs and subsequent fixes','07_matched','07_splits','07_nearest'),
 ('Fed minutes','08_retention','08_intraday_splits','08_intraday_nearest'),
 ('Treasury auctions','09_marks','09_auction_splits','09_auction_nearest'),
 ('Changes in tightening guidance','10_responses','10_matched','10_korea_nearest'),
 ('Cross-border takeovers','11_peer_paths','11_peer_splits','11_peer_nearest'),
 ('Year-end lows','12_summary','12_pre_matches','12_closest')]
CHARTS=[
 'Gross intake sensitivity versus national errors, five year turns.',
 'Eight pairs of announcement and reopening closes.',
 'Soybean closes after adverse news and pledges, D0 through +2.',
 'Narrowing versus full and sustained recovery at +5 and +20.',
 'Median S&P drawdowns through +5 and +10.',
 'Strong, weak and paired local currency outcomes.',
 'First and repeat highs at 3, 5 and 20 subsequent closes.',
 'Futures sign retention by meeting type.',
 'Auction sequence versus other two-year sales.',
 'Local yield reactions by horizon.',
 'Peer-relative announcement and completion counts.',
 'Median +20 returns by asset class, December versus other month lows.']
GLOBAL=[
 ('Verified task and scope','done','Fetched main, verified the supplied SHA-256 before reading. One draft branch and research/d14 files only.'),
 ('Two priority topics first','done','Claims and restriction work committed first in 8ee95ee. Later claims revisions only refine current service status and gross exposure.'),
 ('28 December 2026 – 29 January 2027 calendar','done','Forward dates and tentative schedules distinguished from observed closes. [Ranked scan](stands_out.md).'),
 ('Source dates and 22–25 December check','done','[Market dates](tables/market_dates.csv), topic audits and dated source receipts. Older or absent marks identified. No 26–28 Dec prices used.'),
 ('Yahoo FX session dates','partial','Reference fixes or intraday session ends where possible. Earlier TWD vendor labels shifted back one weekday in topic 2 remain approximate. [Clock conventions](code/README.md).'),
 ('Unresolved blanks','done','Keep explicit missing observations in the run. Flag or omit the affected window. Exchange calendars and sensitivity checks have coverage limits, especially on older venue histories.'),
 ('Event universe and freeze','partial','Each topic records search and coverage before outcomes. The inventories are incomplete where archives or dates are missing. No post-result additions to event lists.'),
 ('Release surprises, survey and own history','partial','Actual less survey. Separate prior dispersion by series. Continued surveys available only in the 2026 tail. Minutes have no numerical survey surprise.'),
 ('Reaction horizons and controls','done','No release reactions beyond the next session within two calendar days. Other shocks use D0, +1, +2 with longer context identified separately. Episodes start at the qualifying close.'),
 ('Year turns','done','Last observed local December close separates the two parts. Multiple turns in acquisitions are recorded individually. [Shared panel checks](tables/validation.csv).'),
 ('C12 definition and matched references','done','All twelve have dated states, eligible controls, same-state controls, counts and ranked paths. Missing CFTC or other fields stay unknown. Instrument limitations below.'),
 ('Thin cases and seasonal mechanisms','done','Dates and descriptive independent-draw probabilities for highlighted small groups. Mechanism given with source or labelled unknown.'),
 ('Twelve short sections and figures','done','[Scan](stands_out.md) links detailed notes and tables. Twelve PNGs carry the window and denominators.'),
 ('Eight-field digest','done','[Twelve records](codex_research.json). Unsupported extrapolations identified in why_rejected.'),
 ('Frozen proposals for later work','done','[Three questions](confirm_candidates.md). No confirmation exercise run.'),
 ('Reproducibility and validation','done','[Methods](code/README.md), [checks](code/verify.py), [receipts](tables/source_receipts.csv), [validation counts](tables/validation.csv).')]
WANTED=[
 'DOL 17 and 23 Dec state releases and footnotes, direct state restoration pages, earlier fraud holds, continued surveys, seasonal factors and missing futures or FX intervals. FRED 503 and Dukascopy 429.',
 'Complete US and Chinese notice, signature, implementation and response records, bill status and both probe texts. NBER w29315 returned 403.',
 'Shipment-matched Paranaguá basis, official CBOT settlements and first news clocks. Yahoo SAS=F and 6L=F lacked usable timestamps.',
 'Earlier linked equity and MOVE histories, historical exchange calendars, official FX reference marks through December.',
 'Direct Cboe VIX, VVIX and SKEW CSVs returned 403. SPX bid/ask surfaces, historical schedules and two missing index observations.',
 'All-eight reserve series, intervention volumes and dated one-month forwards or NDF points. FRED TRESEG requests returned 503.',
 'First-release CFETS history, pre-2024 fixing expectations, 25 Dec tracker and CCTV coverage, official PBoC and SAFE directions.',
 'Fed publication clocks in 2005 and three disputed releases, missing Treasury bars, pre-2010 SPX and longer cash DXY intraday history.',
 'TreasuryDirect originals, dealer shares and timing before April 2008, same-CUSIP when-issued yields at the bid cutoff and missing futures observations.',
 'Original Korean annual plans and complete Asia/G10 statement pairs, especially absent Japanese, New Zealand, Swiss and Nordic coverage. Longer Indian curve. BIS Korea and FRED CAD returned 503.',
 'Ranked outbound deals, regional issuer notices, payment dates, staged acquisitions, PHP spot turnover, hedge dates and financing amounts.',
 'Exchange calendars and continuous contract history, foreign bond coverage past March 2024 and directly measured tax flows. Yahoo CC=F supplied no usable timestamps.']


def link(name,label):
    return f'[{label}](tables/{name}.csv)'


def markup(txt):
    def replace(m):
        file=D/m[0]
        return f'[{m[0]}](tables/{m[0]})' if file.is_file() else m[0]
    return re.sub(r'\b[0-9]{2}_[a-z0-9_]+\.csv\b',replace,txt).replace('|','&#124;')


def make():
    notes=[]
    counter=Counter()
    def section(rows):
        notes.extend(['| Requested item | Status | Evidence or limitation |','|---|---|---|'])
        for item,status,reason in rows:
            assert status in ('done','partial','not done') and reason.strip()
            counter[status]+=1
            notes.append(f'| {item} | {status} | {reason} |')
        notes.append('')
    notes.extend(['## Common requirements',''])
    section(GLOBAL)
    for i,(title,table,split,near) in enumerate(TOPICS,1):
        k=f'{i:02}'
        notes.extend([f'## {k} · [{title}](topics/{k}.md)','',
            ' · '.join(link(a,b) for a,b in [(table,'Main results'),(split,'Topic comparisons'),(near,'Nearest setups'),
            (k+'_targets','State dates'),(k+'_splits','All C12 splits'),(k+'_prior_nearest','Rank before checking outcomes'),
            (k+'_nearest','Complete paths ranked'),(k+'_state_paths','Dated reactions'),(k+'_formation_turns','Lookback legs')]),''])
        records=[]
        for item,status,reason in csv.reader((D/(k+'_check.tsv')).read_text().splitlines(),delimiter='\t'):
            if item.lower().startswith('chart'):
                continue
            if i==6 and item.startswith('Pre-event'):
                records.extend([('C12 pre-event splits','partial','All eight spot histories, with USD two-year control. No matched leveraged-fund series.'),
                                ('Five nearest prior setups','done','Five comparisons for each of 24 side or joint groups. Individual conditioning cells can be smaller.')])
            elif i==6 and item.startswith('Official defence'):
                records.extend([('Defence by reserve declines','partial','Three prior reserve histories. Reserve changes do not identify intervention.'),
                                ('Defence by rate increases','partial','Six domestic policy-rate histories, with changes dated to formation.'),
                                ('Administrative defence and dollar sales','partial','Seven rule histories and selected intervention announcements. No consistent signed volume series.')])
            else:
                records.append((item,status,markup(reason)))
        records.append((f'[Chart {k}](charts/t{k}.png)','done',CHARTS[i-1]))
        section(records)
    notes.extend(['## Sources wanted','',
        '[Failed requests and affected URLs](tables/sources_unavailable.csv) · [Successful public source receipts](tables/source_receipts.csv) · [Series dates](tables/market_dates.csv)','',
        'The request log covers the shared downloader. The topic notes also identify missing public histories, inaccessible official hosts and sources that returned no usable dates. None of these gaps was treated as a zero observation.',''])
    for i,reason in enumerate(WANTED,1):
        notes.append(f'- [{i:02} · {TOPICS[i-1][0]}](topics/{i:02}.md) — {reason}')
    notes.extend(['','Other missing Yahoo histories include DX=F, ^HSTECH and ^SPXEWTR (404) and the daily CNH=X record without usable timestamps. The studies identify where a different index, reference fixing or intraday series supplies the observable instead.'])
    first=['# D14 · Coverage by request','',
           f'**{sum(counter.values())} checks · {counter["done"]} done · {counter["partial"]} partial · {counter["not done"]} not done.** '
           'Counts include the common requirements and one figure per topic. They measure delivery, not statistical confidence.','',
           'A completed comparison uses its stated sample. A partial row flags missing coverage, a material proxy or an unresolved input. A missing result means the required observation could not be established.','',
           ' · '.join(f'[{i:02}](topics/{i:02}.md)' for i in range(1,13))+' · [Sources wanted](#sources-wanted)','']
    (ROOT/'completeness.md').write_text('\n'.join(first+notes)+'\n')
    print(counter)


if __name__=='__main__':
    make()
