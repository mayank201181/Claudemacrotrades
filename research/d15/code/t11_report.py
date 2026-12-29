"""D15 January directional scorecards. Process frozen records only."""
import json
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np
import pandas as pd
from scipy.stats import binom

from t11_sources import ASSETS,D,W,save
from t11_scan import study, frozen

LABELS=dict(SPX='S&P 500',NKY='Nikkei 225',KOSPI='KOSPI',HSCEI='HSCEI',DXY='DXY',
            USDJPY='USDJPY',UST10='US 10y yield',Brent='Brent',Gold='Gold')
GROUPS=[('rest_month',1),('rest_month',5),('rest_year',1),('rest_year',5)]


def read(k):
    return pd.read_csv(D/f't11_{k}.csv')


def record(a,k,rule,win,h,period='January'):
    return a.loc[(k,rule,h,win,period)]


def scorecard():
    src=read('months')
    records=[]
    for (clock,horizon),g in src.groupby(['rule','window']):
        for h in [1,5,0]:
            a=g if not h else g.loc[g.n_days.eq(h)]
            jan=a.loc[a.month.eq(1)&a.n.gt(0)]
            other=a.loc[a.month.gt(1)&a.n.gt(0)]
            records.append(dict(clock=clock,horizon=horizon,days=str(h) if h else 'both',
                                january=len(jan),better=int(jan.hit.gt(jan.drift).sum()),
                                tied=int(jan.hit.eq(jan.drift).sum()),others=len(other),
                                other_better=int(other.hit.gt(other.drift).sum()),
                                other_tied=int(other.hit.eq(other.drift).sum())))
    save(pd.DataFrame(records),'scorecard')


def chart(a):
    ink='#193247'
    fig=plt.figure(figsize=(10.5,6.5))
    ax=fig.add_axes([.027,.155,.952,.63])
    ax.set_xlim(-.94,4.05)
    ax.set_ylim(-.5,8.5)
    ax.axis('off')
    fig.text(.028,.930,'Only one January rule beat the year-end drift, by one case',
             fontsize=16.5,color=ink,weight='bold')
    fig.text(.028,.872,'Each cell shows correct directions from the opening move  /  better fixed sign  /  years scored.',
             fontsize=11,color='#3c5368')
    for i,k in enumerate(ASSETS):
        y=8-i
        ax.text(-.92,y,LABELS[k],ha='left',va='center',color=ink,size=11,weight='bold' if i in [0,3] else 'normal')
        for j,(win,h) in enumerate(GROUPS):
            r=record(a,k,'US',win,h)
            delta=r.hit-r.drift
            color='#caeade' if delta>0 else '#f5ded7' if delta<0 else '#e9edf0'
            if i%2:
                ax.add_patch(Rectangle((-.94,y-.45),.90,.90,fc='#f3f5f6',ec='none'))
            ax.add_patch(Rectangle((j+.018,y-.445),.96,.89,fc=color,ec='none'))
            thin='*' if 0<r.n<10 else ''
            ax.text(j+.5,y,f'{r.hit}  /  {r.drift}  /  {r.n}{thin}',ha='center',va='center',
                    color=ink,size=10.8,weight='bold' if delta>0 else 'normal')
    for i,s in enumerate(['Day 1 → Jan end','Day 5 → Jan end','Day 1 → Dec end','Day 5 → Dec end']):
        ax.text(i+.5,8.79,s,ha='center',va='bottom',color=ink,fontsize=10.25,weight='bold')
    fig.text(.03,.098,'Green = more correct calls than drift. Red = fewer. Grey = tie. * THIN, Tokyo often closed on the first US day.',
             color='#445866',size=9.5)
    fig.text(.03,.047,'Start at local close on US session 1 or 5. End at final local close of the month or year. 1975–2026, complete years to 2025.',
             color='#445866',size=9.3)
    fig.savefig(D/'charts/t11_january.png',dpi=160)
    plt.close(fig)


def ratios(a,mode):
    lines=[]
    for k in ASSETS:
        cells=[]
        rule='local' if mode=='local' else 'US'
        for win,h in GROUPS:
            r=record(a,k,rule,win,h)
            alt=record(a,k,rule,win,h,'February to December')
            badge='†' if r.n<10 else ''
            if mode=='drift':
                cells.append(f'{r.hit}/{r.n}{badge} vs {r.drift}/{r.n}')
            elif mode=='magnitudes':
                cells.append(f'{r["median"]:+.2f}{badge} vs {alt["median"]:+.2f}')
            else:
                cells.append(f'{r.hit}/{r.n}{badge} vs {alt.hit}/{alt.n}')
        lines.append('| '+LABELS[k]+' | '+' | '.join(cells)+' |')
    return '\n'.join(lines)


def note_tables():
    z=read('january').query('asset=="HSCEI" and rule=="US" and n_days==5 and opening<0')
    rows=[]
    for r in z.itertuples():
        y=f'{r.rest_year:+.2f}' if np.isfinite(r.rest_year) else '—'
        rows.append(f'| {r.prior} | {r.signal} | {r.opening:+.2f} | {r.month_end} | {r.rest_month:+.2f} | {y} |')
    keep=read('nearest').query('asset=="SPX" and rule=="US" and n_days==5')
    close='\n'.join(f'| {r.rank} | {r.prior} | {r.signal} | {r.opening:+.2f} | {r.rest_month:+.2f} | {r.rest_year:+.2f} |'
                    for r in keep.itertuples())
    return '\n'.join(rows),close


def validate():
    q=frozen()
    months=read('ny_months')
    assert len(months)==625 and months.loc[624,'fifth']=='2027-01-08'
    assert len(q)==22464 and len(read('outcomes'))==q.status.eq('eligible').sum()
    assert read('nearest').groupby(['asset','rule','n_days']).size().eq(5).all()
    s=read('summary')
    assert s.hit.eq(s.up_and_up+s.down_and_down).all()
    assert s.n.eq(s.up+s.down+s.flat).all()
    assert s.n.eq(s.up_signal+s.down_signal).all()
    assert s.drift.eq(s[['up','down']].max(axis=1)).all()
    jan=read('january')
    assert jan.loc[jan.year.eq(2026),'rest_year'].isna().all()
    assert jan['signal'].gt(jan.prior).all() and jan['signal'].lt(jan.month_end).all()
    annual=s[(s.rule=='US')&s.window.eq('rest_year')&s['sample'].eq('January')]
    assert annual.hit.gt(annual.drift).sum()==1 and annual.loc[annual.hit.gt(annual.drift),'asset'].item()=='Brent'
    assert (annual.loc[annual.asset.eq('SPX'),'hit'].tolist()==[24,30])
    assert (annual.loc[annual.asset.eq('SPX'),'up'].tolist()==[39,37])
    assert len(jan.query('asset=="HSCEI" and rule=="US" and n_days==5 and opening<0 and rest_month<0'))==10
    assert round(100*binom.sf(9,13,18/33),1)==8.8
    assert len(read('target'))==9
    assert not read('outcomes').duplicated(['asset','year','month','rule','n_days']).any()
    scorecard()
    cards=read('scorecard')
    row=cards.query('clock=="US" and days=="both" and horizon=="rest_year"').iloc[0]
    assert (row.better,row.january,row.other_better,row.others)==(1,18,40,198)
    return s.set_index(['asset','rule','n_days','window','sample'])


def publish():
    a=validate()
    chart(a)
    hscei,matches=note_tables()
    heading="""| Instrument | D1 → month end | D5 → month end | D1 → Dec end | D5 → Dec end |
|---|---:|---:|---:|---:|"""
    (W/'section.md').write_text("""## 11. Drop the annual January rule

**None of nine assets beat their own drift from day five to year-end.** Across both starting days only Brent on day one did, 18/33 vs 17/33. The same exercise outside January beat drift in 40/198 asset × month × day combinations vs 1/18 in January. Drift takes the better fixed sign in hindsight. Horizons overlap and February–December starts have progressively less time left.

| S&P 500 own opening direction from prior close | Rest of Jan, same sign vs up | Other months to month end | Rest of year, same sign vs up | Other months to Dec end |
|---|---:|---:|---:|---:|
| First US close | 24/52 vs 33/52 | 289/571 | 24/51 vs 39/51 | 303/561 |
| Fifth US close | 29/52 vs 32/52 | 294/571 | 30/51 vs 37/51 | 314/561 |

- **The downside breaks it.** After a red first five sessions, the S&P fell further by December in 6/19 vs 14/51 overall. Median return was +8.72% vs +13.60% for all 51. Above the 200-day mean before January, day five called the year in 21/36 vs 25/36 up, at or below in 9/15 vs 12/15 up.
- **A shorter exception.** HSCEI fell further from the fifth US date to January end in 10/13 red starts vs 18/33 overall and 82/163 red starts in other months. Median −6.75% vs −2.82% and −0.13%. Just 6/13 stayed lower to December vs 15/31 overall.
- First and fifth US dates in 2027 are scheduled for 4 and 8 Jan. Compare each asset's prior close before 4 Jan to its local close on that date or 8 Jan, then measure from the signal to its final January or December close. US endpoints 29 Jan and 31 Dec. 1975–2026 where available, complete years to 2025. Tokyo was open on just seven eligible January first US dates. **Story unknown.**

![Opening direction and the better fixed sign from day one or five to month and year end](charts/t11_january.png)

[All nine assets, calendars, drift, controls and cases](t11.md) · [Pre-event splits](t11_pre.csv) · [Nearest five per asset](t11_nearest.csv), using provisional 28 Dec state.
""")
    digest=dict(topic=11,headline='S&P direction through the fifth US session matched the remaining year in 30/51 Januaries.',
                n=51,base_rate='37/51 always up, 314/561 using the same rule in other months to December',
                caveat='1975–2025 complete years. Other months have shorter remaining horizons. Drift is measured in hindsight.',
                assets=list(LABELS.values()),as_of='2026-12-28',
                why_rejected='A positive start continued in 24/32 years, close to 37/51 up overall. A negative start continued in just 6/19 vs 14/51 down overall. None of nine opening five-day rules beat drift.')
    (W/'digest.json').write_text(json.dumps(digest,indent=2)+'\n')
    (W/'bullet.md').write_text('- **HSCEI weakness carried through January.** After a fall to the fifth US close date, 10/13 fell further to month end vs 18/33 overall and 82/163 after weak starts outside January. Just 6/13 extended through December vs 15/31 overall. [§11](t11.md)\n')
    (W/'candidate.md').write_text("""### HSCEI after a weak start to January

Freeze the HSCEI price index at the Hong Kong close immediately before January’s first NYSE session and at the Hong Kong close on NYSE session five. Require local sessions on all five dates and complete closes throughout. If the opening return is strictly negative, record a hit only for a strictly negative return from that fifth close through the final January close. Compare hit count and median with all eligible January starts and negative starts in each other month, on the same calendar rule. No shifting holiday dates or replacing a missing session. The broad scan gave 10/13 vs 18/33 for January. With all five sessions required, negative openings across all months extended in 67/119.
""")
    (W/'coverage.md').write_text("""| 11 | 1975–2026 session list and audit | done | [624 historical months and one scheduled](t11_ny_months.csv), [frozen asset dates](t11_dates.csv), [exclusions](t11_calendar_audit.csv). |
| 11 | S&P 500 and US 10y | done | Full interval on NYSE and Treasury grids. |
| 11 | Nikkei | partial | Early JPX weekday proxy, [gaps](t11_gaps.csv), January first US day THIN. |
| 11 | KOSPI | partial | KRX since May 1995, six unresolved closes. |
| 11 | HSCEI | partial | July 1993 onward, two unresolved closes. |
| 11 | DXY and USDJPY | partial | Early DXY and later USDJPY gaps. US noon FX switched to NY17 in 2006. |
| 11 | Brent and gold | partial | Brent from 1987 and gold from 1979, futures substitutions. |
| 11 | One and five sessions through January end | done | [Scored Jan windows](t11_summary.csv), US and native clocks. |
| 11 | One and five sessions to December end | done | [Complete years](t11_january.csv) through 2025. 2026 partial separately. |
| 11 | All other months, drift, sign and size | done | [Every month](t11_months.csv), [opening direction](t11_sides.csv), [scorecard](t11_scorecard.csv). |
| 11 | Turn split | done | [Two legs](t11_turns.csv) and [statistics](t11_turn_summary.csv) for extended other-month comparison. |
| 11 | TFF and C12 conditional counts | partial | [Splits](t11_pre.csv) include week, month, 50/200, vol, US 2y. Five matching TFF markets, shorter histories. |
| 11 | Five nearest setups | done | [Five per asset, clock and day](t11_nearest.csv) using provisional 28 Dec state. |
| 11 | Base rates and THIN | done | All-month references, drift and illustrative chance with dates. |
| 11 | Seasonal mechanism | partial | Story unknown. |
| 11 | Series end and blank check | done | [22–28 Dec](t11_availability.csv) with 28 Dec marks for all nine. |
| 11 | Chart | done | [Nine assets and four windows](charts/t11_january.png). |
""")
    appendix(a,hscei,matches,heading)


def appendix(a,hscei,matches,heading):
    (D/'t11.md').write_text(f"""# 11. The first five sessions missed more years than a fixed sign did

**Annual continuation fails the drift comparison.** None of the nine fifth-day signs beat the better constant direction for the rest of the year. A first-day advantage survived in Brent by a single case, 18/33 vs 17/33. Pooling both rules gives 1/18 beating drift vs 40/198 for other months. For the remainder of January it is 5/18 vs 32/198 for other months. These counts share instruments, observations and end dates. They are descriptive, with a hindsight hurdle. Story unknown.

## What the comparison measures

- **Dates frozen first.** [NYSE calendar](t11_ny_months.csv) covers all 624 months from January 1975 to December 2026 and the pending January 2027. [22,464 planned windows](t11_dates.csv) span both clocks, both opening intervals and nine assets. [Status counts](t11_calendar_audit.csv) separate prehistory, closure and unobserved marks. S&P prices cover the full NYSE session grid. No return sign selected a date. [Exclusions by horizon](t11_sample.csv) show flat starts and incomplete responses.
- **US clock.** For each instrument take its own move from the last local observation strictly before the first US date to the local close on that date (D1) or on the fifth US date (D5). This compares dates, with the Asian close earlier than New York. A closed local market at the deadline leaves no signal. Intermediate holidays can shorten the opening move. The [summary](t11_summary.csv) also requires all five US dates open in a separate panel. The native clock instead takes each market's own first and fifth sessions from its prior month-end. Futures and daily reference series use the dated grids below.
- **Remainders.** From the signal close to the final local close that month or December, inclusive of the move after the signal only. The [dated returns](t11_outcomes.csv) are price percentages except US 10y yield changes in bp, where higher means rising yields. A flat opening gives no forecast, a flat outcome misses. No interval spans an unknown scheduled close. [January details](t11_january.csv) include the following one and two local sessions from that signal and the separate month-end to year-end return. These are calendar associations.
- **Censoring.** January responses run to 2026, finished years to 2025. In 2026 the S&P gained 0.19% from the previous close through 2 Jan and 1.11% through 8 Jan. It gained another 1.17% and 0.25% respectively to 30 Jan. Through 28 Dec the two partial remainders were +8.17% and +7.19%. The partial columns never enter the scores. Ordinary months run through November for monthly returns. For 2027 the US anchor is 31 Dec 2026, signals 4 and 8 Jan, endpoints 29 Jan and 31 Dec.
- **Turn split.** When a January opening crosses years the prior mark is the final December close, so the first leg is zero. The second is that close to D1 or D5. No main response crosses year-end. A comparison from a later month to December has less time left. To assess comparable span, [extend through the month preceding the next anniversary](t11_turns.csv) on the same series and [score the two legs separately](t11_turn_summary.csv). From non-January fifth closes the S&P matched through the December close in 314/561 vs 404/561 up, then 300/561 vs 394/561 up from that close to the second endpoint.
- **Benchmarks.** The fixed sign is the more frequent direction on the identical set of eligible dates. The independent benchmark multiplies opening-up frequency by remainder-up frequency and adds the corresponding down product. [Every month separately](t11_months.csv), [opening signs](t11_sides.csv), [summary](t11_summary.csv) and [aggregate counts](t11_scorecard.csv) give denominators, both signs and comparisons. The all_ fields compare the same horizon and rule across all eligible months, with matching period or state for subgroups. † THIN when fewer than ten observations. Dates and illustrative one-sided binomial tails in the observed direction accompany thin counts. The calculation assumes independent trials using observed sign frequencies. It ignores clustering.

## January's direction versus the stronger fixed sign

Hits / scored vs the more frequent sign / scored, on the US clock. Dec end means the final local observation of that year. The instrument's first qualifying close in January starts the D1 remainder. D5 uses the fifth US date.

{heading}
{ratios(a,'drift')}

## January versus the same signal outside January

January hits / scored vs February–December hits / scored. Each ordinary start uses its own D1 or D5 close to its own month-end or December.

{heading}
{ratios(a,'placebo')}

Median subsequent change for January vs February–December, identical scored samples to the preceding table. US yields in bp, prices in percent.

{heading}
{ratios(a,'magnitudes')}

**Native calendar check.** Same comparison using the first and fifth local sessions and the prior local month-end for every month. Three of 18 annual January rules beat drift vs 40/198 for other months. Tokyo's first US day is particularly unrepresentative. The seven scored dates were 4 January in 1982, 1988, 1993, 1999, 2010, 2016 and 2021. Its 3/7 to month-end vs 5/7 up and 2/7 to year-end vs 6/7 up have illustrative lower tails of 57% and 32% respectively. THIN.

{heading}
{ratios(a,'local')}

## A weak equity start often reversed

- **S&P.** After a positive D5 the index rose to December in 24/32 vs 37/51 overall, after a negative start it fell in 6/19 vs 14/51 overall. Across both signs, 30/51 matched vs 55.7% under independent signs and 344/612 for all calendar months. The median after a red D5 was +8.72% vs +13.60% across all 51 Januaries. Reset the response to the final January close and the D5 sign matched February through December in 33/51 vs 40/51 up.
- **HSCEI to month-end.** The D5 sign continued in 22/33 Januaries vs 18/33 for the better fixed sign and 175/349 in other months. Following a red D5, 10/13 fell further by January end vs 18/33 overall. This compares with 82/163 after red starts in other months and 92/176 after red starts across all months. Median changes were −6.75% vs −2.82% for all Januaries and −0.13% for red starts elsewhere. All 33 January cases had Hong Kong sessions on all five US dates. Using 18/33 as an independent down probability gives an illustrative 8.8% chance of at least ten declines in 13. Since 2000, seven of ten red starts extended vs 13/27 overall. By December just 6/13 extended vs 15/31 overall.

Every red HSCEI opening through US date five, 1994–2026. Endpoints are Hong Kong closes. December is the same year's last close.

| Prior close | Fifth day | Opening % | Month end | Rest of Jan % | Rest of year % |
|---|---|---:|---|---:|---:|
{hscei}

## Pre-opening splits and provisional analogues

[State counts](t11_pre.csv) use each final close before the opening period. D5 also has a second panel as of the last close before that signal day. Week and month use 5 and 21 sessions, mean distances use 50 and 200 sessions, realised volatility uses 20 sessions relative to the preceding 252-day median. US 2y changes use 5 and 21 marks. Positive vs non-positive, volatility ratio above vs at or below one. TFF comparisons use leveraged-fund net contracts and trailing percentile above vs at or below 50. For earlier closes US data are lagged a calendar day, except synchronous Treasury fixes. TFF positions refer to the contract, including yen rather than USDJPY. Latest matching release 23 Dec for S&P, Nikkei, yen, DXY and US 10y. No equivalent in the shared leveraged series for HSCEI, KOSPI, Brent or gold.

The S&P D5 sign matched to December in 21/36 above its prior 200-day mean vs 25/36 up and 257/450 matching across all months in that state. At or below, 9/15 vs 12/15 up and 87/162 matching. [28 Dec state](t11_target.csv) is provisional until year-end. [Closest five](t11_nearest.csv) per asset, clock and rule compare only pre-opening state among completed annual and monthly cases. C12 standardises differences in each component by historical dispersion, penalises missing history by one squared standard deviation, then gives equal weight to available blocks. The closest S&P D5 cases all rose afterwards to December, 5/5 vs 37/51 up. THIN, illustrative chance 20%. Four lack positioning history.

| Rank | Prior | Signal | Opening % | Rest Jan % | Rest year % |
|---:|---|---|---:|---:|---:|
{matches}

## Coverage and replication

[Source receipts](t11_sources.csv), [shared rates and FX](common_sources.csv), [market receipts](market_sources.csv), [regional closes](t03_sources.csv), [overlap comparisons](t11_overlap.csv), [22–28 Dec grid](t11_availability.csv) and [unknown closes](t11_gaps.csv). All nine current series end 28 Dec 2026 with no open-day blanks in the final week on these calendars. Each series transition is at a calendar-year boundary, with the preceding December anchor taken on the new series as well. Futures rolls and different fixing times matter.

- S&P price index via Yahoo ^GSPC on NYSE sessions. US 10y via H.15 and Treasury daily yields. DXY via DX-Y.NYB on NYSE dates with dated secondary archive fills. Even [early shared Fed closures](t11_dxy_closures.csv) stay unknown where an ICE close could not be established.
- USDJPY via H.10 noon on rate dates through 2005, then NY17 via the shared daily archive with start dates advanced to closing day and recent hourly bars, plus same-date USDJPY archive supplements. No Yahoo daily FX date inference. The NY17 archive begins 1999 and H.10 overlap file runs to December 2006.
- Nikkei via ^N225, the regional archive, NKY archive and publisher. JPX weekday calendar proxy before 1997 misses old Saturday sessions. KOSPI via KRX archive from May 1995, then ^KS11 where needed. KRX confirms 29 June 2026 at 8394.65 and no index row on the 17 July public holiday. HSCEI via ^HSCE from July 1993 plus the HSCEI archive and the final Hong Kong hourly observation on 28 Dec. Secondary archives occasionally disagree, notably for DXY. Primary marks take precedence.
- Brent spot via EIA from May 1987 through study year 1989, overlap file ends 22 Dec 2026. Near futures thereafter via BZ=F, the C18 BRENT_W convention and two dated price archives, on London dates to 2005 and NYSE dates thereafter. The contract exceptions of 17–27 Dec 2002 and 15–18 Aug 2003 are explicit in code. Gold via BoE XUDLGPD from January 1979 through 2016, overlap ends 26 May 2017, then GC=F on NYSE dates.
- Sources wanted include direct LBMA afternoon history (HTTP 403), earlier validated gold, Brent and Korean closes, older Tokyo weekend calendars, and independent confirmation of gaps. Pre-inception dates remain empty.
- In the shared environment run [calendar and list](code/t11_calendar.py) using [sources](code/t11_sources.py), then [scan](code/t11_scan.py) and [report](code/t11_report.py). The scan checks the original NYSE calendar and full plan hashes before evaluating signs. The report checks counts, dates and censoring.
""")


if __name__=='__main__':
    publish()
