"""Put the current comparisons on the remaining US session clock.

This is a description of a single current query. It contains no simulated
forecast dates, estimated success probabilities, inference or optimization.
The summary, wider context and severity screens have different denominators.
"""
from __future__ import annotations
from pathlib import Path
import argparse
import json
from urllib.parse import urlencode
import numpy as np
import pandas as pd
import exchange_calendars as xc

from paths import bars
from monthly_paths import fmt
from atlas import table
import chartbook

ANCHORS=('SPX120','BASKET120','DOW120','FULL','FED_HIKE')
EXTRA=('SPX20','SPX60','SPX250','SPXTURN','SHAPE','DTW','BASKET20','BASKET60','BASKET250',
       'BASKETSHAPE','BASKETDTW','NDX120','SOX120','BKX120','SPXEW120','VIX120','USIG120','USHY120',
       'SHILLER12','DOW12','CYCLE','INDUSTRY','LONG','RELEASE','RANK','CORPORATE','EX_VAL','YIELDS',
       'FED_TURN','ECB_HIKE','RETURN','TARIFF')
CASES=('Rebound','Continue','Worse')
TITLES={'Rebound':'Stabilise or rebound','Continue':'Keep falling','Worse':'Much worse'}
ENDPOINTS={'Rebound':'Flat or higher','Continue':'Smaller loss','Worse':'Loss of at least one horizon SD'}
METHODS={'vol':'Volatility','shape':'Shape','dtw':'Time warp'}
PAGE='scenarios.html'


def clock(x,cutoff):
    t=x.index[-1]
    end=(t.to_period('M')+1).to_timestamp('M')
    cal=xc.get_calendar('XNYS')
    sessions=cal.sessions_in_range(t,end)
    if sessions.empty or sessions[0]!=t:
        raise ValueError('Missing NYSE baseline')
    h=len(sessions)-1
    m=int((sessions.to_period('M')==t.to_period('M')).sum()-1)
    daily=x.pct_change(fill_method=None).iloc[-60:].std(ddof=1)*100
    rec=dict(as_of_utc=cutoff.isoformat(),spx_close=t.date().isoformat(),through=sessions[-1].date().isoformat(),
             sessions=h,to_first_month_end=m,first_month_end=sessions[m].date().isoformat(),
             first_five=sessions[5].date().isoformat(),first_ten=sessions[10].date().isoformat(),
             sd_60=daily,one_horizon_sd_pct=daily*np.sqrt(h),
             prior_5=100*(x.iat[-1]/x.iat[-6]-1),prior_20=100*(x.iat[-1]/x.iat[-21]-1),
             from_252_high=100*(x.iat[-1]/x.iloc[-252:].max()-1))
    return rec


def candidates(work,root):
    """Collect source dates before mapping them to a common stock market."""
    one=root/'phase1'
    two=root/'phase2'
    three=root/'phase3'
    four=root/'phase4'
    five=root/'phase5'
    items=[]
    def add(key,label,phase,days,legend,source,granularity='daily',notes=None):
        assert key not in {i['lens'] for i in items}
        for ix,d in enumerate(days):
            src=source if isinstance(source,str) else source[ix]
            name=notes[ix] if notes is not None else ''
            items.append(dict(lens=key,name=label,phase=phase,rank=ix+1,source_date=str(d)[:10],
                original_clock=granularity,ranking=legend,source_plot=src,detail=name))
    # The main selection reproduces the pre-existing 120-session page exactly.
    for multi in (False,True):
        f=pd.read_csv(one/('basket_now.csv' if multi else 'analogs_now.csv'))
        f=f.loc[f.asset.eq('SPX')]
        for (width,how),g in f.groupby(['window','method'],sort=False):
            if how!='vol' and width!='120':
                continue
            if multi and width=='turn':
                continue
            key=(('BASKET' if multi else 'SPX')+width.upper() if how=='vol' else
                 ('BASKET' if multi else '')+how.upper())
            name=('Six markets' if multi else 'SPX')+' · '+width+' · '+METHODS[how].lower()
            g=g.sort_values('rank')
            link=['../phase1/atlas.html#'+urlencode(dict(asset='BASKET · SPX' if multi else 'SPX',
                  window=width,method=how,rank=int(rank))) for rank in g['rank']]
            add(key,name,1,g.end.tolist(),'distance',link,notes=g.backdrop.tolist())
    cover=pd.read_csv(one/'wide'/'coverage.csv').set_index('asset')
    for symbol,title in [('NDX','Nasdaq 100'),('SOX','Semis'),('BKX','Banks'),('SPXEW','Equal weight'),
                         ('VIX','VIX'),('USIG','IG spreads'),('USHY','HY spreads')]:
        p=work/'scans'/symbol/'matches.parquet'
        if not p.exists() or symbol not in cover.index:
            continue
        g=pd.read_parquet(p)
        g=g[g.window.eq(120)&g.method.eq('vol')].sort_values('rank')
        part=next(x for a,b,x in [('A','F','A_F'),('G','N','G_N'),('O','T','O_T'),('U','Z','U_Z')] if a<=symbol[0]<=b)
        link=f'../phase1/wide/paths_{part}.html#{symbol}/120/vol/0'
        add(symbol+'120',title+' · 120',1,g.end.tolist(),'distance',link,
            notes=[f'Input through {cover.at[symbol,"last"]}']*len(g))
    a=pd.read_csv(two/'history_matches.csv.gz',low_memory=False)
    for key,title,sym,width in [('DOW120','Dow · 120','DOW_D',120),('SHILLER12','Shiller · 12 months','US_STOCK',12),
                                 ('DOW12','Dow · 12 months','DOW',12),('REAL12','Real equities · 12 months','US_REAL',12)]:
        g=a[(a.lens==sym)&(a.window==width)&a.method.eq('vol')].sort_values('rank')
        add(key,title,2,g.end.tolist(),'distance',['../phase2/history_paths.html#'+v for v in g.chart_id],
            'daily' if sym=='DOW_D' else 'monthly')
    p=pd.read_csv(three/'panels.csv').set_index('panel')
    a=pd.read_csv(three/'months.csv')
    for key,g in a.groupby('panel',sort=False):
        g=g.sort_values('rank')
        add(key,p.at[key,'label'],3,g.month_end.tolist(),'distance',
            '../phase3/macro_paths.html#'+key+'-SHILLER','monthly',g.backdrop.tolist())
    e=pd.read_csv(four/'event_time.csv')
    e=e[(e.basis=='elapsed_days')&e.asset.eq('SPX')]
    for (bank,event,cohort),g in e.groupby(['clock','event','cohort'],sort=False):
        key=bank.upper()+'_'+{'first_cut':'CUT','first_hike':'HIKE','hawkish':'TURN'}.get(event,event)
        title=bank+' · '+event.replace('_',' ')
        if bank=='US':
            key=('TARIFF' if event=='tariff' else ('RETURN' if cohort=='return' else 'FIRST'))
            title={'RETURN':'Repeat inauguration','FIRST':'First inauguration','TARIFF':'Tariff increase'}[key]
        g=g.sort_values('end_date',ascending=False)
        add(key,title,4,g.end_date.tolist(),'most recent first',['../phase4/event_paths.html#'+u for u in g.chart_id],
            'event',[f'Event {r.anchor_date}, age {r.age_days} calendar days' for r in g.itertuples()])
    b=pd.read_csv(four/'boom_daily.csv')
    b=b.loc[(b.role=='main')&(b.market=='SPX')].drop_duplicates('match').sort_values('match',ascending=False)
    add('BOOM','Investment milestones · SPX',4,b.match.tolist(),'most recent first',
        ['../phase4/'+s for s in b.figure],'event',b.episode_id.tolist())
    q=pd.read_csv(four/'boom_stage.csv').sort_values('match',ascending=False)
    add('BOOMPATH','Investment price dates · SPX',4,
        [(pd.Timestamp(k+'-01')+pd.offsets.MonthEnd()).date() for k in q.closest],'most recent first',
        ['../phase4/'+s for s in q.figure],'monthly',q.episode_id.tolist())
    s=pd.read_csv(five/'seasonal_years.csv')
    s=s.loc[s.asset.eq('SPX')&s.both].sort_values('match',ascending=False)
    add('SEASON','Anniversaries · 5d and 20d down',5,s.match.tolist(),'most recent first',
        [str(k) for k in s.both_chart],'event')
    d=pd.read_csv(one/'divergence_episodes.csv')
    # Historical divergence is a separate counterfactual when the condition is absent.
    for source,key,name in (('futures','NIGHT','ES night vs GBP and EUR'),('daily','DIVERGE','SPX vs GBP and EUR')):
        f=d.loc[d.clock.eq(source)&d.eligible&d.kind.eq('trigger')].sort_values('date',ascending=False)
        add(key,name,1,f.date.tolist(),'most recent first',['../phase1/divergence_paths.html#'+source+'-'+v for v in f.date],
            'event',['Follow SPX from the US close on that date. Separate from synchronized returns.']*len(f))
    return items


def selloffs(x):
    """A conditional history. No selection on a subsequent high, low or close.

    Choose the first qualifying date after a 60-session spacing interval.
    Run the raw and volatility-scaled comparisons independently. Only today's
    loss thresholds enter. If either current lookback is positive, omit both.
    """
    r=x.pct_change(fill_method=None)*100
    r5=x.pct_change(5,fill_method=None)*100
    r20=x.pct_change(20,fill_method=None)*100
    v=r.rolling(60).std()
    rows=[]
    if r5.iat[-1]>=0 or r20.iat[-1]>=0:
        return rows
    for code,label,scale in [('DROP','At least this large a decline',v*0+1),
                             ('SHOCK','At least this severe in own SD',v),
                             ('BOTH','Both raw and scaled losses',v)]:
        a,b=r5/scale,r20/scale
        use=(a<=a.iat[-1])&(b<=b.iat[-1])&(v>0)
        if code=='BOTH':
            use&=(r5<=r5.iat[-1])&(r20<=r20.iat[-1])
        prev=-1000
        n=0
        for i in np.flatnonzero(use):
            if i<prev+60 or i+60>=len(x)-61:
                continue
            prev=i
            n+=1
            rows.append(dict(lens=code,name=label,phase=5,rank=n,source_date=x.index[i].date().isoformat(),
                original_clock='daily',ranking='chronological, 60 sessions apart',source_plot='',
                detail='Both previous 5 and 20 sessions met the current loss thresholds.'))
    return rows


def state(v,threshold):
    return np.where(v>=0,'Rebound',np.where(v<=-threshold,'Worse','Continue'))


def matched(x,items,info):
    h=info['sessions']
    m=info['to_first_month_end']
    rows=[]
    missing=[]
    sd=x.pct_change(fill_method=None).rolling(60).std()*100
    for q in items:
        t=pd.Timestamp(q['source_date'])
        i=int(x.index.searchsorted(t,side='right')-1)
        reason=''
        if i<0 or (t-x.index[i]).days>5:
            reason='No same or preceding SPX close within five days'
        elif i<60 or not np.isfinite(sd.iloc[i]) or sd.iat[i]<=0:
            reason='Less than 60 SPX changes or no valid SD'
        elif i+max(h,20)>=len(x)-61:
            reason='Continuation touches current 60-session path'
        elif x.index[i-60:i+max(h,20)+1].to_series().diff().dt.days.max()>14:
            reason='Break in SPX observations'
        if reason:
            missing.append(dict(q,reason=reason))
            continue
        day=x.index[i]
        # +20 remains a fixed comparison in the CSV, even if a short
        # exchange month ends earlier. All paths and cases stop at h.
        raw=x.iloc[i:i+max(h,20)+1].to_numpy()
        prices=raw[:h+1]
        path=(raw/raw[0]-1)*100
        scale=float(sd.iloc[i])*np.sqrt(h)
        terminal=float(path[h])
        end=state(terminal,scale).item()
        c=path[:h+1]
        worst_i=int(np.argmin(c))
        peak_i=int(np.argmax(c))
        down=100*(prices/np.maximum.accumulate(prices)-1)
        up=100*(prices/np.minimum.accumulate(prices)-1)
        r5=100*(x.iat[i]/x.iat[i-5]-1)
        r20=100*(x.iat[i]/x.iat[i-20]-1)
        raw_hit=(r5<=info['prior_5']) and (r20<=info['prior_20'])
        scaled_hit=((r5/sd.iat[i]<=info['prior_5']/info['sd_60']) and
                    (r20/sd.iat[i]<=info['prior_20']/info['sd_60']))
        rows.append(dict(**q,meets_raw=raw_hit,meets_scaled=scaled_hit,session=i,match=day.date().isoformat(),
            match_offset_days=(t-day).days,prior_5=r5,prior_20=r20,prior_both_down=bool(max(r5,r20)<0),
            daily_sd=sd.iloc[i],horizon_sd=scale,through=x.index[i+h].date().isoformat(),
            first_end=path[m],next_month=100*(prices[-1]/prices[m]-1),
            next_1=path[1],next_3=path[3],next_5=path[5],next_10=path[10],next_20=path[20],
            final=terminal,final_sd=terminal/scale,after_5=100*(prices[-1]/prices[5]-1),
            min_pct=c.min(),min_session=worst_i,max_pct=c.max(),max_session=peak_i,
            max_dd=down.min(),run_up=up.max(),deep_dip=bool(c.min()<=-scale),
            scenario=end,at_5pct=state(terminal,5).item()))
    y=pd.DataFrame(rows)
    return y,pd.DataFrame(missing)


def subset(y,lenses):
    """Round-robin source rank, then listed lens order. No outcomes inspected."""
    order={k:i for i,k in enumerate(lenses)}
    eligible=y[y.lens.isin(order)].copy()
    eligible['order']=eligible.lens.map(order)
    eligible=eligible.sort_values(['rank','order'],kind='stable')
    result=pd.Series('',index=y.index,dtype=object)
    chosen={}
    for r in eligible.itertuples():
        dupe=next((j for j in chosen if abs(j-r.session)<60),None)
        if dupe is not None:
            result.at[r.Index]='Near '+chosen[dupe]
        else:
            result.at[r.Index]='Keep'
            chosen[r.session]=r.match
    return result


def summaries(y):
    answer=[]
    for code,g in y.groupby('lens',sort=False):
        answer.append(summarize(code,g.name.iloc[0],g))
    for code,label,select in collections(y):
        if select.any():
            line=summarize(code,label,y.loc[select])
            line['first_page']=PAGE+'#'+code+'-1'
            answer.append(line)
    return pd.DataFrame(answer)


def collections(y):
    return [('CORE','Five reference comparisons',y.core.eq('Keep')),
      ('CORE_WEAK','Core · down 5 and 20 days',y.core.eq('Keep')&y.prior_both_down),
      ('EXTENDED','Wider comparison',y.wider.eq('Keep')),
      ('EXTENDED_WEAK','Wider · down 5 and 20 days',y.wider.eq('Keep')&y.prior_both_down)]


def summarize(key,title,g):
    return dict(lens=key,name=title,n=len(g),rebound=g.scenario.eq('Rebound').sum(),
          continue_down=g.scenario.eq('Continue').sum(),worse=g.scenario.eq('Worse').sum(),
          severe_excursion=g.deep_dip.sum(),recovered=((g.deep_dip)&g.scenario.eq('Rebound')).sum(),
          same_5_20_direction=g.prior_both_down.sum(),meets_raw=g.meets_raw.sum(),meets_scaled=g.meets_scaled.sum(),
          meets_both=(g.meets_raw&g.meets_scaled).sum(),median_5=g.next_5.median(),median_10=g.next_10.median(),
          median_20=g.next_20.median(),median_first_month_end=g.first_end.median(),median_second=g.next_month.median(),
          median=g.final.median(),low=g.final.min(),high=g.final.max(),median_trough=g.min_pct.median(),
          median_dd=g.max_dd.median(),worse_at_5pct=g.at_5pct.eq('Worse').sum(),first_page=g.figure.iloc[0])


def slices(g,n=5):
    for i in range(0,len(g),n):
        yield g.iloc[i:i+n]


def price_curve(x,i,h,label,elapsed,note=''):
    s=x.iloc[i-60:i+h+1]
    z=100*(s.to_numpy()/x.iat[i]-1)
    t=(s.index-x.index[i]).days.to_numpy()/(365.2425/12) if elapsed else None
    return chartbook.curve(label,s.index,z,60,x=t,note=note)


def render(x,y,info,out):
    """Every occurrence gets a dated continuation on the same SPX basis."""
    pages=[]
    y['figure']=''
    y['slot']=0
    h=info['sessions']
    titles=TITLES if max(info['prior_5'],info['prior_20'])<0 else ENDPOINTS
    for lens,g in y.groupby('lens',sort=False):
        elapsed=g.original_clock.iloc[0]!='daily'
        for pos,chunk in enumerate(slices(g),1):
            key=f'{lens}-{pos}'
            today=price_curve(x,len(x)-1,0,'Current',elapsed)
            lines=[]
            for slot,r in enumerate(chunk.itertuples(),1):
                lines.append(price_curve(x,r.session,h,'#'+str(r.rank),elapsed,titles[r.scenario]+' · '+r.detail))
                y.at[r.Index,'figure']=PAGE+'#'+key
                y.at[r.Index,'slot']=slot
                if not r.source_plot:
                    y.at[r.Index,'source_plot']=PAGE+'#'+key
            page=chartbook.page(key,g.name.iloc[0],
                f'Each SPX path starts 60 sessions before the match. History continues {h} sessions.', 'SPX price change (%)',today,
                lines,category='Scenario set · '+lens,clock='Months from comparison' if elapsed else 'US sessions from comparison',
                description=' · '.join(f'#{r.rank} {r.match} {fmt(r.final)}' for r in chunk.itertuples()),
                foot='The black path ends at the current close. Forward changes use US index closes and can differ from the original market.')
            pages.append(page)
            if (lens in ANCHORS or lens in ('SHOCK','DROP','BOTH','SHAPE','DTW','RETURN')) and pos==1:
                chartbook.png(page,out/'scenario_charts'/(key+'.png'))
    assert y.figure.ne('').all()
    for group,title,mask in collections(y):
        g=y.loc[mask].sort_values('match',ascending=False)
        for pos,chunk in enumerate(slices(g),1):
            key=f'{group}-{pos}'
            today=price_curve(x,len(x)-1,0,'Current',True)
            lines=[price_curve(x,r.session,h,r.lens,True,r.name+' · '+r.detail) for r in chunk.itertuples()]
            pages.append(chartbook.page(key,title,
                f'{len(g)} different dates, at least 60 sessions apart. Page {pos} of {(len(g)+4)//5}.',
                'SPX price change (%)',today,lines,clock='Months from comparison',category='Combined · '+group,
                foot=f'The zero date is the SPX close on or before the original match. Lines continue for {h} US sessions.'))
    y['case_plot']=''
    for case in CASES:
        g=y[y.core.eq('Keep')&y.scenario.eq(case)].sort_values('match',ascending=False)
        for j,chunk in enumerate(slices(g),1):
            key=f'Core-{case}-{j}'
            now=price_curve(x,len(x)-1,0,'Current',True)
            lines=[price_curve(x,r.session,h,r.lens,True,r.name) for r in chunk.itertuples()]
            page=chartbook.page(key,titles[case],f'{len(g)} distinct dates in this group. Page {j} of {(len(g)+4)//5}.',
                'SPX price change (%)',now,lines,category='Scenario · core',clock='Months from comparison',
                foot=f'Classified by SPX after {h} US sessions. Histories grouped by their realised outcome are not independent forecasts.')
            pages.append(page)
            chartbook.png(page,out/'scenario_charts'/(key+'.png'))
            y.loc[chunk.index,'case_plot']=PAGE+'#'+key
    chartbook.save_book(out/PAGE,'SPX · paths through the next month',pages=pages)
    chartbook.write_index(out/'scenario_charts.csv',pages,PAGE)
    return y,len(pages)


def build(work,output,cutoff):
    x=bars(work/'core','SPX')
    info=clock(x,cutoff)
    raw=candidates(work,output.parent)+selloffs(x)
    y,gaps=matched(x,raw,info)
    y['core']=subset(y,ANCHORS)
    y['wider']=subset(y,ANCHORS+EXTRA)
    y,n=render(x,y,info,output)
    sums=summaries(y)
    for k,d in [('scenarios',y),('scenario_summary',sums),('scenario_exclusions',gaps)]:
        table(d,output/(k+'.csv'),'%.12g')
    info.update(core_lenses=ANCHORS,additional_lenses=EXTRA,rows=len(y),excluded=len(gaps),pages=n)
    (output/'clock.json').write_text(json.dumps(info,indent=2,sort_keys=True)+'\n')
    print('Daily comparisons',len(y),'on',y.match.nunique(),'dates in',n,'pages. Core',(y.core=='Keep').sum(),
          'extended',(y.wider=='Keep').sum(), 'horizon',info['sessions'])
    return y,sums,info


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('--output',type=Path,default=Path(__file__).resolve().parents[1]/'phase5')
    a=p.parse_args()
    build(a.work,a.output,pd.Timestamp((a.work/'core/as_of.txt').read_text().strip()))
