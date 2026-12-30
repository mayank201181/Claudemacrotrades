"""Readable event examples from frozen nearest-state panels. No additional signal search."""
from pathlib import Path
import csv
import math

ROOT=Path(__file__).resolve().parents[1]
D=ROOT/'tables'


def select(key,**cond):
    with (D/(key+'.csv')).open(newline='') as f:
        return [r for r in csv.DictReader(f) if all(r[k]==v for k,v in cond.items())]


def num(x,d=2):
    if x=='':
        return '—'
    v=float(x)
    if abs(v)<.5*10**(-d) and v:
        return f'{v:+.{d+2}f}'.replace('-','−')
    if not v:
        return '0'
    return f'{v:+,.{d}f}'.replace('-','−')


def part(row,k,d=2):
    if not row.get(k+'_dec',''):
        return num(row[k],d)
    return ' / '.join(num(row[k+suffix],d) for suffix in ('_dec','_jan'))


doc=['# D14 · Five nearest historical setups by topic','',
     '**The Treasury matches differ on positioning.** The closest post-Christmas two-year sales with an observed CFTC sign all had net longs. The latest reading is net short, although much less short than usual. Two of the five cases predate the available positioning panel.','',
     '## Public positioning before the releases','',
     'CFTC leveraged funds, futures only. Net long minus short contracts on 21 Dec 2026, published 23 Dec. Change from the previous weekly observation. The median and percentile use the contract’s own three-year window ending 21 Dec inclusive. Higher rank means a higher signed net. Cross-contract counts are not duration-adjusted.','',
     '| Contract | Net contracts | Weekly change | Three-year median | Percentile | n |',
     '|---|---:|---:|---:|---:|---:|']
snapshot={r['cftc_code']:r for r in select('tff_snapshot')}
for code,label in [('042601','TU'),('044601','FV'),('043602','TY'),('099741','EUR'),('13874+','S&P 500'),('20974+','Nasdaq 100'),('1170E1','VIX')]:
    r=snapshot[code]
    doc.append(f'| {label} | '+ ' | '.join(num(r[k],0) for k in ['net','week_change','median_net'])+
               f' | {float(r["rank_3y"]):.1f} | {r["n_3y"]} |')
doc.extend(['','[All tracked contracts](tables/tff_snapshot.csv) · [CFTC release](https://www.cftc.gov/sites/default/files/files/dea/cotarchives/2026/futures/financial_lf122126.htm) · [Calculation](code/positions.py). Outright contracts include basis and hedge positions. Missing and stale contracts receive no current rank.','',
            '## How to read the paths','',
            'Each table shows individual cases, closest first. The group is named above the table. Distance uses the [C12 prior-close blocks](code/README.md), with at least three observed. Distances are comparable within each list only. The two figures before the event are changes over five and 21 price marks to the prior close. Returns are percent unless labelled bp. The [coverage index](completeness.md) links every instrument, the full base rates and both ranking conventions.','',
            'An arrow within a prior move and a slash **in an outcome cell** separate the move to the last December close from that close to the stated endpoint. A dash is unavailable. Dates are session dates. The current comparison uses 24 Dec 2026 unless noted. These illustrations share shocks and sometimes sessions. Ranks describe resemblance to a prior state, without implying forecast accuracy.',''])


def panel(i,title,caption,key,rows,heads,format_row,rank_size=5):
    assert len(rows)==rank_size and [int(r['rank']) for r in rows]==list(range(1,rank_size+1)),(i,len(rows))
    doc.extend([f'## {i:02} · {title}','',caption,'',
                f'[Study and reference rates](topics/{i:02}.md) · [Dated comparison file](tables/{key}.csv)',''])
    cols=['Rank',heads[0],'Distance','Prior 5 / 21',*heads[1:]]
    doc.extend(['| '+' | '.join(cols)+' |','|---:|---|'+('---:|'*(len(cols)-2))])
    for r in rows:
        date,prior,*returns=format_row(r)
        prior=show_lookback(i,r,prior)
        line=[r['rank'],date,f'{float(r["distance"]):.2f}',prior,*returns]
        assert len(line)==len(cols)
        doc.append('| '+' | '.join(line)+' |')
    doc.append('')


def show_lookback(i,r,prior):
    obs = r.get('date') or r.get('entry') or r.get('anchor')
    if i==11:
        turns=select('11_peer_state_turns',case=r['case'],leg='buyer',phase='A')
        turns={v['feature']:(v['pct_to_dec'],v['pct_from_dec']) for v in turns}
    elif i==10:
        turns=select('10_local_turns',bank=r['bank'],leg='yield',date=obs)
        turns={v['field']:(v['to_dec'],v['from_dec']) for v in turns}
    else:
        asset={1:'ZN=F',4:'^SOX',8:'ZT=F'}.get(i,r.get('asset'))
        turns=select(f'{i:02}_formation_turns',asset=asset,anchor=obs)
        turns={v['field']:(v['to_dec'],v['from_dec']) for v in turns}
    fields=prior.split(' / ')
    for j,k in enumerate(['week','month']):
        if k in turns:
            a,b=map(float,turns[k])
            assert math.isclose(a+b+(0 if i in (9,10) else a*b/100),float(r[k]),abs_tol=1e-4)
            fields[j]=num(a)+' → '+num(b)
    return ' / '.join(fields)


def before(r,decimals=2):
    return ' / '.join(num(r[k],decimals) for k in ('week','month'))


key='01_intraday_nearest'
panel(1,'TY at the final December claims release',
      'From the completed 08:30 New York mark to 09:00, 09:30 and 15:00 the same day. Initial surprise in thousands versus the survey. Match on TY, without imposing an outage.',
      key,select(key,asset='TY',sample='last Dec'),['Release','Miss, k','+30 min','+60 min','Close'],
      lambda r:[r['date'],before(r),num(r['surprise'],0),*[num(r[k],3) for k in ('m30','m60','release_close')]])
for i,key,asset,group,title,caption in [
        (2,'02_prior_nearest','^SOX','start_shut','SOX after a US closure',
         'Prior US close through the first reopening, and one and two US closes later. The closest reopening combined several policies. The first leg is zero when the prior close is 31 December.'),
        (3,'03_prior_nearest','ZS=F','casualty','Soybeans on adverse purchase news',
         'Previous settlement proxy through first eligible US futures close D0, then cumulatively to +1 and +2. Pledges have a separate ranking in the same file.')]:
    panel(i,title,caption,key,select(key,asset=asset,comparison=group),['D0 date','D0','+1','+2'],
          lambda r:[r['anchor'],before(r),*[part(r,k) for k in ('d0','d1','d2')]])
key='04_gap_nearest'
filters=dict(group='fixed',asset_state='^SOX')
earlier={r['date']:r for r in select(key,h='5',**filters)}
def chip(r):
    a=earlier[r['date']]
    assert a['rank']==r['rank'] and not a['fwd_turn'] and not r['fwd_turn']
    return [r['date'],before(r),num(a['fwd_rel']),num(r['fwd_rel']),r['delay'] or 'No']
panel(4,'SOX relative to the S&P',
      'SOX state at 23 Dec. Fixed screen. Chip-to-index ratio change from the qualifying close to +5 and +20 US closes. Reset is the first close back to the ratio from five sessions before the signal, through +20.',
      key,select(key,h='20',**filters),['Signal','Relative +5','Relative +20','Reset day'],chip)
key='05_risk_nearest'
filtered=dict(asset='^GSPC',group='two_plus',target_prior='2026-12-22')
turns={(r['entry'],r['leg']):r for r in select('05_turns',h='10')}
def vol(r):
    if r['entry'][:4]==r['end'][:4]:
        values=[num(r[k]) for k in ('spx','vix_change','put')]
    else:
        parts=[turns[r['entry'],leg] for leg in ('Dec','Jan')]
        values=[' / '.join(num(p[k]) for p in parts) for k in ('spx','vix_change','put')]
        assert math.isclose(sum(float(p['put']) for p in parts),float(r['put']),abs_tol=1e-5)
    return [r['entry'],before(r),r['end'],*values]
panel(5,'Two or more volatility conditions',
      'No prior strict triple. Compare S&P state on 22 Dec, before the 23 Dec triple, with the broader screen. From each qualifying close to +10 US closes. VIX in points and model 30-day 95 put P&L in bp of entry spot. The five rows cover only two clusters in 2013.',
      key,select(key,h='10',**filtered),['Signal','End','S&P','VIX change','Put, bp'],vol)
key='06_prior_nearest'
panel(6,'MYR in the weak third',
      'MYR was last in December through the 24th, even though the month did not meet the dispersion cutoff. These are wide completed months with MYR in the weak third. USDMYR from month-end fix to the fifth and twentieth following reference marks. A rise is MYR weakness.',
      key,select(key,asset='MYR=X',comparison='weak'),['Month-end','+5','+20','Final mark'],
      lambda r:[r['anchor'],before(r),part(r,'d5'),part(r,'d20'),r['d20_date'] or '—'])
key='07_prior_nearest'
panel(7,'USDCNH after repeat basket highs',
      'From 17:00 New York on the reference date to the next close, then through the second and third closes. Five and twenty sessions are background, not caused by the event. The verified 18 Dec reading was a repeat.',
      key,select(key,asset='CNH=X',comparison='repeat'),['Reference date','D0','+1','+2','5 closes','20 closes'],
      lambda r:[r['pre'],before(r),*[part(r,k,3) for k in ('d0','d1','d2','d4','d19')]])
key='08_intraday_nearest'
panel(8,'TU at December-hike minutes',
      'From 14:00 New York to 14:30, 15:00 and the next 15:00 within two calendar days. The first hour ends at the same mark as the same-day futures close proxy. Publication was in January for every listed case.',
      key,select(key,asset='TU',sample='December hike'),['Release','+30 min','+60 min','Next close'],
      lambda r:[r['date'],before(r),*[num(r[k],3) for k in ('m30','m60','release_next')]])
key='09_auction_nearest'
panel(9,'Two-year auctions on 26–31 December',
      'Prior 5 / 21 and outcomes in yield bp. Tail is stop less estimated yield five minutes before cutoff. D0 and +1 run from the prior Treasury close. The TU net column gives the latest disclosed TU net contracts before each auction.',
      key,select(key,asset='2y',sample='festive'),['Sale','TU net','Proxy tail','D0','+1'],
      lambda r:[r['date'],before(r,0),num(r['net'],0),num(r['proxy_tail_bp']),num(r['d0']),num(r['d1'])])
key='10_korea_nearest'
panel(10,'Domestic rates after tightening guidance disappears',
      'Korean three-year state versus hold decisions dropping guidance after a hike. Two-year yields elsewhere. Prior moves and outcomes in bp. Last prior yield to the first responsive mark D0, then cumulatively through +1 and +2. No annual plan matches.',
      key,select(key,leg='yield',comparison='all dropped language holds'),['Decision','D0','+1','+2'],
      lambda r:[r['bank']+' '+r['date'],before(r,1),*[part(r,k,1) for k in ('d0','d1','d2')]])
key='11_peer_nearest'
peer={r['case']:r for r in select('11_peer_state',phase='A',leg='buyer',ccy='JPY')}
def deal(r):
    p=peer[r['case']]
    assert p['pre'][:4]==r['+2_end'][:4]
    return [r['date']+' · '+r['case'],before(p),*[num(r[k],1) for k in ('D0_bp','+1_bp','+2_bp')]]
panel(11,'JPY versus peers at takeover announcements',
      'Prior moves in percent. From the last prior ECB fix to announcement fix D0, then cumulatively through one and two more fixes in log bp. Positive means JPY outperformed the peer basket. Exact conversion dates are unknown.',
      key,select(key,phase='A',leg='buyer',ccy='JPY'),['D0 · deal','D0, bp','+1, bp','+2, bp'],deal)
key='12_closest'
for symbol,label,length in [('GC=F','Gold',4),('SI=F','Silver',5)]:
    panel(12,label+' at December lows',
          'Bottom tenth of the one-year range. From the final December close through the next five and twenty local closes. The first leg to the last December mark is zero. '+('Only four gold starts qualify.' if length==4 else 'Archived and recent futures are pooled by instrument.'),
          key,select(key,symbol=symbol,set='December low'),['December close','+5 end','Dec / +5','+20 end','Dec / +20'],
          lambda r:[r['date'],before(r),r['d5_date'],'0 / '+num(r['d5']),r['d20_date'],'0 / '+num(r['d20'])],length)
(ROOT/'nearest.md').write_text('\n'.join(doc).rstrip()+'\n')
