"""Render the topic note and integration fragments. Run after t03_scan.py."""
import json

import pandas as pd

from t03_chart import draw
from t03_scan import ALL, C32, JOINT, LATE, c32_check
from t03_sources import BASE, CUT, WORK, checked_panel

LABELS={'Low':'VIX low alone','M1':'MOVE jump, 1d','M5':'MOVE jump, 5d',
        'Both1':'Low + 1d jump','Both5':'Low + 5d jump','Prior1':'Prior low + 1d jump'}
NAMES={'VIX':'VIX ↑, pt','MOVE':'MOVE ↓, pt','SPX':'S&P ↑, %','JPYRV':'USDJPY RV ↑, vol pt',
       'HY':'HY wider, bp','NKY':'Nikkei ↑, %','KOSPI':'KOSPI ↑, %','Size':'Quiet S&P, %/day',
       'Delayed':'Quiet S&P, delayed, %/day'}


def load(label):
    return pd.read_csv(BASE/f't03_{label}.csv')


def table(header,rows):
    def line(row):
        return '| '+' | '.join(map(str,row))+' |'
    return '\n'.join([line(header),line(['---']*len(header)),*(line(r) for r in rows)])


def count(row,base=False):
    p='all_' if base else ''
    n=row[p+'n']
    if not n:
        return '0 cases'
    flag='†' if n<10 else ''
    return f"{int(row[p+'hits']):,}/{int(n):,}{flag}"


def cell(row,base=False):
    p='all_' if base else ''
    if not row[p+'n']:
        return '—'
    m=row[p+'median']
    return f"{count(row,base)} · {m:+.2f}"


def output():
    p,checks=checked_panel()
    samples=load('summary').set_index(['era','h','asset','screen']).sort_index()
    regimes=load('regimes').set_index(['era','h','asset','screen','regime','side']).sort_index()
    pre=load('pre').set_index(['h','asset','screen','field','side']).sort_index()
    first=load('first').set_index(['era','h','screen']).sort_index()
    nr=load('nearest')
    season=load('season').set_index(['era','asset','length']).sort_index()
    c=c32_check()
    jump=100*(p.MOVE.iloc[-1]/p.MOVE.iloc[-2]-1)
    week=100*(p.MOVE.iloc[-1]/p.MOVE.iloc[-6]-1)
    assert round(p.VIX.iloc[-1],2)==15.43 and round(p.VIX.iloc[-63:].min(),2)==14.82
    assert p.VIX.iloc[-63:].idxmin()==pd.Timestamp('2026-12-24')
    assert round(jump,2)==7.2 and round(week,2)==1.89
    assert samples.loc[(ALL,5,'Size','Both1'),'hits']==11
    assert samples.loc[(ALL,5,'Size','Both5'),'hits']==29
    assert season.loc[(ALL,'VIX',3),'hits']==29
    assert not load('upcoming').n.any()

    sections=[]
    def add(s):
        sections.append(s.strip())
    add(f"""# 3. The VIX low came one session before the MOVE jump

**The same-day screens missed Monday.** VIX closed at {p.VIX.iloc[-1]:.2f} on 28 Dec 2026, above the 63-session (29 Sep–28 Dec) closing low of {p.VIX.iloc[-2]:.2f} on 24 Dec. MOVE closed at {p.MOVE.iloc[-1]:.3f}, up {jump:.2f}% from {p.MOVE.iloc[-2]:.2f} on 24 Dec and {week:.2f}% from {p.MOVE.iloc[-6]:.2f} on 18 Dec. The one-session MOVE threshold passed. The five-session threshold failed. Monday fits only the **prior-low** combination below. The latest MOVE is vendor-confirmed with an instrument-name caveat.

## The actual calendar

28 Dec → 31 Dec covers three NYSE sessions. The second leg runs from 31 Dec → 5 Jan 2027 for the fifth close, or 31 Dec → 12 Jan for the tenth. **None of the three combined screens had a prior episode with this exact split** in 36 completed turns. A December pattern survives without conditioning on either index. VIX rose more often in the final three sessions, then the frequency fell back in January. Seasonal story unknown.

Numbers are hits/n and signed median changes. The comparison uses all valid starts of the same length. Year labels use the December start. The 2016–25 column has ten completed turns.""")
    rows=[]
    for length,label in [(3,'29–31 Dec, from 28 Dec close'),(2,'31 Dec close → 5 Jan'),(7,'31 Dec close → 12 Jan')]:
        for k in ('VIX','MOVE','SPX'):
            a=season.loc[ALL,k,length]
            b=season.loc[LATE,k,length]
            rows.append([label,NAMES[k],cell(a),cell(a,True),cell(b),cell(b,True)])
    add(table(['2026–27 equivalent','Measure','1990–25 turns','All starts','2016–25 turns','All starts'],rows))
    add("""[Every annual leg](t03_annual_legs.csv) · [Ordinary controls](t03_season.csv) · [Joint counts on this exact calendar](t03_upcoming.csv) · [Every episode crossing year-end](t03_turns.csv)

On every crossing, the split uses 31 Dec or the final scheduled market close on or before it. The first leg can be zero sessions. The second leg starts at that same close. Each leg has its own measured length and ordinary comparison. A zero-day movement size is undefined. For the first calendar row above, all starts compare to same-year three-session intervals. For January rows, controls require all forward return dates to fall in one year. Historical year-end marks can be earlier than 31 Dec.

## Set-up and coverage before measuring outcomes

The [annual audit](t03_inventory.csv) checks each NYSE year from 1990 to 28 Dec 2026. All 9,315 expected US equity and VIX closes were present. MOVE lacks 17 NYSE dates, each a federal holiday without a Treasury par observation. No year disappears. Those dates and incomplete MOVE histories stay out of the fixed US event grid. There are 8,970 fully classifiable dates after warm-up and gaps.

- **Low** means VIX is at the minimum of 63 consecutive NYSE closes including today. **M1** and **M5** mean MOVE has risen at least 5% from one or five NYSE closes earlier, respectively. **Both1** and **Both5** require Low on the same day. **Prior1** requires Low one NYSE session earlier and M1 today. This separate calendar check reflects the 24/28 Dec sequence.
- Require 64 VIX prices and six MOVE prices today and at each of the ten previous sessions. Take the first date after ten sessions free of the same condition. The rules run separately. They produced 20 Both1 and 46 Both5 starts from 22 and 67 raw flags, respectively. Five starts appear in both lists. Prior1 had 31 starts including 28 Dec. Never sum across rules. The [date list](t03_dates.csv) was frozen and hashed before joining returns.
- All further tables exclude windows crossing 31 Dec, which appear as two legs above. Require uninterrupted observations on the stated calendar, including endpoints. The matched base includes every eligible date with complete outcomes and identical conditioning where applicable. Ordinary windows overlap. Numbers describe this historical sample.
- D0 spans the previous close to the signal close. Every +h starts at the signal close, ending at the hth following session. D0 includes the defining move. US VIX, MOVE, high-yield OAS and the S&P use the NYSE calendar. Foreign markets start at their own close on the signal date and count their next local sessions. Asia D0 was already over by the US close. A local closure on the anchor date leaves that response unknown. USDJPY uses NY 17:00 sessions. No stale close is carried into returns. Five- and ten-session observations are background, **not caused by the event**.
- A dagger † means **THIN** (fewer than ten episodes). The detailed tables give dates and a descriptive chance frequency for these cells. It is a one-sided binomial tail in the observed direction using that cell’s all-date hit rate. The selected direction, dependence across screens and overlapping controls make this a scale illustration only.""")
    add("## How much did each layer change?\n\nEach cell shows hits/n · signed median. The arrow defines a hit. VIX and MOVE are in index points. S&P, Nikkei and KOSPI are simple percentage returns. USDJPY RV is the change in annualised 20-return log-change standard deviation, in volatility points. HY is the change in US high-yield option-adjusted spread. Quiet means realised S&P daily size fell below the era’s ordinary median. Size is 1.2533 times the mean absolute daily log return, in percent. The delayed row starts at +2 and runs to +7 or +12, respectively.")
    rows=[]
    for h in (0,1,2):
        for k in ('VIX','MOVE','SPX'):
            group=samples.loc[ALL,h,k]
            rows.append(['D0' if h==0 else f'+{h}',NAMES[k],*[cell(group.loc[t]) for t in JOINT],
                         cell(group.loc['Low'],True)])
    add(table(['US close','Measure',*[LABELS[t] for t in JOINT],'All dates'],rows))
    for h in (5,10):
        add(f'### Signal close → +{h} sessions, 1990–2026')
        rows=[]
        for k in NAMES:
            group=samples.loc[ALL,h,k]
            rows.append([NAMES[k],*[cell(group.loc[t]) for t in LABELS],cell(group.loc['Low'],True)])
        add(table(['Measure',*LABELS.values(),'All dates'],rows))
    add("""At +5, the one-session divergence leaned towards a VIX rebound. With a five-session MOVE jump, MOVE more often fell back. HY tended to tighten and KOSPI tended to rise in both groups, more consistent with the low-equity-volatility side. The USDJPY volatility comparison changes with the horizon. Nikkei looks more aligned with equities at +10 than at +5. These cross-market links have different start dates and calendars.

The [full table](t03_summary.csv) gives every count, rate and median for the whole sample, 1990–2015 and 2016 onward. [Paths](t03_paths.csv) give dates, including native endpoints. An empty value can mean a split turn, a missing quote or an unfinished horizon.

### Which index gave way first?

A VIX reversal requires the first close strictly above its signal value. A MOVE reversal requires the first close strictly below. The clock stops at +5. Both may reverse by the end, so the terminal frequencies above are not mutually exclusive.""")
    rows=[]
    for tag in JOINT:
        z=first.loc[ALL,5,tag]
        rows.append([LABELS[tag],*[f'{int(z[k])}/{int(z.n)}' for k in ('VIX_first','MOVE_first','tie','neither')]])
    rows.append(['All dates',*[f'{int(z["all_"+k]):,}/{int(z.all_n):,}' for k in ('VIX_first','MOVE_first','tie','neither')]])
    add(table(['Signal close → +5','VIX first','MOVE first','Same close','Neither'],rows))
    add(f"""[First reversal at +5 and +10](t03_first.csv) · [Terminal joint states](t03_joint.csv)

### When VIX and MOVE diverged over the following week

Condition on **opposite subsequent signs** from the signal close to each market’s fifth local close, excluding year turns, missing paths and zero changes. Count how often each measure moved in the direction associated with MOVE. Higher USDJPY realised volatility or a wider HY spread goes with higher volatility. Lower Nikkei or KOSPI goes with higher volatility. Each other observation therefore aligns with VIX under that convention. The divergence is known only at the end. This is background, **not caused by the event**.

| Moved with MOVE at +5 | Low + 1d jump | Low + 5d jump | Prior low + 1d jump | All opposite-sign windows |
| --- | ---: | ---: | ---: | ---: |
| USDJPY 20-session realised volatility | 4/6† | 12/16 | 7/11 | 1,218/2,389 |
| US HY spread | 2/6† | 8/16 | 6/10 | 943/2,543 |
| Nikkei 225 | 2/6† | 5/15 | 4/11 | 991/2,454 |
| KOSPI | 2/6† | 5/14 | 3/9† | 964/2,327 |

† **THIN.** In the five-day jump group, the 12/16 USDJPY volatility result became 3/3 from 2016 vs 397/738 ordinarily. The dates were 5 Oct 2017, 17 Mar 2021 and 11 Dec 2025. Three of three at that rate has a 15.6% chance assuming independent draws. At +10 the full count was 13/20 vs 1,177/2,255. [All horizons, dates and thin-cell chance figures](t03_links.csv) · [Local and US endpoints](t03_link_dates.csv) · [Calculation](code/t03_links.py).

### C32 and the 2016–26 comparison

[C32](https://github.com/mayank201181/Claudemacrotrades/tree/{C32}/research/c32) asked about MOVE in its top tenth and VIX in its bottom quarter relative to the preceding 252 observations. Its [episode ledger](https://github.com/mayank201181/Claudemacrotrades/blob/{C32}/research/c32/thin.csv) confirms 13/15 below its ordinary median, about 50% by construction on {int(c.normal_n):,} eligible dates. Median five-session daily size was {c['median']:.2f}% vs {c.normal:.2f}%. It allowed one business day for availability and entered at the next eligible close.

**The 13/15 frequency does not carry over.** In this scan the VIX low alone already selected quiet periods. The same-day combinations had smaller quiet shares than Low alone in both the full sample and since 2016. A two-NYSE-close delay approximates C32’s clock while keeping these new triggers. It changes the one-session combination materially.""")
    rows=[]
    for tag in LABELS:
        row=[LABELS[tag]]
        for era in [ALL,LATE]:
            for k in ('Size','Delayed'):
                a=samples.loc[era,5,k,tag]
                row.append(count(a))
        rows.append(row)
    rows.append(['All dates',*[count(samples.loc[era,5,k,'Low'],True) for era in [ALL,LATE] for k in ('Size','Delayed')]])
    add(table(['Quiet share','1990–26, t → +5','+2 → +7','2016–26, t → +5','+2 → +7'],rows))
    thin=samples.loc[LATE,5,'Delayed','Both1']
    add(f"""**THIN.** The five delayed one-session cases were {thin.dates.replace(' ', ', ')}. Zero of five were below the delayed ordinary median versus {count(thin,True)} across all eligible dates. The descriptive chance of zero is {thin.chance_pct:.1f}% under independent draws at that base. The small set and sensitivity to the starting close rule out a strong conclusion.

### Does a regime help?

For a fixed outcome definition, each cell shows the count below the **same era-wide ordinary size threshold** over t → +5 and the count on all dates in that regime. Conditions use the signal close. Means include the signal observation. The front end is the Treasury par curve. Short weeks have fewer than five NYSE sessions Monday to Friday, including exceptional closures. Both sides of every split are in [the regime table](t03_regimes.csv), which also recalculates the threshold and ordinary comparison within each regime.""")
    names={'SPX50':'S&P > 50d','DXY50':'DXY > 50d','UST10_50':'10y > 50d','10y_minus_2y':'2s10s positive',
           '10y_minus_5pct':'10y > 5%','short_week':'Short week'}
    rows=[]
    for era in (ALL,LATE):
        for reg,label in names.items():
            row=[era,label]
            for tag in JOINT:
                q=regimes.loc[era,5,'Size',tag,reg,'positive']
                flag='†' if 0<q.n<10 else ''
                row.append(f'{int(q.fixed_hits)}/{int(q.n)}{flag}' if q.n else '—')
            rows.append(row+[f'{int(q.fixed_base_hits):,}/{int(q.all_n):,}'])
    add(table(['Era','At t',*[LABELS[t] for t in JOINT],'Matched dates'],rows))
    add("""On 28 Dec all six conditions above held. The 10y closed at 5.04%, 19 bp above the two-year. There were zero same-day joint starts above 5% with complete five-session non-turn outcomes after 2015, and only one prior-low case. The indicators cannot establish that this combination helped. The short-week split is similarly sparse. Individual regime rows are separate filters, never a pooled conditional probability.

## Pre-event comparison

Use the last close available at the preceding NYSE session, 24 Dec for Monday’s setup. The five-session VIX return from 17 to 24 Dec was −27.28%. The table below splits the subsequent VIX rise from t to +5 by the preceding close’s state. Controls are from that same side of the split.""")
    rows=[]
    for field,label in [('w5','5d change'),('w21','21d change'),('ma50','Distance to 50d'),('ma200','Distance to 200d'),
                        ('y5','US 2y, 5d change'),('y21','US 2y, 21d change'),('rv','RV ratio minus one'),
                        ('pos','VIX leveraged net'),('pctile','VIX net percentile minus 50')]:
        for which,sign in [('above','> 0'),('at_or_below','≤ 0')]:
            g=[pre.loc[5,'VIX',t,field,which] for t in JOINT]
            rows.append([label,sign,*[count(z) for z in g],count(g[0],True)])
    add(table(['Pre-close field','Side',*[LABELS[t] for t in JOINT],'Matched dates'],rows))
    add("""[All assets, +5 and +10, including medians](t03_pre.csv) · [24 Dec state](t03_target.csv)

The shared [C12 implementation](code/common.py) uses 5/21-close price changes, 50/200-close arithmetic means, 5/21-observation changes in Treasury two-year yield, and 20-return realised volatility relative to the preceding 252 estimates’ median. The CFTC TFF futures-only leveraged net and its three-year percentile use the available publication date, with at least 52 reports for percentiles. Contracts are VIX 1170E1, consolidated S&P 13874+, yen 097741 and JPY Nikkei 240743. The USDJPY row conditions on spot in the displayed quote and net long yen, and tests the change in spot volatility. The remaining markets have no direct matching TFF contract here. Asian states lag US information by a calendar day. Missing prices exclude affected features, including long KOSPI histories. MOVE pre-states use native sessions excluding verified Treasury holidays. MOVE signals and reactions retain the fixed NYSE grid.

### Five closest prior-low sequences

Ranked on VIX pre-state only. The closest date is still distant from the target. Changes run from t to +5 and t to +10 NYSE closes. Values show VIX points, MOVE points and S&P percent in that order.""")
    rows=[]
    for r in nr[(nr.asset=='VIX')&(nr.screen=='Prior1')].itertuples():
        rows.append([r.date,f'{r.distance:.2f}',r.to_5,f'{r.VIX_5:+.2f} / {r.MOVE_5:+.2f} / {r.SPX_5:+.2f}',
                     r.to_10,f'{r.VIX_10:+.2f} / {r.MOVE_10:+.2f} / {r.SPX_10:+.2f}'])
    add(table(['t','Distance','End +5','VIX / MOVE / S&P','End +10','VIX / MOVE / S&P'],rows))
    add(f"""[All 105 neighbours](t03_nearest.csv) give five per asset for each joint screen. Use equal weights on run-up, trend, rates, positioning where available and volatility. Standardise within each eligible historical set and count one squared unit for a missing candidate field. Require at least three shared blocks and completed non-turn outcomes at both horizons. No response enters the ranking.

## Data receipts and limits

[URL, fetch time and hash](t03_sources.csv) · [Shared inputs](common_sources.csv) · [Every series and 22–28 Dec checks](t03_availability.csv)

- Yahoo exchange-local daily closes for VIX, S&P 500, DXY, Nikkei and KOSPI, through 28 Dec. The latest Nikkei blank was filled from the official 28 Dec Nikkei daily table. The KRX archive supplied the missing KOSPI close of 8,394.65 on 29 Jun 2026. An empty 17 Jul 2026 index file and Korean statutory calendar both confirm Constitution Day. This is a closure on the local grid. No VIX or MOVE event date changed. The 28 Dec KOSPI blank was filled from the vendor’s dated 20:05:40 Seoul regular-market quote on 28 Dec. The Nikkei traded on 25 Dec. DXY, VIX and US equities did not. Weekend dates were closed.
- MOVE uses the Global Macro Pulse named workbook through 13 Mar 2026 and Yahoo ^MOVE after that. Yahoo’s short name incorrectly or ambiguously refers to iBoxx. Cross-checks against C32’s named archives support the series identity. {'. '.join(checks)}. The 28 Dec mark still lacks independent ICE confirmation.
- HY uses two dated archives of FRED BAMLH0A0HYM2 with an overlap check. It ends 24 Dec. **28 Dec is unknown**. US 2y and 10y use Treasury par yields and Federal Reserve H.15, through 28 Dec. TFF last observation was 21 Dec, released 23 Dec.
- USDJPY ends 28 Dec. Use the last available print in the 16:00–17:00 NY hour in the C12 1999–2004 minute history, OANDA 17:00 NY bars by end date from 2005 through Sep 2026 and Yahoo 16:00 NY hourly bars for the final quarter. No Yahoo FX daily labels. Weekends, Christmas and 1 Jan are excluded. Other missing weekdays remain holes.
- These are present-vintage price dates. HY publication can lag the labelled close, and Asian trading precedes the US signal. The 1990 start, missing indicators, separate calendars and the ten-session reset rule can all remove comparisons. [Data and screen](code/t03_sources.py) → [calculations](code/t03_scan.py) → [report](code/t03_report.py). Run shared inputs first and retain the pinned C32 commit locally. [Independent recount](code/t03_check.py) checks the inventory, both clocks, year turns and links.

### Sources wanted

Direct FRED HY series and the 7 Dec MOVE snapshot returned HTTP 503. The Cboe daily VIX file returned HTTP 307 and was not followed. The 28 Dec public MOVE cross-check had no observations. An independent ICE close and the 28 Dec HY print remain unverified.""")
    (BASE/'t03.md').write_text('\n\n'.join(sections)+'\n')
    draw()



def integrate():
    """Concise stand-alone fragments for the consolidated report."""
    a=load('summary').set_index(['era','h','asset','screen']).sort_index()
    rows=[]
    for tag in ('Low','Both1','Both5','Prior1'):
        rows.append([LABELS[tag],
                     *[count(a.loc[ALL,5,k,tag]) for k in ('VIX','MOVE','Size')],
                     count(a.loc[LATE,5,'Size',tag])])
    rows.append(['All starts',*[count(a.loc[ALL,5,k,'Low'],True) for k in ('VIX','MOVE','Size')],
                 count(a.loc[LATE,5,'Size','Low'],True)])
    tab=table(['Signal close → +5','VIX ↑','MOVE ↓','Quiet S&P','Quiet since 2016'],rows)
    section=f"""## 3. The VIX low came on 24 Dec, one close before MOVE jumped

**Neither same-day condition fired on 28 Dec.** VIX closed at 15.43, above its 63-close low of 14.82. MOVE rose 7.20% from 82.73 on 24 Dec to 88.69, only 1.89% above 18 Dec. Yahoo’s MOVE name conflicts with the ticker. Named historical checks agree closely, but the latest ICE mark is unconfirmed.

{tab}

A jump is ≥5% in MOVE. Quiet means S&P daily move size below the period’s ordinary median over the next five US closes, excluding year turns. † THIN. C32’s 13/15 vs ~50% ordinarily weakens under both new rules. When VIX was already down or flat over the five sessions **before** the signal, it rebounded by +5 in 12/17 one-day and 22/37 five-day cases vs 2,385/4,624.

**28 → 31 Dec → 5 or 12 Jan.** No earlier combination matched the exact three-session run to year-end. Across 36 turns, VIX rose 29 times into the final close vs 47.3% ordinarily, then 16 times over two January sessions vs 47.1% and 14 over seven vs 47.2%. Seasonal story unknown.

[5/10-session results, regimes, pre-event splits, nearest five, data and gaps](t03.md)

![S&P move size by volatility condition, signal close through the fifth US close](charts/t03_volatility.png)"""
    (WORK/'section.md').write_text(section+'\n')
    (WORK/'bullet.md').write_text(
        '- **VIX rose in the last three US sessions in 29/36 years** vs 47.3% ordinarily, then just 16/36 over the first two January sessions vs 47.1%. No past VIX/MOVE episode matched this exact turn. [3](t03.md)\n')
    (WORK/'candidate.md').write_text(
        """### VIX in the final three US sessions

Freeze a calendar-only test. For each year let E be the last scheduled NYSE close on or before 31 Dec. Count VIX(E) > VIX(E−3) against all complete three-session same-year changes, with ties counted as failures and no replacement for a missing mark. Report the median point change alongside. Keep E → E+2 and E → E+7 separate. Use the official Cboe close and an independent calendar. No MOVE condition. The scan found 29/36 rises vs 4,190/8,859 ordinarily. The December anchor was chosen by today’s calendar and the seasonal mechanism is unknown.
""")
    (WORK/'digest.json').write_text(json.dumps(dict(topic=3,
        headline='VIX rose in 29 of 36 final three-session runs to year-end. The 28 Dec MOVE jump came one close after the VIX low.',
        n=36,base_rate='4,190/8,859 (47.3%) positive over comparable three-session VIX windows',
        caveat='No prior combined episode matched this exact turn. The 28 Dec Yahoo MOVE quote lacks independent ICE confirmation.',
        assets=['VIX','MOVE','S&P 500','USDJPY','US HY OAS','Nikkei 225','KOSPI','DXY','US 2y','US 10y'],
        as_of=CUT,
        why_rejected='C32 had 13/15 quiet S&P periods. At a 63-session VIX low, MOVE up at least 5% in one or five sessions gave 11/20 or 29/45 quiet next weeks, versus 93/138 for the VIX low alone and 4,392/8,785 overall.'),
        indent=2,ensure_ascii=False)+'\n')
    items=[
        ('28 Dec VIX/MOVE and prior close','partial','VIX 15.43 after 14.82. MOVE 88.688 after 82.73 from Yahoo, with a conflicting instrument name. Historical overlaps support identity. Independent latest ICE quote unavailable.'),
        ('Eligible dates, missing stretches, one observation per episode','done','1990–2026 NYSE audit before outcomes. Ten clear sessions per rule. [Inventory](t03_inventory.csv) and [dates](t03_dates.csv).'),
        ('Separate 1d and 5d MOVE jumps with 63-close VIX low','done','20 and 46 starts. Prior-session VIX low reported separately.'),
        ('VIX, MOVE and S&P at D0, +1, +2, +5 and +10','done','[Summary](t03_summary.csv) and [dates and paths](t03_paths.csv) in index points or equity returns.'),
        ('Which volatility index reverses','done','[First to reverse](t03_first.csv) and [terminal combinations](t03_joint.csv).'),
        ('USDJPY realised volatility','done','20-return annualised RV, NY 17:00 from 1999, all gaps retained.'),
        ('US high-yield spread','partial','Historical response from 1996. 28 Dec unknown. Two FRED archives end 24 Dec.'),
        ('Nikkei and KOSPI reactions','done','Native +5 and +10 closes. Asia D0 precedes the US signal. No interpolated anchor.'),
        ('S&P, DXY, US 10y vs 50-day means','done','Each side in [regimes](t03_regimes.csv), with same-state controls.'),
        ('2s10s and 10y above/below 5%','done','Sign of 10y less 2y and threshold of 5%. Zero late simultaneous cases above 5% for quiet +5.'),
        ('Holiday weeks and year-turn legs','done','Short NYSE weeks apart. [Turns](t03_turns.csv) and [three-session calendar](t03_season.csv). Seasonal story unknown.'),
        ('Layer comparison and post-2015 counts','done','Full, 1990–2015 and 2016 onward, with layer-specific bases.'),
        ('C32 13/15 comparison','done','Recounted C32 ledger. Same size statistic at t → +5 and approximate publication delay +2 → +7.'),
        ('Pre-event week/month, 50/200, US 2y, RV, available leveraged nets','done','[Full splits](t03_pre.csv) through preceding close, including both sides and split counts.'),
        ('Nearest five','done','[Five for each of seven assets and three joint rules](t03_nearest.csv), with dated +5/+10 changes.'),
        ('Ordinary rates, sizes and small samples','done','All-date controls and THIN dates with descriptive chance tails in detail tables.'),
        ('22–28 Dec gaps, dates, FX dating','done','[Availability](t03_availability.csv). Nikkei and KOSPI filled with dated marks. HY gap retained. No Yahoo FX daily bars.'),
        ('Chart','done','[S&P movement](charts/t03_volatility.png), signal close to fifth close, year turns separate.')]
    (WORK/'coverage.md').write_text(''.join(f'| 3 | {a} | {b} | {c} |\n' for a,b,c in items))


if __name__=='__main__':
    output()
    integrate()
