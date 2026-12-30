"""Generate the issuer path chart, reference tables and short §12 note."""
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import numpy as np
import pandas as pd

from common import D
from t12_market import ledger
from t12_get import TMP, BENCH, DEFENSE
from t12_scan import HORIZONS

LEDGER=ledger()
R=pd.read_csv(D/'t12_reactions.csv')
E=R[R.role.eq('issuer') & ~R.pending]
B=R[R.role.eq('benchmark') & ~R.pending]
A=pd.read_csv(D/'t12_comparison.csv').set_index(['sample','horizon'])
S=pd.read_csv(D/'t12_splits.csv')
N=pd.read_csv(D/'t12_nearest.csv')
C=pd.read_csv(D/'t12_dates.csv')
DC=pd.read_csv(D/'t12_date_counts.csv').set_index(['metric','horizon'])
STOCKS=pd.read_csv(D/'t12_securities.csv').set_index('symbol')
EXTRA=pd.read_csv(D/'t12_later_dates.csv')
NAMES=['Xiaomi','Luokung','Hesai','IDG Capital','AMEC','Beijing Megvii','China Marine Info',
       'China Railway Construction','China State Construction Group','China Telecommunications','Consys',
       'Sun Create','China Intl Information Services','China National Chemical Engineering','China Traffic Construction USA',
       'CNOOC China','CNOOC International Trading','COSCO Shipping Finance','Costar','Glarun','Taiji Computer',
       'WuXi AppTec','Novogene','CXMT']
SHORT=dict(zip(LEDGER.case,NAMES))
KEYS={'X':'Xiaomi','L':'Luokung','H':'Hesai','D':'Dec 2024','J':'Jan 2025','U':'Jun 2026','W':'WuXi','N':'Novogene','C':'CXMT'}
LABELS={'Issuer':'Primary listing','Issuer ex Hesai':'Without Hesai','1260H issuer':'1260H only',
        'Investment ban issuer':'Investment ban only','Rivals':'Rivals across venues','^KS11':'KOSPI','HSTECH.HK':'Hang Seng TECH'}

assert len(E)==14 and E.D0.gt(0).sum()==13 and E.batch.nunique()==8
assert DC.loc[('less domestic index','D0'),'up']==6


def fmt(v):
    return f'{v:+.2f}' if pd.notna(v) else '—'


def path(r):
    return ' / '.join(fmt(r[k]) for k in HORIZONS)


def chart():
    data=E[HORIZONS].to_numpy()
    fig,ax=plt.subplots(figsize=(10.8,7.2))
    sea, paper, brick='#086866','#f3f6f7','#a4382b'
    palette=LinearSegmentedColormap.from_list('signed',[brick,paper,sea])
    ink='#20394c'
    ax.imshow(data,aspect='auto',cmap=palette,vmin=-7,vmax=7,interpolation='nearest')
    ax.set_xlim(-.5,2.5)
    ax.set_ylim(len(E)-.5,-.5)
    ax.set_axis_off()
    for i,(_,r) in enumerate(E.iterrows()):
        for j,k in enumerate(HORIZONS):
            color='white' if abs(r[k])>4 else ink
            ax.text(j,i,fmt(r[k])+'%',ha='center',va='center',fontsize=10,color=color,weight='bold')
        ax.text(-.60,i,SHORT[r['case']],ha='right',va='center',fontsize=10,color=ink)
        ax.text(-3.38,i,pd.Timestamp(r.date).strftime('%d %b %Y'),ha='left',va='center',fontsize=9.3,color='#4c6274')
        if i and E.iloc[i-1].batch!=r.batch:
            ax.axhline(i-.5,color='white',lw=2.8)
    for i in (.5,1.5):
        ax.axvline(i,color='white',lw=2)
    for j,k in enumerate(HORIZONS):
        ax.text(j,-1.05,['D0','+1','+2'][j],ha='center',va='center',fontsize=11,color=ink,weight='bold')
        a=A.loc[('Issuer',k)]
        ax.text(j,len(E)+.12,f"{fmt(a.base_med_pct)}%  ({int(a.base_n):,})",ha='center',va='center',fontsize=9.4,color='#486071')
    ax.text(-.60,len(E)+.12,'All eligible stock days, median (n)',ha='right',va='center',fontsize=9.8,color='#486071')
    ax.text(-3.38,-1.05,'First local close',weight='bold',color=ink,fontsize=10,va='center')
    ax.text(-.60,-1.05,'Issuer',ha='right',weight='bold',color=ink,fontsize=10,va='center')
    fig.text(.042,.95,'13 of 14 rose on day one. Eight names share just two dates.',color=ink,
             fontsize=16,weight='bold')
    fig.text(.042,.903,'Prior local cash close to the first affected close, then one and two local sessions later. Cumulative price change.',color=ink,fontsize=10.5)
    fig.text(.042,.060,'THIN   •   8 dated events   •   Each primary listing counted once   •   Colour capped at ±7%   •   Numbers show full returns',color=ink,fontsize=9.5)
    fig.text(.042,.027,'2021 through 28 Dec 2026   •   Yahoo exchange closes   •   Hesai was put back the same day. CXMT had no post-report close.',color='#486071',fontsize=9.3)
    fig.subplots_adjust(left=.51,right=.97,bottom=.16,top=.824)
    fig.savefig(D/'charts/t12_issuers.png',dpi=155)
    plt.close(fig)


def table(header,rows):
    return '\n'.join('| '+' | '.join(map(str,row))+' |' for row in [header,['---']*len(header),*rows])


def rates(a):
    return f'{int(a.up)}/{int(a.n)} vs {int(a.base_up):,}/{int(a.base_n):,}'


def split():
    group=S[S['sample'].eq('Issuer') & S.horizon.eq('D0')]
    labels={'w5':'5 sessions','w21':'21 sessions','ma50':'vs 50-day mean','ma200':'vs 200-day mean',
            'rv':'20-day RV vs past-year median','y5':'US 2y, 5 sessions','y21':'US 2y, 21 sessions',
            'pos':'Leveraged funds'}
    rows=[]
    for f,label in labels.items():
        g=group[group.feature.eq(f)]
        rows.append([label]+[rates(r) if r.n or r.base_n else '—' for r in g.itertuples()])
    return table(['Prior close','Up or above','Flat, down or below','Unknown'],rows)


def listing():
    rows=[]
    for g in LEDGER.itertuples():
        tick=g.ticker
        x=R[(R['case']==g.case) & R.role.eq('issuer')]
        if tick and not x.pending.any():
            a=x.iloc[0]
            d0=a.date
            moves=path(a)
        else:
            d0='pending' if g.batch=='C' else '—'
            moves='—'
        rows.append([g.case,g.batch,g.firm,tick or '—',d0,moves])
    return table(['ID','Group','Name per notice or court report','Primary line','First close','D0 / +1 / +2, %'],rows)


def reporting():
    rows=[]
    for g in LEDGER.drop_duplicates('batch').itertuples():
        rows.append([g.batch,g.reported,g.report_type,g.evidence,g.us_from,g.asia_from])
    return table(['Group','Date','First evidence','Source / key','US from','Asia from'],rows)


def branches():
    rows=[]
    for sym,g in A.groupby(level=0,sort=False):
        g=g.droplevel(0)
        rows.append([LABELS.get(sym,sym),int(g.loc['D0','waves'])]+[
            rates(r)+'<br>'+fmt(r.median_pct)+' vs '+fmt(r.base_med_pct) for r in g.itertuples()])
    return table(['Listed lines and indexes','Dates','D0','+1','+2'],rows)


def peer_counts():
    counts=pd.read_csv(D/'t12_peer_counts.csv').set_index(['country','horizon'])
    rows=[[venue]+[rates(counts.loc[(venue,k)]) for k in HORIZONS] for venue in ['KR','JP','TW','US']]
    return table(['Rival baskets higher vs all basket days','D0','+1','+2'],rows)


def benchmarks():
    rows=[]
    for bid,g in B.groupby('batch',sort=False):
        items=[bid]
        for ticker in ['HSTECH.HK','^KS11']:
            r=g[g.symbol.eq(ticker)].iloc[0]
            items.extend([r.date,path(r)])
        rows.append(items)
    return table(['Group','Hong Kong D0','HSTECH %','Korea D0','KOSPI %'],rows)


def peers():
    rows=[]
    for _,g in R[~R.pending & ~R.role.isin(['issuer','benchmark'])].iterrows():
        name=STOCKS.loc[g.symbol,'security'] if g.symbol!='3454.TW' else 'Vivotek'
        rows.append([g['case'],g.country,g.role,g.symbol,name,g.date,path(g)])
    return table(['ID','Venue','Exposure','Ticker','Vendor name','First close','D0 / +1 / +2, %'],rows)


def closest():
    rows=[]
    for _,r in N[N['sample'].isin(['Issuer','^KS11','HSTECH.HK'])].iterrows():
        rows.append([r.target,r['rank'],r.date,r.symbol,r.batch,f'{r.distance:.2f}',r.blocks,path(r)])
    return table(['Target','Rank','Local D0','Historical line','Group','Distance','Blocks','D0 / +1 / +2, %'],rows)


def current():
    rows=[]
    for _,r in R[R.pending].iterrows():
        rows.append([r.symbol,STOCKS.loc[r.symbol,'security'],f'{r.prior:,.2f}',fmt(r.w5),fmt(r.w21),
                     fmt(r.ma50),fmt(r.ma200),'—' if pd.isna(r.rv) else f'{r.rv:.2f}',
                     fmt(r.y5)+' / '+fmt(r.y21)])
    return table(['Symbol','Dec 28 pre-event','Close','5d %','21d %','50d %','200d %','RV ×','US2y 5d / 21d bp'],rows)


def date_table():
    rows=[]
    for bid,g in C.groupby('batch',sort=False):
        r=g.iloc[0]
        paths=[g[g.metric.eq(m)].set_index('horizon').observed_pct for m in ['raw','less domestic index']]
        rows.append([bid,r.date,r.issuer_count,path(paths[0]),path(paths[1])])
    return table(['Group','D0','Issuers','Raw D0 / +1 / +2, %','Less local index, pp'],rows)


def count_table():
    rows=[]
    for (metric,h),r in DC.iloc[::-1].sort_index(level=1,sort_remaining=False).iterrows():
        rows.append([metric,{'D0':'D0','D1':'+1','D2':'+2'}[h],rates(r),f'{100*r.independent_prob_ge:.1f}%'])
    return table(['Equal weight per date','Horizon','Positive vs all basket dates','Rough chance ≥ observed'],rows)


def later():
    rows=[]
    for (bid,report),g in EXTRA[EXTRA.role.eq('issuer')].groupby(['batch','report'],sort=False):
        for _,r in g.iterrows():
            rows.append([bid,report,r.symbol,r.date,path(r)])
    return table(['Group','Further report / filing','Ticker','D0','D0 / +1 / +2, %'],rows)


def appendix():
    page=f"""# 12 · Eight dates with reported relief from US restrictions

**THIN. Only one verified return to the same list.** Hesai’s removal and fresh designation occurred together. Its US shares fell 1.79% on the report date. All other primary lines rose on their first close, 13/13 versus 8,624/18,403 eligible stock days for those names. Shared dates, uncertain report times and the incomplete legal archive make that a poor estimate of repeatability.

## What was known at the cut

The 28 Dec 2026 snapshot predates the earliest report I could date for CXMT. Eastmoney citing Reuters, archived key 0327456c9935115b297a, reported Pentagon removal at 23:33:21 UTC on 28 Dec, or 07:33:21 Singapore on 29 Dec. The 2025 and June 2026 designations name ChangXin Memory Technologies. The signed removal and its exact release time remain unverified. No evidence here that Commerce restrictions changed. **All nine D0, +1 and +2 paths are pending**, including the US lines. The next local cash close after this report is 29 Dec.

{current()}

Prices in local currency or index points. CXMT Corporation first appears on the Shanghai tape on 27 Jul 2026. Its 105 closes cannot support a 200-day mean or a year of historical volatility. Taiwan has missing observations including 23 Oct 2026. SK hynix, Samsung, Nanya, Winbond and Micron have DRAM exposure. Kioxia is an adjacent NAND producer. I found no close listed Japanese DRAM equivalent.

## Event ledger

One row per named legal entity, including the US subsidiary explicitly named in the June notice. C01 and C02 are court relief from the predecessor investment ban. C03–C24 are 1260H actions or reports. A dash in the listing column means no separate share series established for that legal name. The symbol HSAI tracks the listed group. LKCOF is the vendor’s historical series for Nasdaq LKCO at the time. CRCC and WuXi secondary lines appear below.

{listing()}

**Clock.** D0 starts at the prior local cash close and ends at the first regular local close on or after the applicable ‘from’ date below. Subsequent columns are cumulative from that same prior close through the next one and two local sessions. Use the first public relief or suspension located for the case. Signed orders, news reports, filing and publication can fall on different days. Publication-day-only US reports are assigned to the US day and the next Asian date unless the item is already dated during Asian hours. The day-only US windows may start too early.

{reporting()}

Xiaomi’s weekend court report gives Monday 15 Mar as D0. Its May settlement and formal termination concern the same ban. WuXi’s injunction is dated 7 Aug with the first archived report on Sunday 9 Aug. The removal notice came in November. Hesai and WuXi wire dates come from metadata flagged as quarantined by the archive. Treat those clocks as provisional. The underlying actions are independently documented in the notices. See [wire keys](t12_wire_keys.csv), [ledger with market mapping](t12_ledger.csv), [notices and versions](t12_notices.csv) and [later clocks](t12_followups.csv).

**Put back.** One confirmed reinstatement among 21 prior 1260H names, or one across the 23 dated historical names including investment bans. There is no independent broader sample of removals for this count. Hesai was re-designated on a new record with zero days between actions. The paired October 2024 notices 2024-24726 and 2024-24723 were filed on 21 Oct after cash, printed in reverse sequence on 23 Oct and clarified by 2024-25167–69 on 29 Oct. Hesai appears again in the January 2025 and June 2026 registers. The others are censored at uneven horizons. Absence of a later report cannot prove continued exemption.

The Treasury NS-CMIC schedule is a separate investment restriction. Four exact names in these Pentagon removals also match the 68-name Treasury snapshot dated 16 Dec 2021, checked by its archivist on 20 Nov 2026. They are China Marine Information Electronics, China Railway Construction, China Telecommunications and Costar. These overlaps do not count as fresh designations. The listed China State Construction Engineering remained separately named when the group left. China Telecom’s listed subsidiary and the two CNOOC affiliates likewise cannot substitute for the entity named by the notice.

## Concentration and broad moves

The eight historical dates give a more useful denominator. Each date gets one equally weighted portfolio of primary shares. The control subtracts each share’s local broad price index before averaging, using Hang Seng, Nasdaq Composite, Shanghai Composite or Shenzhen Component. June 2026 is the warning. All five rose, yet their mean lagged their markets by 0.37 percentage points.

{date_table()}

{count_table()}

[Every portfolio](t12_dates.csv) has a separate comparator on all valid same-basket dates from 2021 through 28 Dec 2026. The counts pool those dates. The rough probability convolves each basket’s own historical positive frequency assuming independent announcements. Repeated market regimes, case selection, partial coverage and common news make this a scale check only. [Calculations](t12_date_counts.csv).

## Issuers, rivals and indexes

Each cell gives positive / observed versus all eligible observations, then event median versus all-date median in percent. D0, +1 and +2 have the same cumulative windows as above. Controls are all complete same-year paths in 2021–28 Dec 2026 for each unique ticker in that group, including event dates. Positive excludes flat. Multiple firms can share the same rival. Each group counts a ticker once per announcement. Geographic groups denote listing market. These are selected industry comparables, with imperfect substitutes marked adjacent and excluded from rival totals.

{branches()}

**THIN. The Japanese +2 result depends on the counting unit.** Only 2/15 Japanese rival lines rose versus 9,838/18,785. The lower tail is about 0.2% under the unrealistic assumption of independent stocks. Give each local date one vote and weight its observed rivals equally. Just 1/5 baskets rose versus 3,799/7,225. The corresponding chance of one or fewer gains rises to 15.6%. The five starts were 15 Mar and 7 May 2021, 18 Dec 2024, 7 Jan 2025 and 9 Jun 2026.

{peer_counts()}

[Venue dates and constituents](t12_peer_dates.csv), [venue counts and tails](t12_peer_counts.csv), [individual counts and tails](t12_comparison.csv) and [prices, exact endpoints, states and ticker base rates](t12_reactions.csv).

{benchmarks()}

## Pre-event conditioning

Prior local close only. The table gives D0 advances / observed beside the same count for all eligible stock days in that state. [All groups, three horizons and unknowns](t12_splits.csv) also show conditional and unconditional medians. Price changes are 5 and 21 local sessions. Moving averages include that last close. Volatility compares 20-session annualised log-return volatility with the preceding 252 rolling observations. US 2y moves use 5 and 21 US sessions in bp, through the last available US close by that local close. No corresponding leveraged-fund TFF series was verified for the individual stocks or these indexes.

{split()}

The [five nearest setups](t12_nearest.csv) use the shared C12 distance on price, trend, US yields, volatility and positioning where available. Three overlapping blocks are required. The five CXMT analogues reduce to the January and June waves. Neither Taiwan target has enough blocks. Ticker matches for the other peers are in the linked table.

{closest()}

## Rivals, adjacent exposures and additional listings

The [case IDs](t12_ledger.csv) link each line to its issuer and industry. The role reflects product overlap judged before evaluating moves. A mapping in each market preserves weak substitutes explicitly. No claim of exhaustive competition or common revenue sensitivity. Missing 3454.TW stays in the inventory. A single announcement can affect the same stock through more than one firm.

{peers()}

## Further notices on the same cases

These do not add observations. The [alternate dates](t12_followups.csv) and [full paths](t12_later_dates.csv) allow a check of the later clock for the same company, peers and indexes.

{later()}

## Search and controls

- Before the return scan, I checked [five annual list versions and eleven Federal Register items](t12_notices.csv) in the [archived 1260H files](https://github.com/asjou/1260H/tree/{DEFENSE}/data/dow-1260h). There is no separate 2023 version in that history. The last available notice there is 10 Nov 2026. I checked full designation and removal names separately, including subsequent designations. Renames, aliases and unexplained omissions are [kept apart](t12_unresolved.csv). I froze the [case and peer list](t12_ledger.csv) by SHA-256 before reading outcomes.
- The [wire archive](wire_source.csv) returned 648 matching metadata records for company names, blacklist, investment ban, export restrictions, relief and military-list terms from 2021 to 19 Aug 2026. [Provider and year coverage](t12_wire_coverage.csv) is patchy. The [Chinese screen](t12_local_screen.csv) checked 88,183 items in 89 daily files from 1 Oct to 28 Dec 2026 for military or Entity List terms and actions including 移除, 解除, 剔除 and 豁免. A separate dated news file supplies the late CXMT report. Late August and September and unreported court decisions are obvious gaps.
- **Commerce remains incomplete.** [Five CSL snapshots](list_snapshots.csv) cover 19 Oct–19 Dec 2026. Of [ten disappearing identifiers](list_id_changes.csv), eight retained the name, one was blank and one Malaysian. I also checked 72 BIS Entity List entries in a change archive covering 17 Sep–22 Dec 2026 and 103 export-control summaries covering 9 Feb–22 Dec 2026. No Chinese removal with a verified trading day emerged there. An August rule summary for 2026-17231 refers to Arrow China Electronics Trading’s removal in November 2025. The day is unknown. Arrow Hong Kong’s address revision is separate. This cannot establish that no other companies were removed.
- [Prices and document receipts](t12_sources.csv) and [each series’ first and last usable date](t12_securities.csv) accompany the [22–28 December audit](t12_marks.csv). Yahoo daily exchange-local close, price changes excluding dividends. A zero-volume flat quote is unknown. Full local session grids use exchange_calendars with [two holiday corrections](t12_closures.csv) confirmed by statutory dates and missing quotes across venues. No skipping blanks. No event crosses 31 Dec. Same-year comparison paths only. LKCOF’s last valid close was 18 Dec and 3454.TW had no series. Other price series end 28 Dec.
- Yahoo hourly closes recover Hong Kong short days where traded. Timestamps on Yahoo closing metadata cover several 28 Dec bars, including KOSPI via the §3 receipt at 11:05:40 UTC. KRX independently checks 29 Jun 2026 in [shared sources](market_sources.csv). HSTECH starts at launch on 27 Jul 2020. Archived Eastmoney to 27 Nov 2026 overlaps Tencent to 2 Dec by 1,227 matched observations. Yahoo last-hour cash marks extend through 28 Dec. The Jin10 archive key e9e87f54b917d96d6eb8 verifies 3,495.72 and the prior 3,621.78 through the reported change.

## Sources wanted

Complete official 2021–2026 Commerce removal and investment-ban change histories, court orders with first public timestamps, signed Novogene and CXMT documents, and direct filings through late December. US primary legal hosts were outside the permitted sources. A dated Vivotek 3454.TW history (Yahoo returned 404 and TWSE STOCK_DAY for January 2025 returned 403), traded Luokung closes after 18 Dec and independent Taiwan and Korean session histories would resolve remaining blanks.

Rebuild after the shared list history and wire archive with [sources](code/t12_get.py), [admissions](code/t12_ledger.py), [prices](code/t12_market.py), [paths](code/t12_scan.py), [date grouping](code/t12_dates.py) and [tables](code/t12_report.py), in order. The archive and ledger hashes are pinned. Vendor histories can revise.
"""
    (D/'t12_tables.md').write_text(page)


def short():
    table_rows=[]
    for key,label in [('Issuer','Primary lines'),('Rivals','Rivals'),('HSTECH.HK','HSTECH'),('^KS11','KOSPI')]:
        table_rows.append([label]+[rates(A.loc[(key,h)]) for h in HORIZONS])
    grid=table(['Higher vs all eligible days','D0','+1','+2'],table_rows)
    (TMP/'section.md').write_text(f"""## 12. The named stocks rose together. Rivals had no consistent first move.

**THIN.** Thirteen of 14 listed names rose on D0 versus 9,083/19,373 stock days. Eight names shared two dates. Giving each announcement equal weight, 7/8 baskets rose versus 5,070/10,711. Only 6/8 beat local indexes versus 4,991/10,711. The rough chances under independent draws are 2.4% and 10.4% respectively. The five June names rose 1.61% on average but lagged their markets by 0.37 points.

Prior local close to first affected cash close and one or two sessions later, cumulative. Same tickers on complete 2021–28 Dec 2026 paths.

{grid}

After a flat or down week, 11/12 issuers gained on D0 versus 4,919/10,338. After a rise, 2/2 versus 4,091/8,866. The five closest CXMT setups all come from 7 Jan 2025 and 9 Jun 2026.

**CXMT** closed Shanghai at CNY 36.44 on 28 Dec, down 10.02% over five sessions. The first report located was at 23:33 UTC, after US cash. All reactions are pending. Hesai was put back the same day, the only confirmed reversal among 23 prior names. The Pentagon, Commerce and investment schedules differ. Commerce history is incomplete.

[All cases, listings, peer paths, clocks, reinstatement records, splits and nearest five](t12_tables.md)

![First affected local close and following two sessions for each listed issuer](charts/t12_issuers.png)
""")
    (TMP/'digest.json').write_text(json.dumps({
        'topic':12,'headline':'THIN. Seven of eight announcement baskets rose on the first close, six beat their local indexes.',
        'n':8,'base_rate':'Raw advances 5,070/10,711 basket days. Above local indexes 4,991/10,711.',
        'caveat':'Eight of 14 issuers share two dates. Incomplete Entity List coverage. CXMT report after the cash close.',
        'assets':['688825.SS','000660.KS','005930.KS','2408.TW','2344.TW','MU','HSTECH','KOSPI'],
        'as_of':'2026-12-28','why_rejected':''
    },indent=2)+'\n')
    (TMP/'coverage.md').write_text("""| 12 | 1260H removals and court relief since 2021 | partial | 21 historical names plus CXMT. Five list versions and eleven notices, December cases via press. Missing official timestamps. |
| 12 | Entity List | partial | Five October–December CSL snapshots and two supplementary change archives. Arrow China month only. No verified dated removal in this subset. |
| 12 | Investment ban | partial | Xiaomi and Luokung court reports and a 68-name Treasury snapshot. Incomplete orders and change history. |
| 12 | List every case, search and gaps | partial | [Ledger](t12_ledger.csv) and [unresolved names](t12_unresolved.csv) frozen before reactions. Incomplete for unreported actions and early Commerce history. |
| 12 | Issuers D0, +1, +2 | done | All 14 identifiable primary listings among 23 historical names, two secondary lines and separate affiliate proxies. |
| 12 | CXMT 28 Dec | partial | 688825.SS pre-event and all peers as of 28 Dec. First available report 23:33 UTC. No post-event closes available. |
| 12 | Korean, Japanese, Taiwanese and US rivals D0, +1, +2 | partial | 53 distinct direct rival observations with prices plus 26 adjacent. Vivotek history absent. No close Japanese DRAM equivalent. |
| 12 | HSTECH and KOSPI D0, +1, +2 | done | Both complete for all eight historical announcement groups. |
| 12 | How many returned and how soon | partial | One confirmed same-day return, Hesai. Other cases censored and the programmes differ. |
| 12 | Prior states and matched bases | done | [Splits](t12_splits.csv) include unknowns. No verified security-specific leveraged TFF contract. |
| 12 | Five nearest prior settings | partial | [Five each](t12_nearest.csv) for CXMT, both indexes and covered peers. Both Taiwan targets lack three state blocks. |
| 12 | All-date comparisons, dates and rough chance | done | Same listed lines and separate date baskets with domestic-index controls at each horizon. |
| 12 | 22–28 Dec blanks and series ends | done | [Audit](t12_marks.csv) and [end dates](t12_securities.csv). No return spans a missing quote. |
| 12 | Chart | done | All 14 historical primary issuers with exact first close and cumulative D0 through +2. |
""")
    (TMP/'bullet.md').write_text('- **THIN · CXMT** Seven of eight US-list relief baskets rose on D0 versus 5,070/10,711 eligible days. Six beat their market versus 4,991/10,711. All five June names rose together and still trailed local indexes as a group.\n')
    (TMP/'candidate.md').write_text('**12 · Listed issuers after US list relief.** Freeze the first verifiable public court suspension or removal for each Chinese legal name under 1260H or the military investment ban. Include same-day redesignations. One primary listed line per name, no affiliates. Average within announcement, one vote per date. Measure prior local close to first affected cash close less the same-market price index, then cumulatively to +2. Compare positive frequency with every complete day for the identical basket. Keep later notices separate. D0 was 6/8 versus 4,991/10,711 and +2 was 7/8 versus 4,875/10,551. Verify original publication times before confirmation.\n')


if __name__=='__main__':
    chart()
    appendix()
    short()
