"""Historical investment clocks. Selection is by cited milestone, never by subsequent returns.

Month ends identify periods, not fictional observations on a known day.
The companion daily views use the first full close after a dated event or
the last close in a named month. Do not substitute a national index for a firm.
"""
from __future__ import annotations
import argparse
from dataclasses import dataclass
from pathlib import Path
import shutil
import numpy as np
import pandas as pd

from archives import serial,stamp,local,numbered
from atlas import table
from paths import bars
from monthly_paths import Monthly,markets,file_series,fmt
import chartbook

BOOK='boom_paths.html'
DAYBOOK='boom_sessions.html'
M=(1,3,6,12,24,36)
H=(5,10,20,30,60)
NAMES=dict(UK_RAIL='Britain · rail',US_RAIL='US · rail',US_POWER_AUTO='US · power and autos',
    US_RADIO='US · radio',JP_PROPERTY='Japan · property',US_TELECOM='US · telecoms',
    CN_INFRA='China · infrastructure',US_SHALE='US · shale')
ROLE={'main':0,'secondary':1,'context':2}


@dataclass(frozen=True)
class Axis:
    market:str
    now:str
    group:str
    note:str

def axis(past,group,note='',now=None):
    return Axis(past,now or past,group,note)


def clocks():
    """The first listed path is the cover for the group. Different roles are explicit."""
    usd=axis('USDGBP_M','FX','Dollars measured in sterling, monthly. Gold convertibility and pegs matter.')
    pound=axis('GBPUSD_M','FX','Sterling measured in dollars. Changes in the gold regime matter.')
    ai=axis('SPX','US stocks')
    corp=[axis('GZ_SPREAD','Credit','Estimated broad corporate spread, revised.'),
          axis('EBP','Risk premium','Estimated excess premium, same corporate sample.'),
          axis('CP_GOV','Funding','Financial paper less bills. Instrument changes before the modern series.')]
    valuation=[axis('CAPE','Valuation','Composite US earnings, including interpolation.'),
               axis('EARN','Earnings','Reported US index earnings, historically interpolated.')]
    power=[axis('DOW','Equity','Dow industrials. Same broad window for both single-company stories.'),
           axis('SHILLER','US average','Monthly composite price.'),
           axis('SPX','US stocks','Early S&P predecessor. Short initial window where necessary.'),
           axis('US_RAIL_GOV_M','Credit','Rail bond yield less callable Treasuries vs modern US corporate spread. Tax and term effects differ.','GZ_SPREAD'),
           axis('RAIL_GOV','Credit check','Alternative drift-adjusted historical yield gap.','GZ_SPREAD'),
           axis('CP_GOV','Funding','Paper less short government paper. Tenors change.'),
           axis('US_LONG_M','Rates','Callable Treasuries vs current US constant maturity.','US10Y'),
           axis('USH_CALL_M','Money market','Call money vs effective fed funds. Collateral differs.','EFFR'),
           usd,*valuation]
    return dict(
        UK_RAIL=[axis('BOE_SHARES_M','Equity','Historical British shares vs FTSE 100. No isolated railway portfolio here.','FTSE'),
                 axis('UK_DISC_BANK_M','Funding','Prime bill discount less Bank Rate vs US financial paper less bills. Different currencies and benchmarks.','CP_GOV'),
                 axis('BOE_CONSOL_M','Rates','Consols vs 10Y gilt. Duration and tax treatment differ.','UK10Y'),
                 axis('BOE_BANK_M','Policy','Month-end Bank Rate and predecessor settings.','BANK'),
                 pound],
        US_RAIL=[axis('USH_RAIL_SHARES_M','Equity','US railroad shares vs Dow transports. Sector mix differs.','DJT'),
                 axis('SHILLER','US average','Monthly stock composite. First year has a shorter lead-in.'),
                 axis('USH_RAIL_BONDS_M','Credit','Rail bond price vs LQD price. Includes interest rate exposure.','LQD'),
                 axis('US_RAIL_RAW_M','Bond yield','Long rail yield vs Treasury plus GZ spread. Maturity and instruments differ.','CORP_YIELD'),
                 axis('US_CP_RAIL_M','Funding','Paper less rail yield vs AA paper less synthetic corporate yield. Mixed maturities.','CP_CORP'),
                 axis('LONG','Rates','Monthly long government rate, instrument changes.'),
                 axis('USH_CALL_M','Money market','Call money vs effective fed funds.','EFFR'),
                 usd,axis('BOE_SHARES_M','London only','British shares in the capital-exporting market. No inference on US railway returns.','FTSE'),
                 axis('BOE_CONSOL_M','London rates','Overseas funding backdrop. Historical consols vs 10Y gilt.','UK10Y')],
        US_POWER_AUTO=power,US_RADIO=power,
        JP_PROPERTY=[axis('N225','Equity','Nikkei 225 in yen.'),
            axis('JP_CD_TBILL_M','Funding','Japan bank CD less bill vs US AA financial paper less bill. Historical tenors vary.','CP_GOV'),
            axis('JP10Y','Rates','Japanese government bonds, including an MOF historical backfill.'),
            axis('JP_CALL_M','Money market','Overnight money. Monthly average.'),
            axis('JP_DISCOUNT_M','Policy proxy','Historical discount rate vs current call money. This switch limits comparability.','JP_CALL_M'),
            axis('USDJPY_M','FX','JPY per dollar. BIS period end, independent of the daily NY close series.'),
            ai,*corp[:1],axis('US10Y','US rates'),axis('DXY','Dollar')],
        US_TELECOM=[axis('NDX','Equity','Technology-heavy Nasdaq 100, which includes industries outside telecoms.'),
            ai,axis('SOX','Semis'),axis('BKX','Banks'),*corp,axis('US10Y','Rates'),axis('US2Y10Y','Curve'),
            axis('DXY','FX'),axis('VIX','Implied vol'),*valuation],
        CN_INFRA=[axis('SHCOMP','Equity','Shanghai Composite in yuan.'),
            axis('HSCEI','Offshore','Hong Kong listed Chinese shares.'),
            axis('CN3M_IB_M','Funding','Interbank rate. No standalone corporate or government spread.'),
            axis('CN_REPO7_M','Funding check','Historical secured seven-day repo vs current three-month interbank. Different tenor and collateral.','CN3M_IB_M'),
            axis('CN1Y_LOAN_M','Rates','One-year benchmark. Loan prime rate now, earlier administrated lending rate.'),
            axis('CN10Y_M','Bond rate','Long government yield coverage may start after the event.'),
            axis('USDCNY_M','FX','CNY per dollar. Onshore period-end cross, separate from CNH and central parity.'),
            ai,axis('COPPER','Industrial metals'),axis('AUDUSD','Australia'),axis('DXY','Dollar'),
            *corp[:1],axis('US10Y','US rates')],
        US_SHALE=[axis('XOP','Equity','Exploration and production fund, including conventional energy. Price basis.'),
            ai,axis('XLE','Energy'),axis('WTI','Oil'),axis('BRENT','Brent'),*corp,
            axis('HYG','HY price'),axis('LQD','IG price'),axis('US10Y','Rates'),axis('US2Y10Y','Curve'),
            axis('DXY','FX'),*valuation])


def library(work,cutoff):
    m=markets(work,cutoff)
    # The Shanghai exchange may shut for over a calendar week at Lunar New
    # Year. Admit a later-than-usual gap only at an independently verified
    # last trading session. Do not project any observations through closure.
    import exchange_calendars as xc
    sh=m['SHCOMP']
    relaxed=Monthly.market('SHCOMP',sh.label,'%',bars(work/'wide','SHCOMP'),cutoff,max_days=14)
    x=xc.get_calendar('XSHG',start=min(sh.dates.values()))
    supplemental={}
    for j in sorted(set(relaxed.dates)-set(sh.dates)):
        end=pd.Timestamp(stamp(j))
        if x.first_session<=end<=x.last_session and x.date_to_session(end,direction='previous')==pd.Timestamp(relaxed.dates[j]):
            supplemental[j]=relaxed.dates[j]
    keep=sorted(set(sh.dates)|set(supplemental))
    m['SHCOMP']=Monthly(sh.code,sh.label,sh.unit,relaxed.values.loc[keep],{**sh.dates,**supplemental},
        'Shanghai last close. Long holidays verified against XSHG.')
    hist=work/'history'
    def ref(k,title,unit,x,convention):
        m[k]=Monthly.reference(k,title,unit,x,convention)
    def read(root,k):
        return numbered(file_series(root/(k+'.csv')))
    meta=pd.read_csv(hist/'boom_extra/metadata.csv')
    labels=dict(USDCNY_M='USD/CNY',USDJPY_M='USD/JPY',GBPUSD_M='GBP/USD',
      JP_DISCOUNT_M='BoJ discount rate',CN_REPO7_M='Seven-day repo',CN1Y_LOAN_M='China 1Y loan rate',CN3M_IB_M='China 3M interbank',CN10Y_M='China 10Y',
      UK_DISC_BANK_M='Bill less Bank Rate',US_CP_RAIL_M='Paper less rail yield',
      US_RAIL_RAW_M='Long rail yield',US_LONG_M='US long Treasuries',JP_CALL_M='Japan call rate',
      JP_CD_TBILL_M='Japan CD less bill',US_RAIL_GOV_M='Rail credit gap')
    for r in meta.itertuples():
        ref(r.asset,labels.get(r.asset,r.name),r.unit,read(hist/'boom_extra',r.asset),r.warning)
    ref('USDGBP_M','USD in sterling','%',1/m['GBPUSD_M'].values,'BIS average GBP per USD')
    for k,title,u in [('BOE_SHARES_M','British shares','%'),('BOE_CONSOL_M','Consol yield','bp'),
        ('BOE_BANK_M','Bank Rate','bp'),('USH_RAIL_SHARES_M','US rail shares','%'),
        ('USH_RAIL_BONDS_M','US rail bonds','%'),('USH_CALL_M','Call money','bp')]:
        ref(k,title,u,local(hist,k),'BoE monthly history' if k.startswith('BOE') else 'NBER Macrohistory')
    ref('RAIL_GOV','Adjusted rail gap','bp',read(hist/'macro_extra','RAIL_GOV'),'NBER monthly reference')
    r=pd.read_csv(work/'core/policy_extra.csv').query("bank=='BoE'").copy()
    b=numbered(r.assign(month=r.date.str[:7]).drop_duplicates('month',keep='last').set_index('month').rate*100)
    b=b.reindex(range(b.index[0],serial(cutoff))).ffill()
    ref('BANK','Bank Rate','bp',b,'Effective setting at month end')
    def mean(k):
        a=pd.read_csv(work/('core/macro/'+k+'.csv')).dropna(subset=['value'])
        return 100*numbered(a.set_index('reference').value)
    ref('EFFR','Effective funds','bp',mean('funds'),'H.15 completed monthly mean, lagged')
    nominal=mean('nominal10')
    corporate=(nominal+m['GZ_SPREAD'].values).dropna()
    ref('CORP_YIELD','10Y plus GZ','bp',corporate,'Illustrative synthetic yield. No matched maturity.')
    cp=work/'funding/daily/AA_CP_BILL_3M.csv'
    if cp.exists():
        # Derive the actual paper rate, not the CP-bill premium, for the cross-tenor comparison.
        import funding
        raw=work/'raw/macro/additional/raw/H15.zip'
        a=funding._h15(raw.read_bytes())['CP']
        month=a.groupby(a.index.to_period('M')).mean()*100
        paper=numbered(month)
        ref('CP_CORP','Paper less credit yield','bp',(paper-corporate).dropna(),'Paper less 10Y plus GZ. Mixed tenor gap.')
    return m,meta


def periods(anchors):
    a=anchors.copy()
    def end(r):
        if r.frequency=='year':
            return r.period+'-12'
        if r.frequency=='quarter':
            return str(pd.Period(r.period,freq='Q').asfreq('M','end'))
        return r.period[:7]
    a['month']=[end(r) for r in a.itertuples()]
    a['tag']=a.marker_id.str.rsplit('_',n=1).str[-1]
    a['order']=a.role.map(ROLE)
    assert a.order.notna().all() and a.marker_id.is_unique
    a['year_precision']=a.frequency.eq('year')
    return a.sort_values(['order','period','marker_id'],kind='stable')


def leg(src,r,pre=24):
    j=serial(r.month)
    if j not in src.values:
        return None
    for h in reversed(M):
        if h<6:
            continue
        a=src.path(j,pre,h,min_pre=2,label='Main' if r.role=='main' else r.tag[:12],
                  note=r.period+' · '+r.marker,allow_gaps=False)
        if a:
            return a
    return None


def chunks(lst,n):
    for i in range(0,len(lst),n):
        yield lst[i:i+n]


def monthly_book(work,out,cutoff,anchors):
    mk,meta=library(work,cutoff)
    table(meta,out/'boom_inputs.csv')
    axes=clocks()
    pages=[]
    rows=[]
    gaps=[]
    covers={}
    for eid,name in NAMES.items():
        events=anchors.loc[anchors.episode_id==eid]
        for line in axes[eid]:
            a=mk.get(line.market)
            b=mk.get(line.now)
            now=b.path(pre=24,min_pre=6) if b else None
            if b and b.last is not None and b.last<serial(cutoff)-4:
                now=None
            if a and b:
                assert a.unit==b.unit,(line,a.unit,b.unit)
            matches=[]
            for r in events.itertuples():
                reason=None
                if now is None:
                    reason='no contemporary comparator'
                elif a is None or serial(r.month) not in a.values:
                    reason='no measurement in marker month'
                else:
                    s=leg(a,r)
                    if s is None:
                        reason='no contiguous lead-in or six-month continuation'
                    elif serial(s.dates[-1])>=serial(now.dates[0]):
                        reason='touches current history'
                    else:
                        matches.append((r,s))
                if reason:
                    gaps.append(dict(episode_id=eid,marker_id=r.marker_id,period=r.period,series=line.market,
                        category=line.group,reason=reason))
            for i,chunk in enumerate(chunks(matches,5),1):
                key=f'{eid}-{a.code}-{i}'
                current_title=b.label if a.code!=b.code else 'same series'
                title=f'{name} · {a.label}'
                sub=f'The current line uses {current_title}. Historical markers shown · {len(chunk)}.'
                if a.code==b.code:
                    sub=f'The current line uses the same market. Historical markers shown · {len(chunk)}.'
                desc=' | '.join(f'{r.period} · {r.marker}' for r,s in chunk)
                pg=chartbook.page(key,title,sub,
                    {'%':'Change from match (%)','bp':'Change from match (bp)','vol pts':'Change (vol pts)',
                     'turns':'Change in multiple'}.get(a.unit,a.unit),
                    now.line,[s.line for r,s in chunk],clock='Months from the marker month',
                    category=name,description=desc,foot=line.note or 'Last close or reference month. Zero is the end of the marker month.')
                pages.append(pg)
                for slot,(r,s) in enumerate(chunk,1):
                    y=s.summary(M)
                    if line.group=='Equity' and r.role=='main':
                        covers[eid]=pg
                    rows.append(dict(episode_id=eid,marker_id=r.marker_id,role=r.role,period=r.period,
                        marker=r.marker,precision=r.frequency,marker_month=r.month,category=line.group,**y,
                        current_asset=b.code,current_market=b.label,current_start=now.line['start'],
                        current_end=now.line['end'],notes=line.note,chart=key,slot=slot,figure=BOOK+'#'+key))
    assert set(covers)==set(NAMES),set(NAMES)-set(covers)
    for k,p in covers.items():
        chartbook.png(p,out/'boom_charts'/(k+'.png'))
    # All main national/sector histories against the same current US line.
    cross=[]
    for eid in NAMES:
        if eid=='US_RADIO':
            continue
        v=covers[eid]['lines'][1]
        label=mk[axes[eid][0].market].label
        cross.append((eid,dict(v,label={'UK_RAIL':'UK shares','US_RAIL':'US rail','US_POWER_AUTO':'Dow',
            'JP_PROPERTY':'Nikkei','US_TELECOM':'Nasdaq 100','CN_INFRA':'Shanghai','US_SHALE':'US E&P'}[eid],
            note=label+' · '+v['note'])))
    for i,c in enumerate(chunks(cross,4),1):
        p=chartbook.page('cross-'+str(i),'Investment milestones',
            'SPX today versus earlier equity markets. GM and RCA share one Dow comparison.',
            'Change from match (%)',mk['SPX'].path(pre=24).line,[v for eid,v in c],
            category='Capital spending',clock='Months from the marker month',
            foot='Local price returns, different markets. Endpoints include highs selected with hindsight. Individual histories overlap.')
        pages.append(p)
        chartbook.png(p,out/'boom_charts'/('cross-'+str(i)+'.png'))
    chartbook.save_book(out/BOOK,'Capital spending · markets',pages=pages)
    chartbook.write_index(out/'boom_chart_map.csv',pages,BOOK)
    y=pd.DataFrame(rows)
    table(y,out/'boom_outcomes.csv','%.12g')
    table(pd.DataFrame(gaps),out/'boom_gaps.csv')
    return y,pages,mk


def traded(work):
    """Use only identifiable exchange observations here, never a monthly synthetic close."""
    ans={}
    for key in ('SPX','NDX','SOX','N225','JP10Y','SHCOMP','HSCEI','DXY','XOP','XLE','BKX','US10Y','US2Y',
                'US2Y10Y','VIX','WTI','BRENT','HYG','LQD','COPPER','AUDUSD'):
        src=next((root for root in (work/'core',work/'wide') if (root/f'bars/{key}.csv').exists()),None)
        if src:
            x=bars(src,key)
            if len(x)>180:
                ans[key]=x
    d=local(work/'history','USH_DOW_D','D')
    d.index=pd.to_datetime([stamp(i,'D') for i in d.index])
    ans['DOW']=d
    return ans


def close_index(r,s):
    if r.precision=='day':
        date=pd.Timestamp(r.period)
        i=s.index.searchsorted(date,side='right')
        return int(i) if i<len(s) and (s.index[i]-date).days<=10 else None
    d=pd.Timestamp(r.marker_month+'-01')+pd.offsets.MonthEnd(0)
    i=s.index.searchsorted(d,side='right')-1
    return int(i) if i>=0 and (d-s.index[i]).days<=10 else None


def daily_segment(s,i,label,unit,post=60):
    before=min(i,120)
    if before<30 or i+post>=len(s):
        return None,None
    x=s.iloc[i-before:i+post+1]
    if x.index.to_series().diff().dt.days.max()>14:
        return None,None
    v=x.to_numpy()
    z=v-v[before]
    changes=np.diff(v[:before+1])
    if unit=='%':
        if np.any(v[:before+1]==0):
            return None,None
        z=100*z/abs(v[before])
        changes=100*changes/abs(v[:before])
    sigma=np.std(changes[-60:],ddof=1)
    offsets=(x.index-s.index[i]).days.to_numpy()/(365.2425/12)
    line=chartbook.curve(label,x.index,z,before,x=offsets)
    out=dict(start=line['start'],match=line['end'],through=line['through'],pre_sessions=before,unit=unit,
             frequency='daily',sd_observations=min(before,60),daily_sd=sigma)
    if post:
        u=z[before:]
        levels=v[before:]
        for h in H:
            a=levels[:h+1]
            peak=np.maximum.accumulate(a)
            low=np.minimum.accumulate(a)
            fall=a-peak
            rise=a-low
            if unit=='%':
                fall=100*fall/abs(peak)
                rise=100*rise/abs(low)
            out.update({f'next_{h}d':u[h],f'sd_{h}d':u[h]/sigma if sigma>0 else np.nan,
                        f'end_{h}d':x.index[before+h].date().isoformat(),f'trough_{h}d':np.min(u[:h+1]),
                        f'peak_{h}d':np.max(u[:h+1]),f'drawdown_{h}d':fall.min(),f'runup_{h}d':rise.max()})
    return line,out


def daily_book(work,out,y,mk):
    px=traded(work)
    rows=[]
    pages=[]
    for (eid,key),group in y.groupby(['episode_id','asset'],sort=False):
        if key not in px:
            continue
        s=px[key]
        unit=mk[key].unit
        now,_=daily_segment(s,len(s)-1,'Current',unit,0)
        if now is None:
            continue
        old=[]
        for r in group.itertuples():
            i=close_index(r,s)
            if i is None or i+60>=len(s)-121:
                continue
            l,d=daily_segment(s,i,'Main' if r.role=='main' else r.marker_id.split('_')[-1][:12],unit)
            if l is None:
                continue
            l['note']=f'{r.period} · {r.marker}'
            old.append((r,l,d))
        for k,chunk in enumerate(chunks(old,5),1):
            pid=f'{eid}-{key}-d{k}'
            p=chartbook.page(pid,NAMES[eid]+' · '+mk[key].label,
                'Session closes. Prices continue for 60 sessions after the comparison.',
                'Move from match ('+unit+')',now,[l for r,l,d in chunk],clock='Months from the matched close',
                category='Investment · sessions',
                description=' | '.join(l['note'] for r,l,d in chunk),
                foot='First close strictly after a dated marker. Coarser markers use the last close of the period. Day gaps retain calendar spacing.')
            pages.append(p)
            for slot,(r,l,d) in enumerate(chunk,1):
                rows.append(dict(episode_id=eid,marker_id=r.marker_id,role=r.role,period=r.period,
                    precision=r.precision,marker=r.marker,market=key,category=r.category,
                    **d,chart=pid,slot=slot,figure=DAYBOOK+'#'+pid))
                if r.category=='Equity' and r.role=='main':
                    chartbook.png(p,out/'boom_charts'/(eid+'_daily.png'))
    chartbook.save_book(out/DAYBOOK,'Capital spending · daily detail',pages=pages)
    chartbook.write_index(out/'boom_daily_map.csv',pages,DAYBOOK)
    ans=pd.DataFrame(rows)
    table(ans,out/'boom_daily.csv','%.12g')
    return ans,pages


# The first spans come from the requested decade/episode. The Japanese
# starting phase and the UK speculative decade are supported by the cited
# evidence. Matching inside each span is a distinct counterpoint to dating a high.
SPANS={'UK_RAIL':(1840,1849),'US_RAIL':(1840,1879),'US_POWER_AUTO':(1920,1929),
       'US_RADIO':(1920,1929),'JP_PROPERTY':(1985,1989),'US_TELECOM':(1995,2002),
       'CN_INFRA':(2009,2013),'US_SHALE':(2010,2015)}


def stage_book(work,out,mk,y):
    """Does the path identify the curated high? One common US reference.

    A full 12-change path precedes the match. All complete months are ranked.
    Forward eligibility is fixed at 36 months. No valuation data choose a date.
    """
    primary=y[(y.role=='main')&(y.category=='Equity')].set_index('episode_id')
    live=mk['SPX']
    current=live.path(pre=12)
    pages=[]
    ledger=[]
    chosen=[]
    outcomes=[]
    for eid,(first,last) in SPANS.items():
        if eid=='US_RADIO':
            continue
        cover=primary.loc[eid]
        asset=cover.asset
        src=mk[asset]
        possible=[]
        for i in range(12*first,12*(last+1)):
            series=src.path(i,pre=12,post=36)
            value=np.nan
            if series and np.isfinite(series.sigma):
                offset=series.z[:13]/series.sigma-current.z/current.sigma
                value=float(np.sqrt(np.mean(offset**2)))
                possible.append((value,i,series))
            ledger.append(dict(episode_id=eid,market=asset,month=stamp(i)[:7],distance=value))
        if not possible:
            raise ValueError('No valid stage for '+eid)
        value,j,history=min(possible,key=lambda a:(a[0],a[1]))
        gaps=serial(cover.match)
        anchored=src.path(gaps,pre=12,post=36)
        if not anchored:
            raise ValueError('Missing milestone '+eid)
        def render(a,label):
            return chartbook.curve(label,a.dates,a.z/a.sigma,a.m,
                note=src.label if label!='Current' else 'SPX')
        now=render(current,'Current')
        past=[render(history,'Closest')]
        if gaps!=j:
            past.append(render(anchored,'Marker'))
        page=chartbook.page(eid,NAMES[eid]+' · two clocks',
            f'SPX today against {src.label}. Compare the price match with the dated milestone.',
            'Move in pre-match monthly SD',now,past,clock='Months from comparison',
            category='Stage and price',description=f'{first}–{last}. '+cover.marker,
            foot='One historical cycle. The nearest path and the dated milestone can lie at very different stages.')
        pages.append(page)
        chartbook.png(page,out/'boom_charts'/('stage_'+eid+'.png'))
        marker_dist=float(np.sqrt(np.mean((anchored.z[:13]/anchored.sigma-current.z/current.sigma)**2)))
        chosen.append(dict(episode_id=eid,start_year=first,end_year=last,market=asset,current=live.code,
            eligible=len(possible),closest=stamp(j)[:7],distance=value,marker=cover.marker_month,
            months_from_marker=j-gaps,marker_distance=marker_dist,marker_in_search=12*first<=gaps<12*(last+1),
            **history.summary(M),figure='boom_stage.html#'+eid))
        # Cross-markets use precisely the selected stage month and the same
        # modern comparator as the dated event in the earlier book.
        for axis in clocks()[eid]:
            p=mk.get(axis.market)
            b=mk.get(axis.now)
            new=b.path(pre=12) if b and b.last>=live.last-4 else None
            if not new or not p:
                continue
            old=next((q for h in (36,24,12,6) if (q:=p.path(j,pre=12,post=h,min_pre=2))),None)
            if not old or serial(old.dates[-1])>=serial(new.dates[0]):
                continue
            code=eid+'-'+axis.market
            block=chartbook.page(code,NAMES[eid]+' · '+p.label,
                 f'Current {b.label} versus the equity-selected month. Actual moves.',
                 'Move from match ('+p.unit+')',new.line,[dict(old.line,label='Closest')],
                 clock='Months from comparison',category='Stage · '+eid,description=axis.note,
                 foot='Selected on the US versus historical equity path. The named market uses that same calendar month.')
            pages.append(block)
            outcomes.append(dict(episode_id=eid,category=axis.group,selection=asset,month=stamp(j)[:7],
                current_asset=b.code,**old.summary(M),figure='boom_stage.html#'+code))
    chartbook.save_book(out/'boom_stage.html','Milestone versus price match',pages=pages)
    chartbook.write_index(out/'boom_stage_map.csv',pages,'boom_stage.html')
    table(pd.DataFrame(ledger),out/'boom_stage_search.csv','%.12g')
    table(pd.DataFrame(outcomes),out/'boom_stage_outcomes.csv','%.12g')
    z=pd.DataFrame(chosen)
    table(z,out/'boom_stage.csv','%.12g')
    return z,pages


def build(work,output,cutoff):
    output.mkdir(exist_ok=True,parents=True)
    anchors=periods(pd.read_csv(output/'boom_anchors.csv',dtype={'period':str}))
    stages=pd.read_csv(output/'capex_comparison.csv').set_index('episode_id')
    y,p,mk=monthly_book(work,output,cutoff,anchors)
    z,pp=stage_book(work,output,mk,y)
    v,dd=daily_book(work,output,y,mk)
    local=y.loc[(y.role=='main')&(y.category=='Equity')]
    unique=local.drop_duplicates(['asset','match']).set_index('episode_id')
    near=z.set_index('episode_id').loc[unique.index]
    assert set(anchors.marker_id)==set(y.marker_id)
    join_names={k:stages.at[k,'episode'] for k in stages.index}
    age=near.months_from_marker
    changes=int(((near.next_12m>0)!=(unique.next_12m>0)).sum())
    few=lambda q,h: f'{(q[f"next_{h}m"]>0).sum()} of {len(q)} higher, median {fmt(q[f"next_{h}m"].median())}'
    dot='US_TELECOM'
    jp='JP_PROPERTY'
    L=['# What followed earlier investment booms?', '',
        '**Dating the cycle matters.** With the published milestones, local market outcomes over the next year were '
        +few(unique,12)+'. Using the month whose prior price path looked most like SPX gives '+few(near,12)+'. '
        +f'The sign changes in {changes} of {len(near)} comparisons. '
        +f'The nearest paths run from {abs(age.min())} months before to {age.max()} months after the published markers.', '',
        f'**Two different warnings.** The telecom comparison was weak from both {unique.at[dot,"marker_month"]} and '
        f'{near.at[dot,"closest"]}. The corresponding Nasdaq 100 changes over a year were {fmt(unique.at[dot,"next_12m"])} '
        f'and {fmt(near.at[dot,"next_12m"])}. In Japan the price match was {abs(age[jp]):.0f} months '
        f'{"before" if age[jp]<0 else "after"} the Nikkei high. The year from the price match returned '
        f'{fmt(near.at[jp,"next_12m"])}, versus {fmt(unique.at[jp,"next_12m"])} from the high. '
        'Only the operating and financing comparisons address how far investment has progressed.', '',
        '[Spending and financing overlays](capex_charts.md) · [Comparison of spending stages](capex_comparison.md) · [Current company cash flows](ai_spend.md) · '
        '[Historical evidence](history_notes.md) · [Policy and political time](event_time.md)','',
        f'[Monthly market book]({BOOK}) · [Daily market book]({DAYBOOK}) · [Closest month within each boom](boom_stage.html) · '
        '[All source markers](boom_anchors.csv)','',
        f'As of {cutoff:%d %B %Y, %H:%M UTC}. There are {len(local)} distinct business stories and {len(unique)} main equity windows. '
        'GM and RCA share a Dow comparison. The US rail period uses a sector index. Telecoms use the Nasdaq 100. '
        'Shale uses an exploration and production fund. The others use broad local stock markets. These are deliberately selected cases, '
        'including several peaks known only in hindsight. A simple count puts very different risks in the same column.','',
        '## The price match versus the milestone','',
        'The price match uses SPX today as the common reference. Each linked chart shows both historical dates against that reference. '
        'Negative offsets put the price match earlier in the cycle. Moves are in local currency.','',
        '|Historical comparison|Marker|Closest month|Offset|Eligible months|+1 month from closest|+12 from closest|+12 from marker|',
        '|---|---|---|---:|---:|---:|---:|---:|']
    for eid,r in near.iterrows():
        a=unique.loc[eid]
        L.append(f'|[{NAMES[eid]}](boom_charts/stage_{eid}.png)|{a.marker_month}|{r.closest}|{r.months_from_marker:+d}|'
                 f'{r.eligible}|{fmt(r.next_1m)}|{fmt(r.next_12m)}|{fmt(a.next_12m)}|')
    L+=['','![Different stages of the same boom](boom_charts/stage_JP_PROPERTY.png)','',
        'For each dated cycle, compare the SPX path over the last twelve monthly changes with every eligible twelve-month '
        'equity path inside its historical span. Rebase at the match and divide each path by the sample standard deviation '
        'of its own twelve monthly percentage changes. Minimize the root mean square gap across the thirteen points. '
        'Require complete data for the following 36 months and use the earlier date to break an exact tie. '
        'Daily inputs use an actual close in the partial current month. That final stub differs from a full calendar month.','',
        'The [search file](boom_stage_search.csv) includes all requested months. [The chosen months](boom_stage.csv) give '
        'the span and the distances. The programme announcement in China predates the build-out window. '
        'The [other markets](boom_stage_outcomes.csv) inherit the equity match unchanged. '
        'A gap in a security’s earlier history shortens its comparison or removes that market.','',
        '## At the documented milestones','',
        '|Cycle|Market|Close or reference|+1 month|+3|+6|+12|+24|+36|Worst level vs start, 12m|',
        '|---|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for r in local.itertuples():
        L.append(f'|[{NAMES[r.episode_id]}](#{r.episode_id})|[{r.series}](boom_charts/{r.episode_id}.png)|'
            f'{r.match}|'+ '|'.join(fmt(getattr(r,f'next_{h}m')) for h in M)+f'|{fmt(r.min_12m)}|')
    L+=['','[Earlier booms against current SPX](boom_charts/cross-1.png) · '
        '[Later booms against current SPX](boom_charts/cross-2.png) · [All marker outcomes](boom_outcomes.csv)','',
        '## The first weeks','',
        'For a day-specific announcement or high, use the first close strictly after the named date. An event without a time '
        'can occur after that market has closed. A month, quarter or year marker uses the final close in the period. '
        'The monthly table above instead uses the end or average of the milestone month, so it can capture a different starting level. '
        'Gaps in the daily history are never filled with monthly estimates.','',
        '|Cycle|Market|Matched close|+5 sessions|+10|+20|+30|+60|Trough through +60|',
        '|---|---|---|---:|---:|---:|---:|---:|---:|']
    for r in v.loc[(v.role=='main')&((v.category=='Equity')|(v.market=='SPX'))&
                    (v.episode_id!='US_RADIO')].itertuples():
        L.append(f'|{NAMES[r.episode_id]}|[{r.market}]({r.figure})|{r.match}|'+
            '|'.join(fmt(getattr(r,f'next_{h}d')) for h in H)+f'|{fmt(r.trough_60d)}|')
    L+=['','A local market and SPX on the same event can move in opposite directions. '
        'Do not transfer a sector outcome to the broad US index. [All daily continuations](boom_daily.csv).','',
        '## Equities, credit, rates and currencies','',
        'Rows show changes from the main marker. Each link opens the first page for that market. Use Next when more than five markers are available. '
        'The final column identifies the series used for the current comparison.','']
    for eid,e in stages.iterrows():
        a=anchors[(anchors.episode_id==eid)&(anchors.role=='main')].iloc[0]
        group=y[(y.episode_id==eid)&(y.role=='main')]
        price_key='US_POWER_AUTO' if eid=='US_RADIO' else eid
        s=near.loc[price_key]
        L += [f'<a id="{eid}"></a>','',f'### {join_names[eid]}','',f'**{e.stage}.** {e.parallel} {e.strongest_difference}',
            '',f'[{a.period} · {a.marker}]({a.url}). The nearest price month was '
            f'[{s.closest}](boom_charts/stage_{price_key}.png). '
            f'[Equity chart with the other markers](boom_charts/{eid}.png).','',
            '|Historical series|Measure|+1 month|+3|+6|+12|+36|Present comparator|',
            '|---|---|---:|---:|---:|---:|---:|---|']
        for r in group.itertuples():
            L.append(f'|[{r.series}]({r.figure})|{r.category}|'+
                '|'.join(fmt(getattr(r,f'next_{h}m'),r.unit) for h in (1,3,6,12,36))+f'|{r.current_market}|')
        notes=[r.notes for r in group.itertuples() if r.current_asset!=r.asset and pd.notna(r.notes) and r.notes]
        if eid=='US_RAIL':
            no=anchors[(anchors.episode_id==eid)&~anchors.marker_id.isin(
                y.loc[(y.episode_id==eid)&(y.category=='Equity')].marker_id)]
            notes+=['US railway equity observations are missing at '+', '.join(no.period)+
                    '. Sterling and London assets provide external context only.']
        if eid=='JP_PROPERTY':
            notes+=['Japan CD less bill measures bank funding. The GZ corporate spread is a separate US comparison.']
        if eid=='CN_INFRA':
            notes+=['The rate comparator is a loan benchmark. The three-month rate is a funding measure. '
                    'A clean onshore long government series was absent for the announcement month. '
                    'The GZ spread in this table measures US corporate credit. USD/CNY is a period-end reference, independent of offshore CNH.']
        if eid in ('US_POWER_AUTO','US_RADIO'):
            sd=int(v.loc[(v.episode_id==eid)&(v.role=='main')&(v.market=='SPX'),'sd_observations'].iloc[0])
            sm=int(group.loc[group.asset=='SPX','pre_months'].iloc[0])
            notes+=['The rail yield gap is a period credit proxy. The short US government leg switches to longer certificates for the first three months after the marker. '
                    'That distorts both paper comparisons. The initial S&P series supplies just '
                    f'{sm} monthly changes and {sd} daily changes for volatility, so give more weight to the longer Dow path.']
        if len(notes):
            L+=['',' '.join(notes)]
        L+=['']
    L+=['## Reading the clocks','',
        f'- The {len(anchors)} marker records are sourced in [the evidence ledger](boom_anchors.csv). Only one marker per story '
        'enters the main comparison. Other dates describe the sequence within that story. The main line label on a chart '
        'identifies the comparison anchor. Several months can be shared across the plotted paths.',
        '- The first book aligns to the marker month, including the last month of a reported quarter or year. A calendar month for an annual high '
        'would be false precision. Treat December as a plotting convention. The monthly source dates identify the reference period end. '
        'A month-end close may already reflect events later in the same month. For Shanghai, exchange holidays beyond the ordinary seven-day '
        'cutoff require an independent check of the last XSHG session. This admits no fabricated closes.',
        '- One chart month equals one calendar period for monthly data. In the daily book the x coordinate is actual elapsed days divided by '
        '365.2425 / 12, with zero at the matched close. The displayed change is relative to that close. '
        'The CSV standard-deviation units divide by a single-period sample standard deviation, using up to 24 prior monthly changes '
        'or 60 prior daily changes. The equity stage search uses exactly 12 monthly changes. Some companion series start later. All dated paths retain the available lead-in.',
        '- Historical shares, funds and credit prices are in local units. Rates and spreads use positive bp for a rise. A positive USD/JPY or '
        'USD/CNY change means weaker local currency. USD in sterling is GBP per dollar. The [BIS currency series](boom_inputs.csv) use monthly '
        'references. All daily currency pairs use 17:00 New York. No pre-digital quote is presented as a daily New York bar.',
        '- The long paper series changes instrument and maturity. [Credit segments](../phase3/credit_segments.csv) identify the boundaries. '
        'The later GZ spread and excess bond premium use Federal Reserve staff calculations, '
        '[Favara, Gilchrist, Lewis and Zakrajšek](https://doi.org/10.17016/2380-7172.1836). These are revised US measures. '
        'Fund price changes include duration and exclude distributions. Call money and prime paper measure different risks.',
        f'- The books contain {len(p)} monthly market pages, {len(pp)} price-stage pages and {len(dd)} session pages. '
        'Open the downloaded HTML locally, select the series and tap the dated legend to isolate a path. '
        'The chart map gives the plot position. Gaps stay absent.','',
        '[Monthly map](boom_chart_map.csv) · [Stage map](boom_stage_map.csv) · [Session map](boom_daily_map.csv) · '
        '[Unavailable windows](boom_gaps.csv) · [Supplementary source register](boom_inputs.csv) · '
        '[Long histories and definitions](../phase2/history.md) · [US credit sources](../phase3/macro_inputs.csv)','']
    (output/'boom_paths.md').write_text('\n'.join(L))
    print('Boom paths',len(y),'monthly',len(v),'daily',len(z),'stage comparisons',len(p)+len(pp)+len(dd),'pages')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work',type=Path)
    parser.add_argument('--output',type=Path,default=Path(__file__).resolve().parents[1]/'phase4')
    args=parser.parse_args()
    build(args.work,args.output,pd.Timestamp((args.work/'core/as_of.txt').read_text().strip()))
