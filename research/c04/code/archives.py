"""Phase two. Period arithmetic works before pandas' nanosecond epoch.

A modern comparator never extends, rebases or interpolates an old library.
Where the same economic instrument still exists a second source may
contribute distinct later endpoints, each with its own native history.
"""
from __future__ import annotations
import calendar
import csv
from dataclasses import dataclass
from datetime import date
import gzip
import json
from pathlib import Path
import re

import numpy as np
import pandas as pd

from paths import _search,best,volatility,day,bars,METHODS
import chartbook
from atlas import table
from current_text import amount

LABELS={'vol':'Volatility','shape':'Shape','dtw':'Time warp'}
FREQ={'M':'monthly','Y':'annual','D':'daily'}
HORIZONS={'M':(1,3,6),'Y':(1,2,3),'D':(5,10,20,60)}
RV={'M':12,'Y':5,'D':60}
SPACING={'M':12,'Y':5,'D':60}
WINDOWS={'M':tuple(range(3,37)),'Y':tuple(range(3,11)),'D':(20,60,120,250)}
PRIMARY={'M':12,'Y':5,'D':120}


def serial(v,f='M'):
    s=str(v)
    if f=='D':
        return date.fromisoformat(s[:10]).toordinal()
    year=int(s[:4])
    return year if f=='Y' else 12*year+int(s[5:7])-1


def stamp(k,f='M'):
    k=int(k)
    if f=='D':
        return date.fromordinal(k).isoformat()
    if f=='Y':
        return date(k,12,31).isoformat()
    yr,rem=divmod(k,12)
    return date(yr,rem+1,calendar.monthrange(yr,rem+1)[1]).isoformat()


def label(k,f='M'):
    return stamp(k,f)[:dict(M=7,Y=4,D=10)[f]]


def numbered(x,f='M'):
    x=pd.Series(x).dropna().astype(float)
    x.index=[serial(d,f) for d in x.index]
    x=x.sort_index()
    assert x.index.is_unique
    return x


def local(history,key,f='M'):
    raw=pd.read_csv(history/FREQ[f]/(key+'.csv'),dtype={'date':str},float_precision='round_trip')
    return numbered(raw.set_index('date').close,f)


def aggregate(x,method='mean',n=1):
    by=x.groupby(x.index.to_period('M'))
    vals=by.mean() if method=='mean' else by.last()
    return numbered(vals[by.size()>=n])


def period_change(x,periods,units='%'):
    prior=x.reindex(x.index-periods).to_numpy()
    return (x-prior)*100/abs(prior) if units=='%' else x-prior


def shiller(work,cutoff,history=None):
    """Retain only complete reference months in both Shiller editions."""
    import hashlib
    raw=work/'raw'/'long'
    data=(raw/'data.csv').read_bytes()
    assert hashlib.sha256(data).hexdigest()==json.loads((raw/'receipt.json').read_text())['sha256']
    s=pd.read_csv(raw/'data.csv',index_col='Date',float_precision='round_trip')
    s.index=[serial(d) for d in s.index]
    assert s.index.is_unique and s.index.is_monotonic_increasing
    # The terminal row in Shiller's source is provisional, even across a
    # change of month or year. The unpinned price file can also carry more
    # recent price-only additions. Its tail may differ from the pinned book.
    root=history if history is not None else work/'history'
    meta=json.loads((root/'valuation_diagnostics.json').read_text())
    if pd.Timestamp(meta['published_utc'])>cutoff:
        raise ValueError('Shiller workbook published after cutoff')
    last_price=s.SP500.where(s.SP500>0).last_valid_index()
    if last_price is None:
        raise ValueError('No observed Shiller price')
    edge=min(serial(cutoff),serial(meta['excluded']),last_price)
    m=s[(s.index<edge)&(s.SP500>0)].copy()
    if m.empty:
        raise ValueError('No complete Shiller months')
    return m


@dataclass
class Lens:
    key:str
    title:str
    unit:str
    freq:str
    query:pd.Series
    past:list
    note:str
    live_name:str='Current'


def libraries(work,core,wide,history,cutoff):
    L=[]
    def completed(x,f):
        # A date labels its period. A published monthly or annual row can
        # only enter once that period has ended. Gaps stay in the time axis.
        end=serial(cutoff,f)
        return x[x.index<=end if f=='D' else x.index<end].dropna()
    def own(a,name,x,u='%',f='M',note=''):
        x=completed(x,f)
        L.append(Lens(a,name,u,f,x,[(a,x)],note))
    def separate(a,name,x,source,u='%',f='M',note='',extend=False):
        x=completed(x,f)
        prev=completed(local(history,source,f),f)
        past=[(source,prev)]
        if extend:
            past.append((a+'_recent',x))
        L.append(Lens(a,name,u,f,x,past,note))
    def mkt(code,location=core,n=15,method='mean'):
        x=bars(location,code)
        return aggregate(x[x.index.to_period('M')<cutoff.tz_localize(None).to_period('M')],method,n)
    def yearly(x):
        by=x.groupby(x.index//12)
        return by.mean()[by.count()==12]
    def rate(k):
        d=pd.read_csv(core/'macro'/(k+'.csv'))
        d=d[pd.to_datetime(d.available_utc,utc=True,format='mixed')<=cutoff]
        x=d.sort_values(['reference','available_utc']).drop_duplicates('reference',keep='last').set_index('reference').value
        return numbered(x)*100
    sh=shiller(work,cutoff,history)
    stock=sh.SP500
    cpi=sh['Consumer Price Index']
    own('US_STOCK','US equities · Shiller',stock,
        note='Monthly average prices in the Shiller composite. Includes the predecessor stock series and excludes dividends.')
    own('US_REAL','Real US share prices',stock/cpi,
        note='Shiller stock price divided by the corresponding CPI index. Recent CPI may be provisional.')
    own('US_RATE','US long rate · Shiller',sh['Long Interest Rate']*100,'bp',
        note='Shiller long government yield history, with changing instruments. Positive means higher yields.')
    own('US_EPS','Index earnings',local(history,'SHILLER_E_M'),
        note='Reported earnings, with interpolation between reported points in the historical file. Ends at its last earnings observation.')
    own('US_CAPE','Cyclically adjusted P/E',local(history,'SHILLER_CAPE_M'),'turns',
        note='Change in the multiple in turns. The live earnings count and CPI status are in the valuation notes.')
    own('US_CPI','US inflation',period_change(cpi,12),'pp',
        note='Year-on-year inflation in Shiller’s CPI history. Older observations use a retrospective price-level reconstruction.')
    dow=local(history,'USH_DOW_D','D')
    own('DOW_D','Dow · daily incl. predecessor',dow,f='D',
        note='The early series contains railroads. Saturday trading was possible. See the separate industrial-only daily release.')
    di=pd.Series(dow.to_numpy(),index=pd.to_datetime([stamp(k,'D') for k in dow.index]))
    own('DOW','Dow · monthly',aggregate(di[di.index.to_period('M')<cutoff.tz_localize(None).to_period('M')],'last',10),
        note='Last observed Dow per calendar month. Pre-industrial history differs from the modern basket.')
    gold=local(history,'USH_GOLD_USD_M')
    own('GOLD','Gold in US dollars',gold,note='Monthly mean cash gold. The gold futures comparison appears separately in the daily atlas.')
    own('GOLD_Y','Gold in US dollars · annual',local(history,'USH_GOLD_USD_A','Y'),f='Y',
        note='Annual cash price averages. Metallic standards and pegged prices can have zero usable volatility.')
    for sym,title,u in [('US_DEFICIT_R12','Rolling federal deficit','pp'),('INDPRO','US industrial output','%'),
                        ('UNRATE','US unemployment rate','bp')]:
        own(sym,title,local(history,sym),u,note='Revised reference data. Missing monthly observations split the path.')
    own('US_FED','Effective federal funds rate',rate('funds'),'bp',
        note='Completed monthly averages available under the lagged H.15 convention. The target rate is separate.')
    own('US_SLOPE','US 10Y less 3M',rate('curve'),'bp',
        note='10Y constant maturity less the quoted 3M discount rate. A positive move is steepening.')
    fx=mkt('GBPUSD')
    separate('STERLING','Sterling in US dollars',fx,'BOE_GBPUSD_M',note=
        'BoE sterling in dollars, then mean of completed 17:00 NY closes. The early archive mixes month-end quotes and averages.',extend=True)
    separate('GOLD_GBP_Y','Gold in sterling · annual',yearly(gold/fx),'USH_GOLD_GBP_A',f='Y',
        note='Earlier London sterling prices. The modern comparison is the annual mean of monthly USD gold divided by monthly GBPUSD. No link over missing decades.',extend=True)
    separate('UK_STOCK','British equities',mkt('FTSE',wide,15,'last'),'BOE_SHARES_M',
        note='BoE composite and FTSE All-Share, then FTSE 100. Long-run constituents and index construction change.',extend=True)
    for s,name in [('GILT','UK government yields'),('CONSOL','UK long yields and consols')]:
        separate('UK_'+s,name,mkt('UK10Y'),f'BOE_{s}_M','bp',
            note='Present comparator is the medium or long 10Y gilt yield. The archival maturity, coupon and tax treatment differ.',extend=True)
    policy=pd.read_csv(core/'policy_extra.csv')
    boe=numbered(policy.loc[policy.bank=='BoE'].assign(m=lambda r:r.date.str[:7]).drop_duplicates(
        'm',keep='last').set_index('m').rate*100)
    # A policy setting is in force until changed. This is not a filled market price.
    boe=boe.reindex(range(boe.index.min(),serial(cutoff))).ffill()
    separate('UK_BANK','Bank Rate',boe,'BOE_BANK_M','bp',
        note='Month-end Bank Rate. Hold the announced setting until the next effective change. Zero-volatility windows are excluded.',extend=True)
    for code,daily,inv in [('GBPJPY','GBPJPY',False),('GBPCAD','GBPCAD',False),
                            ('GBPCHF','GBPCHF',False),('GBPEUR','EURGBP',True)]:
        x=bars(core if inv else wide,daily)
        x=x[x.index.to_period('M')<cutoff.tz_localize(None).to_period('M')]
        z=aggregate(1/x if inv else x,'mean',14)
        separate(code,code[:3]+' / '+code[3:],z,'BOE_'+code+'_M',note=
            'Monthly sterling cross from the BoE. Contemporary observations use mean completed NY closes.'+
            (' Invert each EURGBP close before averaging.' if inv else ''),extend=True)
    separate('RAIL','US transport and railways',mkt('DJT',wide,15,'last'),'USH_RAIL_SHARES_M',
        note='Modern Dow transports versus the earlier NBER US railway share index alone. Different industries and survival rules.')
    separate('RAIL_BONDS','US corporate bond prices',mkt('LQD',wide),'USH_RAIL_BONDS_M',
        note='LQD price versus historical high-grade railroad bonds only. Neither is a duration-matched spread measure.')
    separate('DE_EARLY','German shares · early',mkt('DAX'),'USH_DE_SHARES_M',
        note='DAX versus the NBER German stock series alone. The modern DAX reinvests income, limiting direct comparability.')
    separate('MONEY','US overnight rates',rate('funds'),'USH_CALL_M','bp',
        note='Federal funds versus collateralized call money in the older archive only. Differences in collateral matter.')
    separate('IND_EARLY','US industrial cycle',local(history,'INDPRO'),'USH_IND_ACTIVITY_M',
        note='Modern industrial production versus an older NBER index relative to normal activity. The source definitions differ.')
    for key,name in [('GDPYOY','Real UK growth'),('CPIYOY','British inflation'),('UNEMP','UK unemployment'),
                     ('FISCAL','British fiscal balance')]:
        modern='UK_'+key+'_A'
        if (history/'annual'/(modern+'.csv')).exists():
            separate('UK_'+key,name+' · annual',local(history,modern,'Y'),'BOE_'+key+'_A','pp','Y',
                     {'GDPYOY':'Factor cost in the BoE archive versus modern OECD market prices.',
                      'CPIYOY':'Retrospective historical inflation versus modern national CPI inflation.',
                      'UNEMP':'Early employment reconstructions versus modern OECD unemployment.',
                      'FISCAL':'BoE public sector net lending versus the narrower OECD general government balance.'}[key],True)
    return L


class History:
    """Only the endpoint of the final block is used as the query.

    Every preceding block is a separate series. A start, volatility
    measurement and continuation must all fit inside one contiguous run.
    """
    def __init__(self,lens):
        self.lens=lens
        f=lens.freq
        self.diff=lens.unit!='%'
        self.rv=RV[f]
        self.spacing=SPACING[f]
        self.look=HORIZONS[f][-1]
        self.windows=np.array(WINDOWS[f],dtype=np.int64)
        names=[];blocks=[];periods=[];allow=[]
        limit=-10**8
        for name,z in lens.past:
            z=z.dropna().sort_index()
            assert z.index.is_unique
            periods.extend(z.index); blocks.extend(z.to_numpy())
            allow.extend(z.index>limit)
            names.extend([name]*len(z))
            limit=max(limit,z.index.max())
        x=lens.query.dropna().sort_index()
        self.t=len(periods)+len(x)-1
        self.original=len(periods)
        periods.extend(x.index)
        names.extend(['Current']*len(x))
        blocks.extend(x.to_numpy());allow.extend([False]*len(x))
        self.dates=np.array(periods,dtype='int64')
        self.names=np.array(names)
        self.q=np.array(blocks,float)
        self.seg=np.r_[0,np.cumsum((np.diff(self.dates)>(14 if f=='D' else 1))|
                              (self.names[1:]!=self.names[:-1])|(np.diff(self.dates)<=0))]
        self.run=np.arange(len(periods))-np.searchsorted(self.seg,self.seg)
        self.v=volatility(self.q,self.diff,self.rv,self.seg)
        self.scale=(np.ones(len(self.q)) if self.diff else 100/np.abs(self.q))/self.v
        self.j=np.arange(len(self.q)-self.look)
        j=self.j
        ok=(self.seg[j]==self.seg[j+self.look])&np.isfinite(self.scale[j])&np.array(allow)[j]
        self.valid=j[ok]
        # A current age of w requires that the previous continuation
        # finish strictly before its first period and volatility interval.
        if f=='D':
            self.budget=self.original-self.valid-self.look-2
        else:
            self.budget=self.dates[-1]-self.dates[self.valid+self.look]-1
        self.limits=np.full(len(self.q),-1,dtype=np.int64)
        if np.isfinite(self.scale[-1]):
            idx=self.valid[self.budget>=self.rv]
            self.limits[idx]=np.minimum(np.minimum(self.run[idx],self.run[-1]),self.budget[self.budget>=self.rv])

    def search(self):
        ws=self.windows
        dist=np.full((len(ws),len(self.q),3),np.inf)
        band=np.clip(ws//10,1,5) if self.lens.freq=='D' else np.ones(len(ws),int)
        for b in np.unique(band):
            take=np.flatnonzero(band==b)
            _search(self.q[:,None],self.scale[:,None],self.limits,ws[take],take,int(b),dist)
        return dist

    def pick(self,d):
        pos=[]
        for k in np.argsort(d,kind='stable'):
            if not np.isfinite(d[k]):
                break
            if all(abs((k-p) if self.lens.freq=='D' else (self.dates[k]-self.dates[p]))>=self.spacing for p in pos):
                pos.append(int(k))
                if len(pos)==5:
                    break
        return pos

    def chart(self,j,w,title,history=True):
        n=self.look if history else 0
        ix=slice(j-w,j+n+1)
        q=(self.q[ix]-self.q[j])*self.scale[j]
        f=self.lens.freq
        return chartbook.curve(title,[stamp(v,f) for v in self.dates[ix]],q,w,step=12 if f=='Y' else 1)

    def moves(self,j):
        f=self.lens.freq
        y=self.q[j:j+self.look+1]
        v=(y-y[0])*(1 if self.diff else 100/abs(y[0]))
        dd=y-np.maximum.accumulate(y)
        ru=y-np.minimum.accumulate(y)
        if not self.diff:
            dd=100*dd/np.maximum.accumulate(y)
            ru=100*ru/np.minimum.accumulate(y)
        out={}
        for h in HORIZONS[f]:
            suffix=str(h)+f.lower()
            s=self.v[j]*np.sqrt(h)
            out.update({'through_'+suffix:stamp(self.dates[j+h],f),'next_'+suffix:v[h],
                'vol_'+suffix:v[h]/s,'dd_'+suffix:dd[:h+1].min(),'runup_'+suffix:ru[:h+1].max(),
                'dd_vol_'+suffix:dd[:h+1].min()/s,'runup_vol_'+suffix:ru[:h+1].max()/s})
        return out


def format_native(x,u):
    if u in ('%','bp'):
        return amount(x,u)
    return f'{x:+.2f} {u}'.replace('-','−')


def title_units(unit):
    return {'%':'percent','bp':'basis points','pp':'percentage points','turns':'P/E turns'}[unit]


def play(lens):
    h=History(lens)
    f=lens.freq
    cols=HORIZONS[f]
    prec=PRIMARY[f]
    prices=h.search()
    records=[]
    coverage=[]
    pages=[]
    intervals={'D':'sessions','M':'months','Y':'years'}
    for w,dd in zip(h.windows,prices):
        w=int(w)
        for col,metric in enumerate(METHODS):
            d=dd[:,col]
            chosen=h.pick(d)
            code=f'{lens.key}_{w}{f}_{metric}'
            coverage.append(dict(lens=lens.key,frequency=FREQ[f],window=w,method=metric,
                eligible=np.isfinite(d).sum(),selected=len(chosen),chart_id=code if chosen else '',
                issue='' if chosen else 'Gap or unavailable volatility scale in the required interval'))
            if not chosen:
                continue
            paths=[]
            current=h.chart(h.t,w,'Current',False)
            for rank,i in enumerate(chosen,1):
                assert h.seg[i-max(w,h.rv)]==h.seg[i+h.look]
                assert h.dates[i+h.look]<h.dates[h.t-max(w,h.rv)]
                tr=h.chart(i,w,'#'+str(rank))
                paths.append(tr)
                moves=h.moves(i)
                tr['note']=f'{h.names[i]} · '+', '.join(
                    f'+{b}{f.lower()} '+format_native(moves[f'next_{b}{f.lower()}'],lens.unit) for b in cols)
                records.append(dict(lens=lens.key,frequency=FREQ[f],window=w,method=metric,rank=rank,
                    query_start=current['start'],as_of=current['end'],start=tr['start'],end=tr['end'],
                    source_series=h.names[i],unit=lens.unit,distance=d[i],correlation=1-dd[i,1],
                    vol_rms=dd[i,0],dtw_rms=dd[i,2],z_euclidean=np.sqrt(2*(w+1)*dd[i,1]),
                    local_sd=h.v[i],query_sd=h.v[-1],eligible=np.isfinite(d).sum(),
                    chart_id=code,chart='history_paths.html#'+code,**moves))
            last=f'next_{cols[-1]}{f.lower()}'
            q=[r[last] for r in records[-len(paths):]]
            descriptor='Annual markers are 12 months apart. ' if f=='Y' else ''
            qtxt=' · '.join([f'+{cols[-1]} {intervals[f]}',
                f'{sum(v>0 for v in q)} of {len(q)} higher',f'median {format_native(np.median(q),lens.unit)}',
                f'range {format_native(min(q),lens.unit)} to {format_native(max(q),lens.unit)}'])
            pages.append(chartbook.page(code,lens.title,
                f'{w} {intervals[f]} · {LABELS[metric]} · {title_units(lens.unit)}',
                {'D':'Daily σ','M':'Monthly σ','Y':'Annual σ'}[f],
                current,paths,clock='Sessions from match' if f=='D' else 'Months from match',
                description=qtxt,category='Long history  /  '+FREQ[f],
                foot=descriptor+lens.note+(' Period-end dates are labels for the reference period.' if f!='D' else '')))
    return records,coverage,pages


def summary(allrows,lenses):
    results=[]
    for key,df in allrows.groupby(['lens','window','method'],sort=False):
        a,w,m=key
        f=lenses[a].freq
        for b in HORIZONS[f]:
            suffix=f'{b}{f.lower()}'
            x=df['next_'+suffix]
            z=df['vol_'+suffix]
            results.append(dict(lens=a,frequency=FREQ[f],window=w,method=m,horizon=b,unit=lenses[a].unit,
                               n=len(x),up=(x>0).sum(),down=(x<0).sum(),flat=(x==0).sum(),
                               median=x.median(),low=x.min(),high=x.max(),median_vol=z.median(),
                               low_vol=z.min(),high_vol=z.max(),worst_drawdown=df['dd_'+suffix].min(),
                               best_runup=df['runup_'+suffix].max(),chart=df.chart.iloc[0]))
    return pd.DataFrame(results)


def guide(output,allrows,lenses,finds,pages,cutoff):
    src={p['key']:p for p in pages}
    lines=['# Long histories, observed at their own frequency','']
    def at(a,kind='vol'):
        x=lenses[a]
        return allrows[(allrows.lens==a)&(allrows.method==kind)&(allrows.window==PRIMARY[x.freq])]
    first=at('US_STOCK')
    d=at('DOW')
    u=at('UK_STOCK')
    def results(g,field='next_3m'):
        x=g[field]
        return (f'{(x>0).sum()} of {len(x)} higher, median {format_native(x.median(),g.unit.iloc[0])} '
               f'({format_native(x.min(),g.unit.iloc[0])} to {format_native(x.max(),g.unit.iloc[0])})')
    sh_end=lenses['US_STOCK'].query.index[-1]
    tail=('The Shiller price file and pinned workbook must both support a complete month. '
          f'Their last shared nonprovisional price is {label(sh_end)}. ' if sh_end<serial(cutoff)-1 else '')
    lines.extend([f'**The closest 12-month US equity path ended in {first.end.iloc[0][:7]}.** '
        f'Across the five Shiller comparisons, the next three months were {results(first)}. '
        f'The monthly Dow search starts with {d.end.iloc[0][:7]} and gives {results(d)}. '
        f'Shape alone gives {results(at("US_STOCK","shape"))} for Shiller.','',
        f'**[Download the dated overlays](history_paths.html)** · [Every match](history_matches.csv.gz) · '
        '[Counts, medians and ranges](history_spread.csv.gz) · [Charts by ID](history_charts.csv.gz) · '
        '[Search availability](history_windows.csv) · [Source periods](history_coverage.csv) · [JST global comparison](jst_world.md)','',
        f'Through {cutoff:%d %B %Y, %H:%M UTC}. The upper bound is the most recent completed reference period in each series. {tail}'
        'The calendar dates on a monthly or annual chart identify the end of a reference period, even when it was an average or was published later. '
        'One annual observation spans twelve months on the horizontal axis. The Dow daily view uses the actual trading dates.','',
        f'Each of the {len(pages):,} populated selections has an offline overlay. Open the HTML locally and choose a chart ID. '
        'Tap a date to isolate the path and see each intermediate move. The current line stops at zero. '
        'The plain PNGs below show the primary length. The [independent audit](checks.csv) counts rankings indistinguishable at machine precision. In short histories and stepwise policy series, a near-perfect shape may describe more than one episode.','',
        '![US equity comparisons](charts/US_STOCK.png)','',
        '## Monthly comparisons','',
        'The table uses the prior twelve monthly changes. Each outcome is measured in the matched market or series, '
        'so the early rail and call-money rows describe the historical instruments. Rates are in bp. A positive move in a multiple means a higher valuation.',''])
    for f,head in [('M','months'),('D','sessions'),('Y','years')]:
        if f=='D':
            lines.extend(['','## The Dow before its modern form','',
                'This separate 120-session comparison includes the earlier railway basket and Saturday trading. '
                'The [broad daily atlas](../phase1/wide/analogs_now.md) starts DJI on the industrial series.',''])
        if f=='Y':
            lines.extend(['','## Annual observations','',
                'The dark lines use the last five complete annual changes. Each forward period is a whole year. '
                'These charts describe slower cycles. They cannot identify an entry point within a month.',''])
        b=HORIZONS[f]
        lines.extend([f'|Chart|Library from|Current through|Closest end|+{b[0]} median|+{b[1]} median|+{b[-1]} {head} and range|',
                      '|---|---|---|---|---:|---:|---|'])
        for k,l in lenses.items():
            if l.freq!=f:
                continue
            g=at(k)
            if not len(g):
                lines.append(f'|{l.title}|{label(l.past[0][1].index[0],f)}|{label(l.query.index[-1],f)}|No full comparison|—|—|—|')
                continue
            chartbook.png(src[g.chart_id.iloc[0]],output/'charts'/f'{k}.png')
            fmt=lambda i:format_native(g['next_'+str(i)+f.lower()].median(),l.unit)
            lines.append(f'|[{l.title}](charts/{k}.png)|{label(l.past[0][1].index[0],f)}|{label(l.query.index[-1],f)}|'
                         f'{label(serial(g.end.iloc[0],f),f)}|{fmt(b[0])}|{fmt(b[1])}|{results(g,"next_"+str(b[-1])+f.lower())}|')
    lines.extend(['','## How far the archive reaches','',
        f'For the UK share-price series the nearest twelve-month window ends {u.end.iloc[0][:7]}. '
        'The earliest composite is dominated by a few firms. Today’s comparator is the FTSE 100. '
        'With sterling, coinage, convertibility and fixing conventions matter. A very quiet peg can make the next regime break appear enormous in prior volatility units.','',
        '![British share prices](charts/UK_STOCK.png)','',
        '## Definitions and limits','',
        '- Search every completed month at each width from 3 through 36 months, and every completed year for 3 through 10 years. '
        'The separate Dow daily widths are 20, 60, 120 and 250 sessions. Follow the [daily definitions](../phase1/method.md) for volatility-adjusted RMS, shape and constrained dynamic time warping. '
        'The latter allows a one-period shift on monthly or annual paths. There is no calendar-month filter.',
        '- Use the sample standard deviation of 12 monthly, 5 annual or 60 daily changes at each endpoint. '
        'Prices are relative to the endpoint in %. For yields, inflation, unemployment and multiples use differences in the stated units. '
        'A zero-volatility interval is ineligible. A source that reports the same value for many months may produce few eligible dates.',
        '- The historical continuation ends before both the current comparison and its volatility history. '
        'A gap in reported months or years breaks the path. The daily clock breaks at gaps over 14 days. '
        'Require a minimum gap between endpoints of 12 months, 5 years or 60 sessions. The long lookbacks themselves may overlap.',
        '- A later series, where included, supplies whole paths from its own history only. No comparison crosses a boundary between our separate libraries. The published Dow chain itself includes a vendor link and the 1896 index change described in the US sources. '
        'The coverage table lists each library, including whether later endpoints are eligible. '
        'Published historical composites may contain interpolations or measurement changes. All comparisons are retrospective.',
        '- In the tables, next and vol columns show the signed move in native units and divided by local volatility times the square root of elapsed periods. '
        'The dd and runup columns use the running high and low, including the origin. A suffix of d, m or y identifies the frequency. '
        'The outcome corresponds to the indicated historical series. One annual observation never contributes twelve monthly matches.',
        '- For the [JST comparison](jst_world.md), the annual market total-return convention and de-duplication differ. '
        'The noncommercial data terms and required citations are in [JST sources](jst_sources.md).',
        '', '[BoE millennium](uk_sources.md) · [US, NBER and gold](us_sources.md) · '
        '[Shiller valuation audit](../valuation_notes.md) · [Fiscal clocks](../phase3/fiscal_sources.md) · '
        '[Public input receipts](history_sources.csv.gz) · [Native archive coverage and definitions](catalogue.csv)',''])
    (output/'history.md').write_text('\n'.join(lines))


def zipped(x,p):
    p.write_bytes(gzip.compress(x.to_csv(index=False,float_format='%.10g',lineterminator='\n').encode(),mtime=0))


def build(work,core,wide,history,output,cutoff):
    output.mkdir(exist_ok=True,parents=True)
    data=libraries(work,core,wide,history,cutoff)
    coverage_files=sorted(history.glob('coverage_*.csv'))
    published=pd.concat([pd.read_csv(p,dtype=str).assign(adapter=p.stem) for p in coverage_files],ignore_index=True)
    table(published,output/'catalogue.csv')
    lenses={l.key:l for l in data}
    assert len(lenses)==len(data)
    parts=[];support=[];panels=[];coverage=[]
    for l in data:
        rows,stats,pages=play(l)
        parts.extend(rows);support.extend(stats);panels.extend(pages)
        for i,(src,prices) in enumerate(l.past):
            coverage.append(dict(lens=l.key,description=l.title,frequency=FREQ[l.freq],series=src,
                first=stamp(prices.index[0],l.freq),last=stamp(prices.index[-1],l.freq),n=len(prices),
                min_endpoint_exclusive=stamp(l.past[i-1][1].index[-1],l.freq) if i else '',
                query_first=stamp(l.query.index[0],l.freq),query_last=stamp(l.query.index[-1],l.freq),
                query_n=len(l.query),unit=l.unit,rule=l.note))
        print(l.key,len(rows),len(pages),flush=True)
    frame=pd.DataFrame(parts)
    table(pd.DataFrame(coverage),output/'history_coverage.csv')
    table(pd.DataFrame(support),output/'history_windows.csv')
    zipped(frame,output/'history_matches.csv.gz')
    detail=summary(frame,lenses)
    zipped(detail,output/'history_spread.csv.gz')
    chartbook.save_book(output/'history_paths.html','Archive · historical paths',pages=panels)
    index=[dict(chart_id=p['key'],title=p['title'],rank=i,label=v['label'],start=v['start'],
                end=v['end'],through=v['through'],chart='history_paths.html#'+p['key'])
                for p in panels for i,v in enumerate(p['lines'])]
    zipped(pd.DataFrame(index),output/'history_charts.csv.gz')
    sources=[]
    for file in sorted(history.glob('sources_*.csv'))+[core/'sources_macro.csv']:
        if not file.exists():
            continue
        f=pd.read_csv(file,dtype=str)
        f['capture']=file.stem
        sources.append(f)
    note=json.loads((work/'raw/long/receipt.json').read_text())
    sources.append(pd.DataFrame([dict(note,capture='Shiller prices, inflation and rates')]))
    log=pd.concat(sources,ignore_index=True)
    cols=['capture','series','key','url','retrieved_utc','retrieval_utc','sha256','fetched_utc','status']
    zipped(log[[x for x in cols if x in log]],output/'history_sources.csv.gz')
    guide(output,frame,lenses,detail,panels,cutoff)
    print('Historical paths',len(frame),'chart pages',len(panels))
    return frame
