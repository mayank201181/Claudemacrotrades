"""Rebuild the China section, article and figure against the dated ledgers."""
import json
from matplotlib import pyplot as plt
import pandas as pd

from t08_scan import D,W,KNOWN,study,final_three
from t08_liquidity import timing


def read(k):
    return pd.read_csv(D/f't08_{k}.csv')


def chart():
    s=read('summary').query('asset=="CGB10"').set_index(['condition','window'])
    ink='#17364a'
    fig,axes=plt.subplots(1,3,figsize=(10.6,4.25),sharey=True)
    fig.subplots_adjust(left=.075,right=.97,top=.72,bottom=.235,wspace=.23)
    fig.text(.025,.90,'China 10y yield fell less often on initial credit scares',color=ink,size=16,weight='bold')
    fig.text(.025,.807,'Share of closes below the last pre-event yield   •   D0, next and second subsequent close',
             color='#445866',size=11)
    for ax,key,title in zip(axes,['first','first, 2y up','all ledger, 2y up'],
                            ['First per issuer','First, US 2y up','All reports, US 2y up']):
        q=s.loc[key].reindex(['D0','D1','D2'])
        ax.bar(range(3),q.lower_pct,width=.58,color=['#397b91','#397b91','#08776c'])
        ax.scatter(range(3),q.all_lower_pct,marker='_',color='#ba451d',s=600,lw=3,zorder=4)
        for i,r in enumerate(q.itertuples()):
            ax.text(i,r.lower_pct*.5,f'{r.lower}/{r.n}',ha='center',va='center',color='white',size=10,weight='bold')
            ax.text(i,r.all_lower_pct+2.5,f'{r.all_lower_pct:.0f}%',ha='center',color='#933915',size=9.5)
        ax.set_ylim(0,70)
        ax.set_xticks([0,1,2],['D0','+1','+2'])
        ax.set_yticks([0,20,40,60],['0%','20%','40%','60%'])
        ax.set_title(title,size=11,color=ink,weight='bold',loc='left')
        ax.set_axisbelow(True)
        ax.grid(axis='y',color='#dce1e5',lw=.6)
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0,labelcolor=ink,pad=6)
    fig.text(.025,.094,'Orange marks show ordinary dates under the same US 2y condition. Up = positive change over five sessions before the shock.',
             color='#445866',size=9)
    fig.text(.025,.029,'ChinaBond   •   2015–26   •   Incomplete issuer coverage after June 2021. All reports include repeats and comparator cases.',
             color='#445866',size=9)
    fig.savefig(D/'charts/t08_china.png',dpi=155)
    plt.close(fig)


def build():
    ev,x=study()
    final_three(x)
    timing(x)
    chart()
    s=read('summary').query('condition=="first"').set_index(['asset','window'])
    path=read('paths').set_index(['id','asset'])
    near=read('nearest')
    assert len(near)==50 and len(path)==1300
    assert s.at[('CGB10','D2'),'lower']==14 and s.at[('CGB10','D2'),'n']==41
    assert read('low_summary').query('asset=="CGB30" and condition=="any 17m low" and window=="second"').lower.item()==62
    assert read('timing_summary').query('asset=="CGB10" and pool=="first" and timing=="before"').observed.item()==8
    def out(v):
        return f'{v:+.2f}' if pd.notna(v) else '—'
    labels={'CGB10':'CGB 10y','CGB30':'CGB 30y','AAA1':'AAA 1y','AA1':'AA 1y',
            'AAA spread':'AAA less CGB','AA spread':'AA less CGB','FR007':'FR007','USDCNH':'USDCNH',
            'HSCEI':'HSCEI','Copper':'Copper'}
    def line(k,short=False):
        vals=[]
        for w in (['D0','D1','D2'] if short else ['D0','D1','D2','B20']):
            r=s.loc[(k,w)]
            hits=f'{r.lower}/{r.n} vs {r.all_lower:,}/{r.all_n:,}'
            vals.append(hits if short else hits+f'<br>{out(r["median"])} vs {out(r.all_median)}')
        return '| '+labels[k]+' | '+' | '.join(vals)+' |'
    slim='\n'.join(line(k,True) for k in ['CGB10','CGB30','AAA1','FR007','USDCNH','HSCEI','Copper'])
    wide='\n'.join(line(k) for k in labels)
    names=['Baoshang','Yongcheng','Huarong','Huafa support','Huafa freeze','Huafa downgrade','Huafa freeze update']
    named=[]
    for key,label in zip(KNOWN,names):
        units=[]
        for k in ['CGB10','CGB30','FR007','USDCNH','HSCEI','Copper']:
            r=path.loc[(key,k)]
            units.append(' / '.join(out(r[w]) for w in ['D0','D1','D2']))
        named.append('| '+label+' · '+path.at[(key,'CGB10'),'day']+' | '+' | '.join(units)+' |')
    named='\n'.join(named)
    closest='\n'.join('| '+r.date+' | '+r.ids+' | '+r.prior+f' | {out(r.D0)} | {out(r.D1)} | {out(r.D2)} |'
                       for r in near[near.asset=='CGB10'].itertuples())
    section=f"""## 8. The Guangdong freeze was a repeat. Liquidity came first on 28 Dec

At 09:21 Beijing the PBoC added RMB 56bn overnight, +38bn net. At 11:23 a wire reported further Zhuhai Huafa equity freezes, following the 21 Dec disclosure. This is a plausible match to the Nikkei story, unconfirmed. 10y and 30y yields fell 0.41 and 2.76 bp from 25 Dec. **30y at 1.9337% was the lowest since 22 Jul 2025.** A 17-month low added little. Two closes later the yield was lower on 62/115 vs 1,137/2,124 ordinary starts.

| First per issuer, lower vs all | D0 | +1 | +2 |
| --- | --- | --- | --- |
{slim}

Each column starts at the prior close and ends at the indicated local close. After a **five-session rise in US 2y** like the +4 bp into this report, China 10y fell through +2 on only 2/15 initial dates vs 821/1,490. With repeats and comparators, 25/50. The register has no cases in 2022–25 because coverage lapsed. AA+ missing. FR007 ends 22 Dec. On 8/17 initial dates with timing data, 10y first fell before the earliest reported gross operation vs 53% on comparable dates. No inference about policy intent.

[Full event register, named cases, liquidity, preconditions and nearest five](t08.md)

![Government yield response on initial and repeated reports](charts/t08_china.png)
"""
    (W/'section.md').write_text(section)
    appendix=f"""# 8. When one Chinese borrower comes under pressure

**The 28 Dec liquidity operation preceded the freeze headline.** The PBoC conducted RMB 56bn of overnight reverse repos at 09:21 Beijing, a net injection of RMB 38bn. At 11:23 an Eastmoney item reported additional freezes of equity interests held by Zhuhai Huafa. That timestamps the report only. A further RMB 200bn seven-day operation for 29 Dec was announced after the 28 Dec close and is excluded from realised operations. [Source archive](t08_event_sources.csv), current IDs 8de29abcee1b6b2a269c, 279a7f45238d72e3ddbd, 75cd15e9675316b2d32d and 9596d0b2647a1cfe0ba7.

City support featured in a 4 Nov interview with Zhuhai SASAC and Huafa. The 21 Dec evening disclosure of an earlier freeze and the 23 Dec Huafa subsidiary downgrade to AA+ make this a continuing liquidity concern. I could not verify the Nikkei Asia story or establish that Huafa was its subject. There is no confirmed missed payment in these reports.

## D0, +1 and +2

Measure from the **last close before D0** to that close, the next and the second subsequent close. D0 is the event date or next local session. Known late announcements move to the next Asian day. Date-only records can contain after-close news. Mainland records include interbank make-up dates. HK, New York and COMEX follow their own grids. CGB, corporate yields, 1y spreads and repo in bp. Equity, FX and copper in %, USDCNH positive for weaker offshore RMB. Lower means strictly negative, zeros remain in n.

Each cell gives count lower / n against all comparable starts, then median against ordinary median. First severe register observation per issuer plus the named supplemental state cases. Coincident local dates count once. D0 close → +20 is **background, not caused by the event**. Exclude calendar turns in both groups and preserve individual legs in [year splits](t08_turns.csv).

| Measure | Prior → D0 | Prior → +1 | Prior → +2 | Background D0 → +20 |
| --- | --- | --- | --- | --- |
{wide}

The distinction between yields and spreads matters. AAA yields fell on only 3/14 dates through +2 vs 998/1,720 ordinarily, but AAA spreads narrowed on 8/14 vs 883/1,720. The sovereign leg moved too. The AA comparison is a different rating. A 1y AA+ history could not be verified.

**Coverage sensitivity.** Through +2, the 10y fell in 14/38 first-date observations from the main register vs 823/1,598 during its coverage period. All its recorded dates give 46/98 vs 823/1,598. Broadening to all 130 records, including comparators and follow-ons, gives 56/116 vs 1,614/2,960. [Counts and medians by subsample](t08_summary.csv) · [Every dated path](t08_paths.csv).

## Named cases

The date shown is mainland D0. See [individual paths](t08_paths.csv) for each market’s start and end. Each triple is prior close → D0 / +1 / +2. Blank denotes unavailable or pending.

| Case | 10y bp | 30y bp | FR007 bp | USDCNH % | HSCEI % | Copper % |
| --- | --- | --- | --- | --- | --- | --- |
{named}

- **Baoshang** was taken over on the evening of 24 May 2019 per the dated 27 May commentary in source `baoshang`. RBA October 2019 Financial Stability Review describes a private bank. It appears separately as requested and is excluded from the primary SOE set.
- **Yongcheng Coal** missed the 10 Nov 2020 payment on 20永煤SCP003. Huachuang Securities, 25 Feb 2021, p. 37, provides the date and the state ownership context. Both tabular source searches missed this event.
- **Huarong** uses the first HKEX session without active 2799.HK volume after 31 Mar 2021. Trading resumes 5 Jan 2022 in the Yahoo series. RBA October 2021 identifies months of stress and the state-backed rescue. The 1 Apr halt is an observable proxy for the April scare. It cannot pin down when bondholders learned the news.

## Cash operations and the first lower yield

[Gross operations](market_operations.csv) · [All 130 matches](market_liquidity.csv) · [Yield chronology](t08_timing.csv) · [Timing benchmarks](t08_timing_summary.csv) · [Reuters archive](wire_source.csv). First identified report of a gross addition starting on the eligible Asia day within 20 **calendar** days, capped on 28 Dec. This gives an upper bound on the delay. Daily coverage is incomplete and a rollover can coincide with a net withdrawal. 58 of 130 issuer-date rows have a match. The other 72 are unknown. Repeated operations and overlapping issuers limit independence.

| Mainland D0 | First identified operation, RMB bn | Calendar lag from eligible date | First 10y / 30y close below prior |
| --- | --- | --- | --- |
| Baoshang 27 May 2019 | 6 Jun, MLF 500 | 12 days from Sat 25 May | 28 May / 29 May, both earlier |
| Yongcheng 10 Nov 2020 | 16 Nov, MLF 800 | 6 | Both 10 Nov, then both higher by +2 |
| Huarong 1 Apr 2021 | 15 Apr, MLF 150 | 14 | Both 13 Apr |
| Huafa 5 Nov 2026 | 5 Nov, overnight 263 | 0 | 5 Nov / 6 Nov |
| Huafa 22 Dec 2026 | 22 Dec, overnight 247, net −149 | 0 | No 10y fall through 24 Dec / 22 Dec |
| Huafa 24 Dec 2026 | 24 Dec, overnight 58.5, net −58.5 | 0 | No 10y fall through 28 Dec / 28 Dec |
| Huafa 28 Dec 2026 | 28 Dec, overnight 56, net +38 | Before headline | Both 28 Dec. Next sessions pending |

On initial dates with an observed operation and two subsequent closes available, measure the first close below the pre-event yield, from D0 through two bond sessions after the report. Control percentages reweight ordinary start dates to the same mix of session delays. “Same day” leaves intraday ordering unresolved.

| Bond | Before | Same day | Following two | No lower close |
| --- | --- | --- | --- | --- |
| 10y | 8/17 vs 53.0% | 1/17 vs 17.0% | 1/17 vs 7.8% | 7/17 vs 22.1% |
| 30y | 7/15 vs 47.9% | 3/15 vs 18.7% | 1/15 vs 8.5% | 4/15 vs 24.9% |

[RRR cuts](t08_reserve_cuts.csv) from the C33 archived policy calendar are context only. The dates above use gross cash reports. No causal attribution to the credit event.
"""
    appendix+=f"""
## The July 2025 comparison and the turn

The 30y government YTM was 1.9337% at the 28 Dec close after 1.9613% on 25 Dec. The last close that low was 1.9335% on 22 Jul 2025. The corresponding 10y was 1.5456%, down 0.41 bp. The 1y AAA curve was 1.4589%, down 0.69 bp, narrowing the spread by 0.13 bp to 41.46 bp. The 28 Dec DR007 change was +6 bp in a separate file. The FR007 fixing series ends 22 Dec at 1.31%. These rates are kept separate.

For the **low-close** study require a closing low over a complete 17-calendar-month window including that close. Start at that close, so no part of the move into it is credited. [Low dates](t08_low.csv) · [Every path](t08_low_paths.csv) · [Controls](t08_low_summary.csv).

- 30y fell over the next session on 66/118 low dates vs 1,078/2,133, then on a cumulative two-close basis on 62/115 vs 1,137/2,124. At fresh lows following 20 clear sessions, as on 28 Dec, it fell over two closes on 5/14 vs 1,137/2,124.
- Only two first-issuer dates coincided with a low, 19 Nov 2018 and 6 Mar 2020. THIN. Over the next two closes 30y fell in 1/2 vs 62/115 on all lows, a roughly 71% chance of one or fewer. A different question uses a low at the close **before** the event. On 19 Nov 2018 and 16 Aug 2019, the prior close qualified. By +2 the yield was lower in 0/2 vs 59/112, roughly 22% chance. The 25 Dec pre-event close did not qualify.
- **28 Dec → 31 Dec → 17th subsequent mainland session**, assuming three more 2026 sessions. This +20 background is **not caused by the event**. In the nine complete earlier turns, the 30y fell on the December leg in 6/9 vs 1,403/2,627 ordinary three-session intervals, then on the January leg in 4/9 vs 1,373/2,459 ordinary 17-session intervals. THIN, respective chance tails 33% and 36%. [Dates](t08_turn30.csv) · [Statistics](t08_turn30_summary.csv). Seasonal story unknown.

## Pre-event conditioning

The last eligible five-session US 2y move before the mainland report was +4 bp. With that sign, China’s 10y yield was lower by +2 in **2/15** initial observations vs **821/1,490** rising-US-2y starts, median change +2.00 bp vs −0.41 bp. When US 2y was flat/down it fell in 12/26 vs 793/1,470, median 0 vs −0.26 bp. **Repetition cuts the distinction.** Including follow-on reports and comparators gave 25/50 vs 821/1,490 in the rising group. Huafa on 28 Dec is a follow-on.

[Prior-close state](t08_target.csv) · [All splits](t08_pre.csv) · [Five matches for each instrument](t08_nearest.csv). Each side measured through the last close before the event. C12 uses own 5/21-session move, distances from 50/200-session means, 5/21-session US 2y change, 20-day RV / prior 252-day median and released leveraged-fund nets when available. Split above vs at/below zero and above vs at/below one for RV. For yields and spreads use bp differences and their volatility. Lag US information one calendar day at Asian closes.

CFTC TFF futures-only code 082744 has just five isolated reports in 2022 and 2024 and changed contract convention. Ten-day staleness limit, no eligible event observations or three-year percentile. No corresponding leveraged-fund histories for the local curves, repo, HSCEI or COMEX copper. Commodity managed money is a different population.

C12 distances equally weight available blocks. Require three and both D0 and +2 marks. The copper tape has blank holiday closes, leaving only a week and rates block for current matching. Those five comparisons are explicitly reduced. The last five repo matches use the **stale 22 Dec fixing state**. Current repo state unknown. The nearest 10y hit is part of the same Huafa episode.

| Nearest 10y D0 | Issuer IDs | Prior | To D0, bp | To +1 | To +2 |
| --- | --- | --- | --- | --- | --- |
{closest}

## How the list was frozen

- [Issuer register](t08_events.csv) · [Individual bonds and source rows](t08_instruments.csv) · [Year audit](t08_audit.csv). The 813-row archived default workbook contains 176 records from 42 issuers tagged central or local state-owned since 2015, giving 109 issuer-days. Include all register events, including technical delays and workout announcements. The second forecast dataset has 151 distinct instrument/date/issuer default flags among exact issuer matches, adding 14 issuer dates. These are auxiliary cases. Ownership labels are archive snapshots. Restructurings and changes of control, particularly in aviation, make contemporaneous state status uncertain.
- The seven hand-checked records above complete a **130-row frozen list**. The primary screen uses the first date per issuer in the ownership-tagged register plus Yongcheng, Huarong and the initial Huafa freeze, 45 observations before session collisions. The early city support item, subsidiary rating action, repeat freeze, secondary-only flags and private bank enter the all-ledger sensitivity.
- [Oct–Dec wire screen](t08_wire_audit.csv) searched 88 available daily files for state ownership, Huafa and distress language, yielding 21 text matches for manual review, plus the Perps-news archive for 21–28 Dec. Omitted news, delayed notices, and unrecorded technical defaults are likely. The broad register ends June 2021. No identified cases in **2022–25** is a source gap. No dates were added after matching to market moves.
- [Event receipts](t08_event_sources.csv) · [Market receipts](t08_market_sources.csv) · [Availability and end dates](t08_availability.csv) · [Separate DR007 changes](t08_dr007.csv). ChinaBond 10y before May 2016 via LY069, 2,600 of 2,601 overlapping marks within 0.1 bp of the primary archive. Primary 30y starts May 2016 and corporate curves Jan 2020. FR007 overlap of 682 common fixings agrees exactly. The HSCEI blank 28 Dec close is filled at 7,609.85 from Yahoo hourly, checked against wire e9e87f54b917d96d6eb8. USDCNH is OANDA daily start + one New York calendar day, then Yahoo completed 16:00–17:00 New York hour. No Yahoo FX daily bars. HG=F is a continuous futures proxy with roll effects. All expected marks 22–28 Dec are present except the four late FR007 marks. No gap is crossed in a measured path.
- Ordinary controls include all same-market dates from 2015 with full same-year marks and the same split where specified. THIN means 1–9 observations. The directional one-sided binomial tail at the ordinary hit fraction describes scale only. Signals and overlapping horizons are dependent.

### Sources wanted

Nikkei Asia, GDELT and ChinaMoney FR007 returned 403. The 18 Oct news archive returned 503. Further public repository searches were rate-limited. Missing are a current national default and ownership register, historical announcement clocks, 1y AA+ levels, weighted seven-day repo and a complete net open-market operation history.

### Rebuild

Run `t08_events.py`, then `t08_inputs.py`, then shared `liquidity.py` with its wire archive, then `t08_report.py`. The market scripts verify the pre-outcome ledger checksum. The event extraction needs pdftotext. Output files retain source dates and row identifiers.
"""
    (D/'t08.md').write_text(appendix)
    (W/'coverage.md').write_text("""| 8 | State issuer event search, date freeze and missing periods | partial | [130-row list](t08_events.csv) and [audit](t08_audit.csv). Broad ownership register ends June 2021. 2022–25 gap. |
| 8 | Baoshang, Yongcheng, Huarong | done | Named [chronology](t08.md). Baoshang was private per RBA, treated separately. Huarong April halt proxy. |
| 8 | 28 Dec Guangdong case | partial | Zhuhai Huafa freeze report 11:23 Beijing from Eastmoney. Nikkei match unconfirmed. |
| 8 | 1y AAA corporate yield and spread | partial | ChinaBond from Jan 2020. [Dated paths](t08_paths.csv). |
| 8 | 1y AA+ | not done | No verified series. AA shown separately. |
| 8 | Government yields 10y and 30y | partial | 10y from 2015, 30y from May 2016 through 28 Dec. |
| 8 | Seven-day repo | partial | FR007 fixing through 22 Dec, subsequent dates unknown. DR007 changes separately. |
| 8 | USDCNH, HSCEI, copper | done | [Marks](t08_availability.csv). NY17 FX, local index and HG=F with roll caveat. |
| 8 | D0, +1, +2 and +20 background | done | [All horizons](t08_summary.csv) except missing, censored or [split turns](t08_turns.csv). |
| 8 | PBoC timing and government bond rally | partial | [Operations](market_liquidity.csv) on 58/130 within 20 calendar days. [Yield timing](t08_timing.csv). Report lags are upper bounds. |
| 8 | July 2025 comparison and state increment | done | Last lower 22 Jul 2025. [17-month lows](t08_low_summary.csv) both standalone and coincident. |
| 8 | Week/month, 50/200, US2, RV, TFF splits | partial | [Counts](t08_pre.csv). Missing copper states. No matching leveraged TFF dates. |
| 8 | Nearest five | partial | [Five per measure](t08_nearest.csv), reduced copper state, stale 22 Dec repo target. |
| 8 | Ordinary controls and small samples | done | Direction, size, state controls, THIN dates and chance tails. |
| 8 | Chart | done | [Initial and repeat events](charts/t08_china.png). |
""")
    (W/'bullet.md').write_text("""- **Repeat Chinese credit headlines lost the distinction.** With US 2y up into a scare, China 10y fell from prior close to +2 on 2/15 first dates vs 821/1,490, but 25/50 including repeats and comparators. Huafa was a repeat. Coverage gaps after 2021. [8](t08.md)
""")
    (W/'candidate.md').write_text('''### 8. Initial state-borrower distress after rising US yields

Require a confirmed state owner at the time of the first public missed payment or severe liquidity notice per issuer. Use the first local ChinaBond close after that notice, one case per session. Condition on a strictly positive five-session US 2y change known by the prior mainland close. Measure 10y CGB yield change from that prior close through the second subsequent close against all equivalent ordinary dates. Exclude later reports. The scan gave 2/15 lower vs 821/1,490, fading to 25/50 with repeats and comparators. A complete issuer register and release timestamps are required.
''')
    digest=dict(topic=8,headline='China 10y yield fell through +2 on only 2/15 initial issuer dates after a five-session US 2y rise. Including repeat reports and comparators gave 25/50.',
                n=15,base_rate='821/1,490 lower, prior close to +2 on rising-US-2y dates',
                caveat='Issuer coverage thin after June 2021. Huafa is a repeat. Its match to the Nikkei report is unconfirmed.',
                assets=['China 10y','China 30y','AAA','AA','FR007','USDCNH','HSCEI','copper'],
                as_of='2026-12-28',why_rejected='Across all 17-month lows, 30y yields fell over two closes in 62/115 vs 1,137/2,124 ordinarily.')
    (W/'digest.json').write_text(json.dumps(digest,indent=2)+'\n')


if __name__=='__main__':
    build()
