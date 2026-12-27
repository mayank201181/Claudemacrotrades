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
            f'{sum(d.startswith("2026") for d in dates)} of these {len(dates)} observations are from 2026, so independence is doubtful. Before 2026 it was 4/4 versus 18/41 at Tuesday’s close.',
            '',f'**Pending as of 27 Dec.** [UKMTO 270-26](detail/oil_sources.md) was a third-party report of a tanker strike off Al Jubail on 25 Dec at 15:02 UTC. '
            'The last oil close was Thursday 24 Dec. A physical interruption and the opening gap are unknown. The historical ledger has '
            f'{len(E)} dated weekends. Its coverage is uneven.', '',caption,'',
            '| Contract | Reopen | Sun 19:00 NY | Mon close | Tue close | Wed close |',
            '|---|---:|---:|---:|---:|---:|']
    for name in SYMS:
        text.append('| '+name+' | '+' | '.join(med(row(name,m)) for m in ['gap','h1','mon','tue','wed'])+' |')
    text += ['', f'**Waiting.** The extension over Sunday 18:00–19:00 NY exceeded the positive giveback by Monday 17:00 NY in '
             f'{w.above}/{w.n} WTI cases versus {w.base_above}/{w.base_n}, and {b.above}/{b.n} Brent versus {b.base_above}/{b.base_n}. '
             'The hourly feed can miss the auction and switch contracts early. The result is a screen-price comparison. By Monday 09:00 Singapore the same test gives ' f'{hit_text(row("WTI","wait_sg"))} for WTI and {hit_text(row("Brent","wait_sg"))} for Brent.',
             '', 'Pre-event split, Friday close to Monday close. Following a rising five-session WTI week, WTI rose '
             +hit_text(row('WTI','mon','week > 0'))+', against '+hit_text(row('WTI','mon','week <= 0'))+
             ' after a non-rising week. [All splits and seven Asian markets](detail/t01_tables.md) · [Separate minute quotes](detail/t01_quotes.md) · [Dated ledger](data/oil_events.csv) · [Five nearest per market](detail/t01_nearest.csv).',
             '', '![Weekend oil price paths and waiting cost](charts/t01.png)']
    (OUT/'t01.md').write_text('\n'.join(text)+'\n')
    payload = dict(topic=1,headline=substantial,n=int(r.n),
                   base_rate=f'{r.base_above}/{r.base_n} all ≥1% up gaps, Fri close to Tue close. Unconditional nonzero gaps {hit_text(row("Brent","half_tue"))}.',
                   caveat='Screen open can be late. Sample concentrated in 2026. The pending Christmas report has no observed reopening.',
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
    lines.extend(['','Brent ≥1% up-gap dates with Tuesday marks, by Monday session — '+', '.join(dates)+'.',
        '', '### Friday close to Monday close by report and state',
        '', 'Each cell is up/observed · all up/all observed. No prints are inferred for unknown states. Late December uses Monday 18–31 Dec. The dedicated late-December denominator uses those dates only. The CSV also gives the full sample. THIN at n ≤ 10.',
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
              '', '| Market | Hourly gap % | H1 kept % | Cost > giveback H1 | Cost > giveback SG | H1 cost on matched opens |',
              '|---|---:|---:|---:|---:|---:|']
    for a in SYMS:
        lines.append('| '+a+' | '+' | '.join(med(row(a,x)) for x in ['hgap','h1_kept'])+' | '+
                     ' | '.join(hits(row(a,x)) for x in ['wait_cost','wait_sg','wait_agree'])+' |')
    lines += ['', 'An opening print can be economically important. [EIA on Abqaiq](https://www.eia.gov/todayinenergy/detail.php?id=42675) gives ICE Brent $71.57 at the 15 Sep 2019 reopening and $67.00 within 23 minutes. '
              'The BZ daily open for 16 Sep is $67.00. A Brent Last Day contract and ICE Brent are distinct. No ICE hour mark is inferred. '
              '[Named February 2027 contracts](t01_february_contracts.csv) separately track December weekends over the WTI roll and show the intraday discrepancy even within a named contract.',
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
    details(note())
