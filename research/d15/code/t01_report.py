"""Print the D15 jobs note and independent, reproducible comparisons."""
import pandas as pd

from t01_inputs import D, WORK
from t01_scan import GROUPS, WINDOWS, SYMBOLS, USD
from t01_chart import draw


def same_grid():
    raw=pd.read_csv(D/'t01_paths.csv',parse_dates=['date'])
    out=[]
    for asset,q in raw.groupby('asset'):
        for direction,sign in [('down',-1),('up',1)]:
            for sample,keep in [('H1',q.h1*sign>0),('H1 and C0',(q.h1*sign>0)&(q.total0*sign>0))]:
                for n in [0,1,2]:
                    target='total'+str(n)
                    row=dict(asset=asset,initial=direction,filter=sample,window=WINDOWS[target])
                    for group in GROUPS:
                        match=keep if group=='all' else keep&q.group.eq(group)
                        v=q.loc[match,target].dropna()
                        row[group+'_n']=len(v)
                        row[group+'_back_to_P_or_through']=(v*sign<=0).sum()
                    out.append(row)
    f=pd.DataFrame(out)
    f.to_csv(D/'t01_recovery.csv',index=False)
    return f


def values(r,g):
    n=int(r[g+'_n'])
    if not n:
        return '—'
    v=r[g+'_median_bp']
    return f"{int(r[g+'_up'])}/{n} {v:+.1f}".replace('-','−')


def cells(r):
    return ' | '.join(values(r,k) for k in GROUPS)


def report():
    draw()
    rec=same_grid()
    table=pd.read_csv(D/'t01_splits.csv')
    dr=pd.read_csv(D/'t01_drift.csv')
    path=pd.read_csv(D/'t01_paths.csv',parse_dates=['date'])
    near=pd.read_csv(D/'t01_nearest.csv',parse_dates=['date'])
    rep=rec[(rec.asset==USD)&(rec.initial=='down')&(rec['filter']=='H1')]
    assert rep.miss_back_to_P_or_through.tolist()==[9,13,14]
    assert rep.ordinary_back_to_P_or_through.tolist()==[9,12,19]
    assert rep.all_back_to_P_or_through.tolist()==[21,29,38]
    j=path[path.asset.eq(USD)]
    cuts=j[j.group.eq('miss')&j.fed.eq('cut')]
    assert len(cuts)==5 and (cuts.to_c>0).all()
    def get(w,dim='sample',level='full',a=USD):
        match=table.loc[table.asset.eq(a)&table.leg.eq(w)&table.split.eq(dim)&table.level.eq(level)]
        assert len(match)==1,(w,dim,level,a)
        return match.iloc[0]
    def row(title,w,dim='sample',level='full',a=USD):
        return '| '+title+' | '+cells(get(w,dim,level,a))+' |'
    def header(what):
        return ['| '+what+' | Miss ≥50k | Beat ≥50k | Ordinary | All |','|---|---:|---:|---:|---:|']
    base=['to_c','c1','day2','c2']
    text=['# 1. US payrolls and the first New York close',
          '',
          '**The USDJPY distinction is between a partial bounce and a full recovery.** After a miss of at least 50k and an initial fall, USDJPY rose from 09:30 to 17:00 on 26/43 releases. It recovered the full loss by that close only 9/43 times. All first-hour falls give 49/107 and 21/107 respectively, ordinary prints 17/48 and 9/48.',
          '',
          'Friday 8 January 2027 at 21:30 Singapore is the next scheduled print in the [26 December calendar](https://github.com/mayank201181/Claudemacrotrades/blob/7347b50e9ea982b251341c058608c93cbc1b2d0a/us_surveys/us_calendar_tradingview_20261226.csv). The setup uses the 28 December close. The release and the intervening price path are unknown.',
          '',
          '## Reading the tables',
          '',
          '- **P** is the last completed quote immediately before the 08:30 New York release, **H** the 09:30 endpoint, **C0** that day’s close, **C1** and **C2** the next and second following scheduled closes. C1 is the second close including release day. The separate C1→C2 row isolates day two.',
          '- Closes are 17:00 New York for FX, 13:30 for gold and 15:00 for TU and TY, with earlier session ends or daily proxies flagged [per observation](t01_paths.csv). Results are in direct quote or futures **price** direction.',
          '- **Up count / valid n, then median signed price bp** (10,000 × simple return). Flat observations remain in n. A 50k miss or beat is inclusive. Ordinary means an absolute surprise below 50k. All includes every eligible release in that row. Every subset with 1–9 observations is THIN.',
          '- [All split cells](t01_splits.csv) add the down count and median absolute price move for each window, with ordinary and all-payroll benchmarks under the identical filter. Missing data do not enter either side. The release roster never changes.',
          '',
          '## USDJPY when the first hour fell', ''] + header('Window, New York')
    for leg,label in [('h1','P→H, first hour'),('to_c','H→C0, same day'),('c1','C0→C1, one session'),
                      ('day2','C1→C2, day two'),('c2','C0→C2, two sessions'),
                      ('after1','H→C1, next close'),('after2','H→C2, second following close')]:
        text.append(row(label,leg,'h1_dir','down'))
    text+=['','### Recovery to at least P after the first-hour decline','',
           'Close at or above P, including exact ties. Each checkpoint stands alone. A prior touch does not count. The second block restricts to losses still outstanding at C0.', '']
    text+=header('Check from P')
    for filt in ['H1','H1 and C0']:
        z=rec[(rec.asset==USD)&(rec.initial=='down')&(rec['filter']==filt)]
        for i,(_,r) in enumerate(z.iterrows()):
            if filt=='H1 and C0' and i==0:
                continue
            title=['P→C0, release day','P→C1, next close','P→C2, second following close'][i]
            text.append('| '+title+(' (still down at C0)' if filt!='H1' else '')+' | '+
                        ' | '.join(f"{r[g+'_back_to_P_or_through']}/{r[g+'_n']}" for g in GROUPS)+' |')
    text+=['','[Recovery counts for all five markets](t01_recovery.csv) include both initial signs and the subset still in the same direction at C0.','',
           '## Was the bounce just the 2021–24 dollar drift?','',
           'The **same-day** difference survives removing 2021–24. For first-hour falls on Fridays outside those years, 21/32 misses bounced before 17:00, versus 14/38 ordinary, 39/79 all payrolls and 148/294 non-payroll Fridays. After the close the miss frequency converged with the controls. In 2021–24 the C0→C1 median after a miss was +14.3 bp, against +17.5 on ordinary releases, −1.4 for all payrolls and +14.5 on other Fridays. Only nine misses had a first-hour decline then. That overlapping median is consistent with a drift explanation for the overnight leg.',
           '',
           'Fridays only, USDJPY lower at H than at P. Same clock on non-payroll Fridays. Each cell shows up count / n, then median signed price bp.',
           '',
           '| Period • window | Miss | Beat | Ordinary | All payrolls | Other Fridays |',
           '|---|---:|---:|---:|---:|---:|']
    for era in ['2021–24','without 2021–24','2007–26']:
        for leg,label in [('to_c','H→C0'),('c1','C0→C1'),('c2','C0→C2')]:
            z=dr[(dr.condition=='H1 down')&(dr.calendar=='Fridays only')&(dr.era==era)&(dr.leg==leg)].iloc[0]
            text.append('| '+era+' • '+label+' | '+cells(z)+' | '+values(z,'other_dates')+' |')
    text+=['','[Drift checks](t01_drift.csv) also cover all weekdays, unconditional observations and H1 falls of at least 25 bp. Controls run from January 2007 through the last release, 4 December 2026. A control whose C0→C2 crosses year-end is excluded in full. The Friday control changes the distribution of starting shocks. Payroll releases cluster early in a month and other Fridays can contain material news.','',
           '## Five markets, all releases','',
           'No first-hour direction filter. P→H spans 60 minutes. H→C0 covers the remainder of the release session. Day 1 and day 2 are distinct from their cumulative return.','']+header('Asset • window')
    for a in SYMBOLS:
        for leg,label in [('h1','P→H'),('to_c','H→C0'),('c1','C0→C1'),('day2','C1→C2'),('c2','C0→C2'),('daily','prior close→C0')]:
            text.append(row(a+' • '+label,leg,a=a))
    text+=['','### Gold check','',
           'Gold rose from C0 to C2 after 37/50 misses, against 49/103 ordinary and 122/216 all releases. Since 2019 the corresponding counts are 17/20, 13/28 and 49/86. The spot clock is inferred and some holidays and early sessions are missing. The comparison below uses a second gold series on the same session grid. A daily contract roll can distort that series.',
           '',
           '| C0→C2 over two sessions | Miss | Beat | Ordinary | All |','|---|---:|---:|---:|---:|']
    gold=pd.read_csv(D/'t01_gold_check.csv')
    for label,key,restrict in [('Yahoo GC daily','gc_daily_c2',False),('Spot only, shared dates','c2',True),
                               ('Yahoo GC daily, shared dates','gc_daily_c2',True)]:
        b=gold[gold.spot_only].dropna(subset=['c2','gc_daily_c2']) if restrict else gold
        cells2=[]
        for k in GROUPS:
            q=b if k=='all' else b[b.group.eq(k)]
            v=q[key].dropna()
            cells2.append(f'{(v>0).sum()}/{len(v)} {v.median():+.1f}')
        text.append('| '+label+' | '+' | '.join(cells2)+' |')
    m=gold[gold.spot_only].dropna(subset=['c2','gc_daily_c2'])
    assert len(m)==184 and (m.c2*m.gc_daily_c2>0).sum()==182
    text+=['','[Separate spot and GC tapes](t01_gold_check.csv) agreed on direction in 44/44 common misses and 182/184 common payrolls. That comparison checks the close-to-close sign only. The number of independent payroll dates does not increase.','',
           '#### Independent clock checks','',
           'On non-payroll dates the median monthly correlation of XAU and EURUSD five-minute moves from 08:30 to 13:30 New York is 0.415 across 239 months, based on 267,788 common intervals. Shifting gold one hour in either direction gives −0.001. On 3,818 consecutive non-payroll sessions with all clock alternatives observed, the median monthly median absolute log-return difference from daily GC was 2.22 price bp at 13:30, versus 16.53 at 12:30 and 14.61 at 14:30. These checks support the chosen hour. They cannot certify the source clock on every date. [Month by month](t01_gold_clock.csv) · [Code](code/t01_gold_clock.py).','',
           'The break-time audit corrected two follow-ups on the same roster, 6 May 2011 and 4 April 2025, both beats. It did not change any hit count above. A separate all-spot reading also admits the uncertain 2012–13 clock. From P to H gold rose after 41/52 misses (+26.7 bp median) versus 60/109 ordinary (+4.6) and 129/228 all (+7.3). From C0 to C2 it rose after 35/48 misses (+31.1) versus 49/102 ordinary (−4.8) and 120/213 all (+14.3). [Complete XAU paths](t01_gold_sensitivity.csv) · [Ordinary, beat and miss comparisons](t01_gold_alternate.csv).','',
           '## USDJPY splits','',
           'From H at 09:30 to C0 at 17:00 New York on the release date. All releases enter unless a row specifies an H1 fall. Cells show up count / n and median price bp. The two surprise components use the direction of the payroll surprise, with a higher unemployment rate interpreted as weaker. The price and volatility filters use only previous closes.','']+header('Filter • H→C0')
    for key,labels in [('jobless_sign',['same','opposite','tie']),('pay_sign',['same','opposite','tie']),
                       ('bundle',['both same','both opposite','mixed or tie']),('weekday',['Fri','other']),
                       ('jp',['near','away']),('fed',['hike','hold','cut']),('yen200',['high','low','unknown']),
                       ('h1_size',['≤−50','(−50,−25]','(−25,0]','(0,25]','(25,50]','>50'])]:
        name={'jobless_sign':'Unemployment','pay_sign':'Hourly pay','bundle':'Both','jp':'Japan holiday',
              'weekday':'Weekday','fed':'Last scheduled Fed move','yen200':'USDJPY vs 200d',
              'h1_size':'P→H price bp'}[key]
        for level in labels:
            text.append(row(name+' • '+level,'to_c',key,level))
    for key,label in [('w5','5-session change'),('w21','21-session change'),('ma50','50d mean'),
                      ('ma200','200d mean'),('rv','20d RV vs trailing median'),('y5','US 2y 5-day move'),
                      ('y21','US 2y 21-day move'),('pos','CFTC yen net'),('pctile','CFTC yen percentile')]:
        for level in ['high','low']:
            text.append(row('H1 down • '+label+' '+level,'to_c','H1 down by '+key,level))
    text+=['','**THIN.** Following a scheduled Fed cut, all five ≥50k misses saw USDJPY rise from H to C0, versus 4/13 ordinary and 10/24 all releases in that regime. Dates were '+', '.join(cuts.date.dt.strftime('%Y-%m-%d'))+'. At 10/24 odds a five-for-five run has probability '+f'{100*(10/24)**5:.1f}%'+' under independent draws. Four observations are from 2008. The repeated regime and the many splits make that simple illustration optimistic. One of the five had already risen in the first hour.','',
           '## Nearest setups at the 28 December close','',
           'C12 distance uses only pre-release state. The list restricts eligibility to available C0→C1 and C0→C2 outcomes. The prospective scenario is unknown. For each scenario below P→H is the first hour and C0 is 17:00 New York. Returns are price bp.','',
           '| Scenario | Date | Distance | P→H | H→C0 | C0→C1 | C0→C2 |','|---|---|---:|---:|---:|---:|---:|']
    for r in near[near.asset.eq(USD)&near.scenario.isin(['all','miss'])].itertuples():
        text.append(f'| {r.scenario} | {r.date:%Y-%m-%d} | {r.distance:.2f} | {r.h1:+.1f} | {r.to_c:+.1f} | {r.c1:+.1f} | {r.c2:+.1f} |')
    text+=['','[Five nearest for each asset](t01_nearest.csv) show all, misses, beats and ordinary separately, with the state fields and dated paths. [28 December targets](t01_targets.csv) use information available at the relevant close. The data required to describe the true 7 January state do not exist yet.','',
           '## Sources, gaps and definitions','',
           METHODS.strip()]
    (D/'t01_payrolls.md').write_text('\n'.join(text)+'\n')

METHODS = """
- **Roster before prices.** [Calendar code](code/t01_calendar.py) searches all USD rows in [ForexFactoryScraper](https://raw.githubusercontent.com/amedrycki/ForexFactoryScraper/708acbcf48840e70d9c904a1a1d547463a79133a/forex_factory_history.csv) for Non-Farm Employment Change, Unemployment Rate and Average Hourly Earnings m/m. Each of the 239 release stamps has all three actuals and forecasts at 08:30 New York from 5 January 2007 to 4 December 2026. One of 240 release months lacks a print, October 2025. The only gaps over 38 days end 22 October 2013 and 20 November 2025. The September 2025 reference month appeared on the latter date and the October reference month has no standalone print. The [first-release ledger](https://github.com/mayank201181/Claudemacrotrades/blob/7c2d526b037382f7bd6031206dfe3449eb6b4f6c/research/c21/tables/payroll_vintages.csv) agrees on those 239 dates. No revision gets another event. Payroll surprises split into 56 misses, 69 beats and 114 ordinary. No event was added after loading returns.
- **Survey uncertainty.** [Events](t01_events.csv) use first release less archived Forex Factory forecast in thousands for payrolls and percentage points for unemployment and pay. The historical forecast is the requested proxy. Its poll composition and whether it is a timestamped median are unverified. The period’s previous observation never substitutes for a forecast. The C21 ALFRED ledger verifies all 239 payroll actuals and Philadelphia first vintages agree where available (237). On 8 May 2020 the archived jobs actual is −20,537k and the first vintage −20,500k. Use the latter against −22,000k, unchanged classification. The TradingView calendar has revisions and small survey differences in the 2026 overlap. For example, on 4 December 2026 it gives +90k expected versus +92k in Forex Factory. Each z is that series’ surprise divided by the expanding sample SD of strictly earlier surprises, minimum 12. Warm-up retains the absolute classifications. Crisis prints inflate subsequent SDs.
- **Replication.** [C33](https://github.com/mayank201181/Claudemacrotrades/tree/b10de2c4b4a95db5ecc7ab7349a35f8b288a5fba/research/c33) has 56 weak payroll dates. Its matched sample excludes 3 April 2020, when the comparison hour is missing. All 56 observed hour signs agree with C33. The paired count is 43 falls in 55 versus 43 in 56 with the extra observed rise. Across the 239 releases USDJPY fell in 107 first hours, including 48/114 ordinary. The release horizon ends at C2.
- **FX.** [Receipts and hashes](t01_sources.csv) identify pinned OANDA USDJPY and EURUSD minute and daily archives. The minute bars carry UTC start timestamps. Require observed endpoints with at least 45 of the intervening 60 minute closes. Daily marks start at 17:00 New York and are assigned to the following local date. Remove weekends, 1 January and 25 December. Retain missing expected closes on 26 December 2016, 2 January 2017 and 26 December 2022. OANDA minute data end 11 December 2026 in both pairs. Last complete daily marks are 11 December for USDJPY and 10 December for EURUSD. The tail uses only the Yahoo 16:00–17:00 New York bar on the local end date. No Yahoo daily FX labels enter. The 95th percentile of absolute proportional differences on more than 100 overlap dates is under 0.2% in each pair.
- **Notes.** TU and TY are 2y and 10y CBOT futures prices. [C33’s five-minute source](https://github.com/nl2992/MATH5360_Final_Project/tree/51afcb113e2139577df1b1408463231b2e1e0eaf/data) ends 10 April 2026. Chicago end stamps 07:30 and 08:30 give P and H. Require the full twelve bars. The standard final mark is 14:00 Chicago, with earlier session ends respected. Yahoo ZT and ZN five-minute bars resume the precise release clock in November. The six May–October releases lack exact 08:30 intervals and retain prior-close to same-close moves, using the hourly 15:00 New York endpoint when available. No hourly bar straddling the announcement enters the first hour. Continuous prices can include contract switches and vendor differences.
- **Gold.** The [spot archive](https://github.com/parshant65-lang/Gold-XAUUSD-1m-2020-2025-Historical-Data/tree/b2cfdc571ffac9eff9f2132ea6946da559d29af2) and three earlier volumes in the receipts run through 10 November 2026. Labels say UTC but Friday terminal clocks and release activity shift by whole hours. The [file clock](code/t01_marks.py) reads Berlin wall time through 6 May 2011, then Helsinki. On 9 May the raw terminal minute moved from 22:59 to 23:54. In spring 2025, UTC files open at 00:00 and break at 21:00. They cover 24–31 March, 7–30 April, 20 and 26–27 May and from 16 June onward. The intervening files keep the Helsinki clock. Clock confidence is lower in the early volumes. For 2012–13 the release-hour activity was ambiguous, so use GC daily only. The December 2026 payroll uses GC five-minute bars. XAU and GC quotes never form opposite ends of a return. Good Fridays without a metal session have no dated close. An unknown interim quote voids the two-session path. The C0→C2 GC check also requires all three dated quotes.
- **Sessions and latest audit.** [Check by date](t01_audit.csv) covers 22–28 December 2026. Both FX and the three derivatives have usable closes on 22, 23, 24 and 28 December, with Christmas and the weekend closed. Yahoo futures daily bars ended 24 December. The dated 28 December cells were blank. The close-window five-minute bars at 13:30 New York for GC and 15:00 for ZT and ZN fill them. The evening live quote was excluded. These are intraday close proxies. CME calendars in pandas_market_calendars govern derivative event paths, with dated daily observations added. A missing scheduled mark remains unknown. Year-end pre-event return windows are [split at 31 December or the last scheduled close](t01_year_turn.csv). No post-payroll path crosses 31 December.
- **State.** [C12](https://github.com/mayank201181/Claudemacrotrades/blob/ba4d863e9534369c48c5da76053eee7df9c95d18/research/c12/definitions.md) adapted in [common.py](code/common.py), in direct quote orientation. The pre close strictly precedes the event. Derivative state uses Yahoo GC, ZT and ZN daily proxies on US equity sessions to avoid treating partial holiday trading as a full settlement. Thus the pre-state can differ from a same-day intraday result. High means positive 5- or 21-close price change, above the 50- or 200-close arithmetic mean, a positive 5- or 21-print US two-year yield change, or 20-return log volatility above the preceding 252-value median. Low includes equality. Unknown is separate. For early closes the rates and CFTC inputs are lagged one calendar day for caution. US two-year yields end 28 December. CFTC TFF futures-only leveraged money uses the report public at pre, ending 21 December, released 23 December. High means net long or above the trailing three-year 50th percentile. The yen contract is in yen direction. The other contracts are EUR, 2y and 10y. There is no corresponding gold TFF category. TFF values before their first availability stay blank. C12 distance averages standardized squared differences within state blocks and then across blocks, penalizing absent candidate fields and requiring at least three overlapping blocks. It never uses the return to rank.
- **Other splits.** Same means lower pay or higher unemployment on a miss, with signs reversed for beats. Each compares the actual with that indicator’s own consensus. A zero on either side is a tie. Japanese holidays use holidays.JP weekdays plus 31 December and 2–3 January. Near means that date or three weekdays either side. Fed state is the most recent prior scheduled target-rate decision in C12, through 9 December 2026. The last decision can be a hold within a broader hiking cycle. Size buckets refer to signed price bp. The USDJPY move and trend are also carried as separate splits for each other market.
- **Sources wanted.** Verified contemporaneous poll medians and constituent counts, an independently documented clock for early gold, full note-future minutes through October 2026, and exchange-level roll and settlement histories. The direct Dukascopy XAUUSD minute request returned HTTP 429. No data from it were used.
- **Reproduction.** Run [t01_inputs.py](code/t01_inputs.py), [t01_marks.py](code/t01_marks.py), [t01_gold_clock.py](code/t01_gold_clock.py), [t01_scan.py](code/t01_scan.py) and [t01_report.py](code/t01_report.py) with the common inputs and the pinned C12, C33 and codex-inputs Git objects available. The calendar is built and checked before joining prices. The dated Yahoo responses can age out or change. The event list, complete derived paths and summaries remain in this folder.
"""

if __name__=='__main__':
    report()
