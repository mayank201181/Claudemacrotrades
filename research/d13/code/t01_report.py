"""Render the short oil note and supporting tables from the signed price paths."""
from pathlib import Path
import json
import math
import os
import numpy as np
import pandas as pd
from common import ROOT, yahoo, audit
from t01 import ASIA, SYMS, OUT, C33
from event_stats import save

os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.cache/mpl'))
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt

INK, TEAL, AMBER, GREY = '#122942','#087E7D','#C45D27','#526881'
S = pd.read_csv(OUT/'t01_splits.csv').set_index(['asset','metric','split'])
O = pd.read_csv(OUT/'t01_oil.csv')
E = pd.read_csv(ROOT/'data/oil_events.csv')
N = pd.read_csv(OUT/'t01_nearest.csv')
BIG = 'gap ≥ 1% vs same condition'


def row(asset,metric,split='all'):
    return S.loc[(asset,metric,split)]


def hits(r):
    return f'{r.above}/{r.n} · {r.base_above}/{r.base_n}'


def med(r):
    if not r.n:
        return f'— · {r.base_median:+.2f} ({r.base_n})' if r.base_n else '—'
    return f'{r["median"]:+.2f} ({r.n}) · {r.base_median:+.2f} ({r.base_n})'


def tail(r):
    from scipy.stats import binom
    return binom.sf(r.above-1, r.n, r.base_above/r.base_n)


def plot():
    fig,ax=plt.subplots(figsize=(11,5.5))
    fig.subplots_adjust(left=.26,right=.76,top=.77,bottom=.18)
    fig.text(.03,.91,'Weekend oil shocks  /  What survived the reopening?',fontsize=18,weight='bold',color=INK)
    fig.text(.03,.835,'Each row compares attack weekends with all eligible weekends under the same rule.   •   2005–21 Dec 2026',
             fontsize=10.4,color=GREY)
    items = [('Monday above Friday','mon','all'), ('Tuesday above Friday','tue','all'),
             ('Monday up if gap ≥ 1%','mon',BIG),('≥ ½ gap by Tue if gap ≥ 1%','half_tue',BIG),
             ('Waiting one hour cost more','wait_cost','all')]
    for j,(label,field,split) in enumerate(items):
        for sign,asset,color in [(1,'WTI',TEAL),(-1,'Brent',AMBER)]:
            v = row(asset,field,split)
            y = 4-j+sign*.145
            rate,base = 100*v.above/v.n,100*v.base_above/v.base_n
            ax.plot([base,rate],[y,y],color=color,lw=2,alpha=.5)
            ax.scatter(rate,y,c=color,s=60,zorder=4)
            ax.scatter(base,y,c='white',edgecolors=INK,linewidths=1.35,s=43,zorder=5)
            ax.text(105,y,f'{asset:<6} {v.above:>2}/{v.n:<3}    {v.base_above:>3}/{v.base_n:<3}',ha='left',va='center',
                    fontfamily='DejaVu Sans Mono',fontsize=9.7,color=color)
    ax.text(105,4.54,'                Reports        All',color=INK,fontsize=9.5,weight='bold')
    ax.set(ylim=(-.55,4.52), xlim=(-1,102), yticks=range(4,-1,-1), yticklabels=[x[0] for x in items])
    ax.set_xticks(range(0,101,20),[str(i)+'%' for i in range(0,101,20)])
    ax.grid(axis='x',color='#dce5e9',lw=.9)
    ax.tick_params(colors=INK,length=0,labelsize=10,pad=9)
    for spine in ax.spines.values():
        spine.set_visible(False)
    fig.text(.03,.071,'Filled = reports     ○ = all.    Daily price moves run from Friday close to Monday or Tuesday close. Gap uses Monday session open.',fontsize=9,color=GREY)
    fig.text(.03,.031,'Last row only, 2025–26 hourly data. Extension from Sunday 18 to 19 NY versus the amount given back by Monday 17 NY. THIN if n ≤ 10.',fontsize=9,color=GREY)
    fig.savefig(ROOT/'charts/t01.png',dpi=165,facecolor='white',metadata={'Software':'D13'})
    plt.close(fig)


def december():
    out=[]
    for name,symbol in [('WTI','CLG27.NYM'),('Brent','BZG27.NYM')]:
        d=yahoo(symbol).round(2)
        h=yahoo(symbol,'1h').tz_convert('America/New_York').round(2)
        for t in ['2026-12-07','2026-12-14','2026-12-21']:
            mon=pd.Timestamp(t)
            pre=mon-pd.Timedelta(days=3)
            hh=h.loc[(mon-pd.Timedelta(hours=6)).tz_localize('America/New_York')]
            a=dict(asset=name,contract=symbol,monday=t,fri_settle=d.close.get(pre),
                   daily_open=d.open.get(mon),hourly_open=hh.open,hour_end=hh.close,
                   mon_settle=d.close.get(mon),tue_settle=d.close.get(mon+pd.Timedelta(days=1)))
            for x in ['daily_open','hourly_open','hour_end','mon_settle','tue_settle']:
                a[x+'_pct']=100*(a[x]/a['fri_settle']-1)
            out.append(a)
    save(pd.DataFrame(out),OUT/'t01_february_contracts.csv')


def delivery_check():
    """Use each hourly label as a point comparison. Never bridge missing bars."""
    out=[]
    for name,contracts in [('Brent',('BZ=F','BZG27.NYM','BZH27.NYM')),
                           ('WTI',('CL=F','CLG27.NYM','CLH27.NYM'))]:
        for interval in ['1d','1h']:
            cols={}
            for key,symbol in zip(['generic','february','march'],contracts):
                mark=yahoo(symbol,interval).close.round(2)
                if interval=='1h':
                    mark=mark.tz_convert('America/New_York')
                cols[key]=mark.loc['2026-12-01':'2026-12-25']
            series=pd.DataFrame(cols)
            ok=series.notna().all(axis=1)
            last=series.index[-1]
            for start in ['2026-12-01','2026-12-22']:
                period=series.loc[start:]
                eligible=ok.loc[start:]
                row=dict(asset=name,interval=interval,start_ny=start,end_ny='2026-12-25',
                         last_label_ny=str(last),labels=len(period),common=int(eligible.sum()),
                         incomplete=int((~eligible).sum()))
                for key,symbol in zip(cols,contracts):
                    row[key+'_symbol']=symbol
                    row[key+'_last']=period.loc[last,key]
                    if key!='generic':
                        row[key+'_equal']=int(((period.generic==period[key])&eligible).sum())
                out.append(row)
    df=pd.DataFrame(out)
    latest=df[df.start_ny.eq('2026-12-22')].set_index(['asset','interval'])
    assert (latest.common==[3,51,3,51]).all()
    assert latest.loc[('Brent','1h'),'march_equal']==51
    assert latest.loc[('WTI','1h'),'february_equal']==51
    assert latest.loc[('Brent','1d'),'february_equal']==3
    assert latest.loc[('Brent','1d'),'generic_last']==90.80
    assert latest.loc[('Brent','1h'),'generic_last']==88.22
    assert latest.loc[('WTI','1d'),'generic_last']==80.93
    save(df,OUT/'t01_delivery.csv')


def note():
    r = row('Brent','half_tue',BIG)
    h = row('Brent','mon',BIG)
    w = row('WTI','wait_cost')
    b = row('Brent','wait_cost')
    g = row('Brent','gap')
    thin = 'THIN · ' if r.n<=10 else ''
    dates = O.loc[(O.asset=='Brent') & (O.gap>=1) & O.half_tue.notna(),'monday'].tolist()
    substantial = f'{thin}When Brent opened at least 1% above Friday, it kept half that gap or more at Tuesday’s close in {r.above}/{r.n} cases versus {r.base_above}/{r.base_n} comparable weekends.'
    caption = ('Median changes from Friday’s close, in %. Each cell shows **reports (n) · all comparable weekends (n)**. '
               'Daily opens are the provider’s Monday marks. They can miss the first trade. The 19:00 NY column uses Friday 17:00 NY as its own starting mark.')
    text = ['## 1. Weekend oil scares', '', '**'+substantial+'** '
            f'It finished Monday above Friday in {h.above}/{h.n} versus {h.base_above}/{h.base_n}. '
            f'The chance of at least {r.above} of {r.n} at that Tuesday base is {tail(r):.1%} under independent draws. '
            f'Of these {len(dates)} observations, {sum(d.startswith("2026") for d in dates)} are from 2026, so independence is doubtful. Before 2026 it was 4/4 versus 18/41 at Tuesday’s close. Only one of the ten had a verified flow cut. Nine were unknown.',
            '',f'**Pending as of 27 Dec.** [UKMTO 270-26](detail/oil_sources.md) was a third-party report of a tanker strike off Al Jubail on 25 Dec at 15:02 UTC. '
            'The last oil close was Thursday 24 Dec. A physical interruption and the opening gap are unknown. The historical ledger has '
            f'{len(E)} dated weekends. Its coverage is uneven.',
            '', '**Check delivery month first.** On 24 Dec, the daily BZ=F close matched February at $90.80. Its final hourly close matched March at $88.22. '
            'Switching months would show a 2.84% fall before any weekend news. Both WTI marks matched February at $80.93. '
            '[Same-contract checks](detail/t01_delivery.csv) use New York dates. The holiday start also differs from the Friday sample.', '',caption,'',
            '| Contract | Reopen | Sun 19:00 NY | Mon close | Tue close | Wed close |',
            '|---|---:|---:|---:|---:|---:|']
    for name in SYMS:
        text.append('| '+name+' | '+' | '.join(med(row(name,m)) for m in ['gap','h1','mon','tue','wed'])+' |')
    text += ['', f'**Waiting.** The extension over Sunday 18:00–19:00 NY exceeded the positive giveback by Monday 17:00 NY in '
             f'{w.above}/{w.n} WTI cases versus {w.base_above}/{w.base_n}, and {b.above}/{b.n} Brent versus {b.base_above}/{b.base_n}. '
             'The hourly feed can miss the auction and switch contracts early. The result is a screen-price comparison. By Monday 09:00 Singapore the same test gives ' f'{hit_text(row("WTI","wait_sg"))} for WTI and {hit_text(row("Brent","wait_sg"))} for Brent.',
             '', '**Large hourly gaps.** For Brent up at least 1% on the hourly feed itself, waiting until Sunday 19:00 NY cost more than the Monday 17:00 NY giveback in '
             +hit_text(row('Brent','wait_cost','hourly gap ≥ 1% vs same hourly condition'))+'. THIN. These six reports all fall in 2026 and the sample differs from the daily one.',
             '', 'Pre-event split, Friday close to Monday close. Following a rising five-session WTI week, WTI rose '
             +hit_text(row('WTI','mon','week > 0'))+', against '+hit_text(row('WTI','mon','week <= 0'))+
             ' after a non-rising week. [All splits and seven Asian markets](detail/t01_tables.md) · [Separate minute quotes](detail/t01_quotes.md) · [Dated ledger](data/oil_events.csv) · [Five nearest per market](detail/t01_nearest.csv).',
             '', '![Weekend oil price paths and waiting cost](charts/t01.png)']
    (OUT/'t01.md').write_text('\n'.join(text)+'\n')
    payload = dict(topic=1,headline=substantial,n=int(r.n),
                   base_rate=f'{r.base_above}/{r.base_n} all ≥1% up gaps, Fri close to Tue close. Unconditional nonzero gaps {hit_text(row("Brent","half_tue"))}.',
                   caveat='Six cases in 2026. Screen opens can be late. On 24 Dec daily BZ matched February at $90.80 and hourly BZ matched March at $88.22. The holiday report has no observed reopening.',
                   assets=[*SYMS,*ASIA],as_of='2026-12-24',
                   why_rejected=f'An attack report alone did not reliably lift Brent at the daily open. Only {g.above}/{g.n} gaps were positive versus {g.base_above}/{g.base_n} overall.')
    (OUT/'t01.json').write_text(json.dumps(payload,indent=2,ensure_ascii=False)+'\n')
    return dates


def hit_text(r):
    return f'{r.above}/{r.n} vs {r.base_above}/{r.base_n} overall'


def details(dates):
    lines = ['# Weekend oil reports | audit and splits','',
             'The analysis counts report weekends once. [Event rules](oil_sources.md) · [Prices, rolls and states](t01_oil.csv) · [Asia](t01_asia.csv) · [Full conditional tables](t01_splits.csv) · [Pre-close targets](t01_state.csv) · [Additional 2005–25 oil and gold quote checks](t01_quotes.md).',
             '', '### Reopening and retention',
             '', 'Nonzero signed gap = Monday-session open less Friday close. At each close, retained % = 100 × (close − Friday close) / gap. '
             'Negative values cross back through Friday’s mark. Tiny denominators can dominate. Medians show value (n) · base (n), counts show cases · base. '
             'The base includes all eligible weekends on the same clock and, where indicated, the same gap restriction. Both directions count.',
             '', '| Daily mark | % kept Mon | % kept Tue | Kept ≥ half Mon | Kept ≥ half Tue |',
             '|---|---:|---:|---:|---:|']
    for name in SYMS:
        for key,txt in [('all','all gaps'),('absolute gap ≥ 0.5% vs same condition','abs ≥0.5%'),(BIG,'up ≥1%'),('gap ≥ 1% before 2026 vs same condition','up ≥1% before 2026'),('gap ≥ 1% in 2026 vs same condition','up ≥1% in 2026')]:
            lines.append('| '+name+' '+txt+' | '+' | '.join(med(row(name,x,key)) for x in ['retain_mon','retain_tue'])+
                         ' | '+' | '.join(hits(row(name,x,key)) for x in ['half_mon','half_tue'])+' |')
    # Timing audit. A timestamp in the archive need not be the first public time.
    from scipy.stats import binom
    cases=O[(O.asset=='Brent') & O.monday.isin(dates)].merge(E[['monday','reported','event']],on='monday')
    precise=cases.reported.str.contains('T')
    r=row('Brent','half_tue',BIG)
    assert len(cases)==r.n and cases.half_tue.sum()==r.above
    assert cases.cut.value_counts().to_dict()=={'unknown':9,'yes':1}
    checks=[]
    for label,sub in [('timestamped reports',cases[precise]),('day-only reports',cases[~precise])]:
        k,n=int(sub.half_tue.sum()),len(sub)
        prob=binom.sf(k-1,n,r.base_above/r.base_n)
        checks.append(f'{label} {k}/{n} vs {r.base_above}/{r.base_n} ({prob:.1%} chance of at least {k})')
    lines.extend(['','### Ten Brent gaps of at least 1% with completed Tuesday marks','',
        '**THIN.** At least half remained at Tuesday’s close, '+', '.join(checks)+'. The chance references assume independent draws. '
        'Only the Abqaiq case had a verified physical cut in this subset. Nine remain unknown. A timestamp identifies a report in the archive and may follow the initial news.',
        '', 'Prices are cumulative % from Friday’s close to the Monday-session daily open, Monday close and Tuesday close. '
        'H1 is separate, from Friday 17:00 NY to Sunday 19:00 NY. The retained fraction uses the daily open. The [ledger](../data/oil_events.csv) provides evidence by date.',
        '', '| Monday | Report and precision | Open % | H1 % | Mon % | Tue % | Gap kept Tue |',
        '|---|---|---:|---:|---:|---:|---:|'])
    for a in cases.itertuples():
        precision='timed' if 'T' in a.reported else 'day only'
        h1=f'{a.h1:+.2f}' if pd.notna(a.h1) else '—'
        lines.append(f'| {a.monday} | {a.event} · {precision} | {a.gap:+.2f} | {h1} | {a.mon:+.2f} | {a.tue:+.2f} | {a.retain_tue:+.1f}% |')
    lines.extend([
        '', '### Friday close to Monday close by report and state',
        '', 'Each cell is up/observed · all up/all observed. No prints are inferred for unknown states. Late December uses Monday 18–31 Dec. The dedicated late-December denominator uses those dates only. The CSV also gives the full sample. THIN at n ≤ 10. Late-December story unknown.',
        '', '| Split | WTI up | Brent up | WTI median % | Brent median % |','|---|---:|---:|---:|---:|'])
    for split in ['all','confirmed yes','confirmed no','confirmed unknown','cut yes','cut no','cut unknown',
                  'week > 0','week <= 0','month > 0','month <= 0','ma50 > 0','ma50 <= 0','ma200 > 0',
                  'ma200 <= 0','y2w > 0','y2w <= 0','y2m > 0','y2m <= 0','rv > 1','rv <= 1',
                  'OVX high','OVX low','prior OVX high vs same condition','prior OVX low vs same condition','Dec 18–31 vs same condition','other dates','prior to 2026','2026 only vs same condition']:
        rows = [row(a,'mon',split) for a in SYMS]
        lines.append('| '+split+' | '+' | '.join(f(x) for f in (hits,med) for x in rows)+' |')
    lines += ['', '### Independent intraday paths',
              '', 'Hourly open = first available print in Sunday 18:00–19:00 NY. Gap uses Friday 17:00 NY. The final observation of that hour is H1. SG = Monday 09:00 Singapore. '
              'Delay cost = signed extension in the direction of that gap, measured from open to H1 or SG, greater than max(0, directional reversal from open by Monday 17:00 NY). '
              'A report already known at Friday 17:00 is excluded. Counts compare with all usable hourly weekends. Matched opens use the daily Friday and Monday closes only when both open marks agree within one cent.',
              '', '**THIN · Hourly gaps of at least +1% on their own clock.** Using Friday 17:00 NY through the Sunday 18:00 NY opening bar to qualify the gap, '
              'the first hour cost more than the Monday giveback on '+hit_text(row('Brent','wait_cost','hourly gap ≥ 1% vs same hourly condition'))+' in Brent and '
              +hit_text(row('WTI','wait_cost','hourly gap ≥ 1% vs same hourly condition'))+' in WTI. '
              'For Brent, a zero count in six draws has probability '+f"{(1-1/17)**6:.1%}"+' at the hourly base. '
              'Only one of the six Brent gaps extended during the first hour. '
              'The corresponding count for all such openings was 4/17. [Dates and chances](t01_splits.csv) use the separate hourly gap filter. '
              'The Brent report dates differ from the daily selection. On 29 June 2026, for example, the daily gap was +1.64% and the hourly gap −0.29%.',
              '', '| Market | Hourly gap % | H1 kept % | Cost > giveback H1 | Cost > giveback SG | H1 cost on matched opens |',
              '|---|---:|---:|---:|---:|---:|']
    for a in SYMS:
        lines.append('| '+a+' | '+' | '.join(med(row(a,x)) for x in ['hgap','h1_kept'])+' | '+
                     ' | '.join(hits(row(a,x)) for x in ['wait_cost','wait_sg','wait_agree'])+' |')
    lines += ['', 'An opening print can be economically important. [EIA on Abqaiq](https://www.eia.gov/todayinenergy/detail.php?id=42675) gives ICE Brent $71.57 at the 15 Sep 2019 reopening and $67.00 within 23 minutes. '
              'The BZ daily open for 16 Sep is $67.00. A Brent Last Day contract and ICE Brent are distinct. No ICE hour mark is inferred. '
              '[Named February 2027 contracts](t01_february_contracts.csv) separately track December weekends over the WTI roll and show the intraday discrepancy even within a named contract.',
              '', '### The 24 December starting mark','',
              'The [delivery-month check](t01_delivery.csv) compares each Yahoo close with the named February and March 2027 close at the identical label to one cent. '
              'The requested dates are 22–25 December New York. Each series ends on 24 December. The last intraday label is 13:00 NY, the provider’s bar timestamp. '
              'Exactly 51 common hourly observations are present, with blank 17:00 rows on the 22nd and 23rd. No return is calculated across those blanks. '
              'The right column covers 1–25 December on the same clock. These counts describe quote identity, with repeated marks, not independent events.',
              '', '| Feed and delivery | Last generic | Last named | Equal closes on 22–25 Dec | Equal closes on 1–25 Dec |',
              '|---|---:|---:|---:|---:|',
              '| Brent daily, February | 90.80 | 90.80 | 3/3 | 18/18 |',
              '| Brent hourly, February | 88.22 | 90.80 | 0/51 | 112/396 |',
              '| Brent hourly, March | 88.22 | 88.22 | 51/51 | 284/396 |',
              '| WTI daily, February | 80.93 | 80.93 | 3/3 | 3/18 |',
              '| WTI hourly, February | 80.93 | 80.93 | 51/51 | 117/396 |',
              '', 'At the final Thursday mark, March less February Brent was −$2.58/bbl, or −2.84% of February. The two prices are contemporaneous. '
              'The generic daily series alone cannot fix the contract of a future hourly reopening. The February and March clocks must each start and finish in their own delivery. '
              'For WTI, the front series and the February-only history also differ over the five-session run-up because the generic daily contract changed on 22 Dec.',
              '', '### Monday in Asia','', 'Local stock indices use Friday close to Monday close. Others use Friday 15:00 to Monday 15:00 Singapore. Intraday is Monday 08:00–09:00 Singapore except INR 12:00–13:00. Positive is up in the printed quote. '
              'Each cell shows reports · all comparable dates. Holiday closures and absent endpoints stay blank.',
              '', '| Asset | Weekend up | Weekend median % | First hour up | First hour median % |','|---|---:|---:|---:|---:|']
    for a in ASIA:
        lines.append('| '+a+' | '+' | '.join(f(row(a,h)) for h in ['asia','first_hour'] for f in (hits,med))+' |')
    lines += ['', '### Clocks and omissions','',
              '- Daily Brent comes from the [dated archive](https://github.com/abdoulayebalde-bit/exchange-rate-forecast/blob/63f20c4a27d983f38130eebf1e5e207479358b70/data/raw/Brent_Oil_Futures_Historical_Data.csv) through 2011 and Yahoo BZ=F thereafter. WTI uses CL=F. Daily closes proxy settlements. Exclude roll crossings by horizon using the [C33 calendar](https://github.com/mayank201181/Claudemacrotrades/blob/'+C33+'/research/c33/roll_days.csv). The Monday move needs both Friday and Monday closes. Tuesday also needs Monday, Wednesday needs Tuesday. Year-crossing controls are excluded. Zero gaps cannot have retention ratios.',
              '- All oil daily data, OVX and Treasury futures through 24 Dec 2026. Nikkei through 25 Dec. KOSPI, gold and FX observations used through 24 Dec. Yahoo hourly data start 30 Dec 2024 or later for local sessions. For USDJPY, OANDA completed minutes precede Yahoo from October 2026. Missing first minutes, indirect quotes, contract rolls and holidays all limit comparability. [Series audit](../data/market_dates.csv).',
              '- State uses the last Friday mark, ECB same-date reference cross for FX. The US two-year control uses the latest prior US date to avoid intraday lookahead. OVX is Friday’s index vs the preceding 252 closes, a weekend context variable that can include news after the oil settlement. “Prior OVX” moves back one OVX session, with its own earlier 252-close median. Weekly and monthly moves use 5 and 21 closes, trend signs use 50 and 200 sessions, and RV is 20-day volatility over its prior 252-day median. CFTC leveraged funds are available for JPY, Nikkei and TY. Oil has no direct TFF series. Commodity managed money is a different population.',
              '- [Nearest five](t01_nearest.csv) use the 24/25 Dec target, at least three common C12 blocks and completed price comparisons. The first five for each asset are ordered by distance. For oil, gap and Monday and Tuesday closes must all be available. The thin-case probability in the CSV is the one-direction binomial tail at the displayed reference rate. Clustering makes it illustrative.',
              '', '### Sources wanted','',
              'Exchange first trades and 60-minute marks, ICE contracts and unbroken settlement histories, complete wire timestamps and independent throughput reports. Cboe OVX CSV was blocked (403), FRED graph returned 503, and Dukascopy oil minute requests timed out or returned 503. Expired January 2027 named Yahoo oil contracts returned 404. The Yahoo OVX index is used directly.']
    (OUT/'t01_tables.md').write_text('\n'.join(lines)+'\n')


if __name__=='__main__':
    plot()
    december()
    delivery_check()
    details(note())
