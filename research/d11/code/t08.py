"""D11 · USDJPY, 24 December through 5 January. Run from research/d11."""
import json

import numpy as np
import pandas as pd

from common import BRICK, GREY, NAVY, TEAL, chart, finish, fmt, price, record, report_states, states, table
from sources import CACHE, CODE, WORK, END, verify
from t08_inputs import RBA, official, panel, receipts, warnings


def daily(p):
    """One price grid. Never move the prior close or the two-session endpoint past a gap."""
    d=p.index
    p=p.copy()
    md=d.strftime('%m%d')
    p['season']=np.where((md>='1224')|(md<='0105'),d.year-(d.month==1),0)
    p['prior']=p.close.shift()
    p['Range']=(p.high-p.low)*100/p.prior
    p['Down']=(p.low/p.prior-1)*100
    p['Up']=(p.high/p.prior-1)*100
    # D0 only counts a return observed after the day's directional extreme.
    # With daily data only the close can establish that ordering.
    for side,sign,reverse in [('Down',-1,p.high),('Up',1,p.low)]:
        move=(sign*p[side]).round(10).ge(1.5)
        pending=reverse.shift(-1).isna()|reverse.shift(-2).isna()
        after = p.post_low_high if sign==-1 else p.post_high_low
        p[side+'_after'] = after.fillna(p.close)
        checks=[sign*(v-p.prior)<=0 for v in [p[side+'_after'],reverse.shift(-1),reverse.shift(-2)]]
        result=np.select([~move,*checks,pending],['','D0','+1','+2','?'],default='no')
        p[side+'_back']=result
    assert p.loc['2019-01-03','Down_back']=='no'
    return p


def windows(p, loc):
    """loc has one row per contiguous observation window, on the full session grid."""
    assert (np.diff(loc,axis=1)==1).all() and loc.min()>0
    start=loc[:,0]
    last=loc[:,-1]
    a=p.close.to_numpy()[start-1]
    out=pd.DataFrame(dict(pre=p.index[start-1],event=p.index[start],end=p.index[last],
                          n=loc.shape[1],observed=p.Range.notna().to_numpy()[loc].sum(axis=1),
                          entry=a,exit=p.close.to_numpy()[last]))
    out['Close']=100*(out.exit/out.entry-1)
    valid=out.observed.gt(0)
    for key,source,sign in [('Range','Range',1),('Down','Down',-1),('Up','Up',1),
                            ('Low','low',-1),('High','high',1)]:
        data=p[source].to_numpy()
        pos=np.nan_to_num(data[loc]*sign,nan=-np.inf).argmax(axis=1)
        k=loc[np.arange(len(loc)),pos]
        out[key]=data[k] if key==source else 100*(data[k]/a-1)
        if key==source:
            out[key+'_session']=p.index[k].where(valid)
            for stamp in (['lt','ht'] if key=='Range' else ['lt'] if key=='Down' else ['ht']):
                out[key+'_'+stamp]=p[stamp].to_numpy()[k]
        if key in ('Down','Up'):
            result=p[key+'_back'].to_numpy()
            out[key+'_back']=result[k]
            out[key+'_jumps']=(result[loc]!='').sum(axis=1)
            out[key+'_retraced']=np.isin(result[loc],['D0','+1','+2']).sum(axis=1)
            out[key+'_unknown']=(result[loc]=='?').sum(axis=1)
    return out


def ordinary(p,k):
    loc=np.lib.stride_tricks.sliding_window_view(np.arange(len(p)),k)
    first=p.index[loc[:,0]]>=pd.Timestamp('1995-01-01')
    clear=(p.season.to_numpy()[loc]==0).all(axis=1)
    complete=p.Range.notna().to_numpy()[loc].all(axis=1)
    keep=first&clear&complete
    return windows(p,loc[keep]),np.unique(loc[keep]),int((first&clear&~complete).sum())


PARTS=('Full','Dec','Jan')


def turns(p):
    out=[]
    for year in range(1995,2027):
        ix=np.flatnonzero(p.season.eq(year))
        dec=p.index[ix].month==12
        for leg,loc in zip(PARTS,[ix,ix[dec],ix[~dec]]):
            if len(loc):
                out.append(windows(p,loc[None,:]).assign(year=year,leg=leg))
    result=pd.concat(out,ignore_index=True)
    full=result[result.leg.eq('Full')]
    ok=full[full.n.eq(full.observed)&full.year.lt(2026)]
    result['complete_turn']=result.year.isin(ok.year)
    return result


def jumps(p,ordinary_ix,years):
    """One side per qualifying session. Signals stay distinct in a two-sided session."""
    covered=set(ordinary_ix)
    rows=[]
    d=p.index
    for side,stamp in [('Down','lt'),('Up','ht')]:
        key=side+'_back'
        for i in np.flatnonzero(p[key].ne('')):
            if i not in covered and p.season.iat[i]<1995:
                continue
            event=d[i]
            year=int(p.season.iat[i])
            group='turn' if year in years else 'partial' if year else 'ordinary'
            before=p.prior.iat[i]
            row=dict(sample=group,year=year or '',pre=d[i-1],event=event,side=side,
                     feed=p.feed.iat[i],time_NY=p[stamp].iat[i],prior_close=before,
                     move=p[side].iat[i],retrace=p[key].iat[i])
            for t in range(3):
                if i+t>=len(d):
                    break
                end=d[i+t]
                row[f'D{t}_date']=end
                row[f'D{t}_reverse']=(p[side+'_after'].iat[i] if t==0 else
                                       p['high' if side=='Down' else 'low'].iat[i+t])
                row[f'D{t}']=100*(p.close.iat[i+t]/before-1)
                if end.year>d[i-1].year:
                    j=d.searchsorted(pd.Timestamp(end.year,1,1))-1
                    row['dec_end']=d[j]
                    row['dec_return']=100*(p.close.iat[j]/before-1)
                    row[f'jan_D{t}']=100*(p.close.iat[i+t]/p.close.iat[j]-1)
            rows.append(row)
    return pd.DataFrame(rows).sort_values(['event','side']).reset_index(drop=True)


def evaluate(p):
    annual=turns(p)
    full=annual[annual.complete_turn]
    ordinary8,ix,skipped=ordinary(p,8)
    base={'Full':ordinary8}
    for leg in PARTS[1:]:
        lengths=sorted(full[full.leg.eq(leg)].n.unique())
        base[leg]=pd.concat([ordinary(p,n)[0] for n in lengths],ignore_index=True)
    shock=jumps(p,ix,set(full.year))
    return annual,base,shock,skipped


def coverage(p):
    # D11's controls come from markets.py. These are all close observations.
    dates=pd.bdate_range('2026-12-22',END)
    for key in ['USDJPY','US2Y','DXY']:
        assert price(key).reindex(dates).notna().all()
    assert np.allclose(price('USDJPY').loc[dates],p.close.loc[dates])
    assert p.loc[dates,'ticks'].eq(24).all()
    assert ((p.Up-p.Down-p.Range).abs().dropna()<1e-8).all()
    assert p.high.notna().eq(p.low.notna()).all()
    assert p.close.notna().all()


def controls(p,annual,base,shock):
    # Do not give a pre-15:30 ET holiday mark the report due later that day.
    early=p['last'].dt.hour.lt(16)
    z=states('USDJPY',px=p.close,local=early)
    turn=annual[annual.complete_turn]
    anchor=p.index[p.index.searchsorted(pd.Timestamp('2026-12-24'))-1]
    rules={
        'Full':('Through 5 January','Last close before 24 December through the final session by 5 January',
                'eight'),
        'Dec':('December leg','Last close before 24 December through the final December close','four to six'),
        'Jan':('January leg','Final December close through the last session by 5 January','two to four'),
    }
    fields=['Range','Down','Up','Low','High','Close']
    for leg,(name,dates,span) in rules.items():
        x=turn[turn.leg.eq(leg)].copy()
        x=x.merge(z,on='pre',validate='one_to_one')
        ref=z.loc[anchor] if leg!='Jan' else z.loc[END]
        note=('Reference at the 23 December 2026 close.' if leg!='Jan' else
              'The 24 December 2026 reference is provisional. The final December close is still ahead.')
        detail=(f'{dates}, 1995–2025 start years. All figures in %. Maximum daily high minus low, '
                'minimum low and maximum high each vs that session’s prior close. '
                'Low, High and Close use the fixed leg entry. '
                f'Base pools all rolling {span} session windows clear of 24 Dec–5 Jan, 1995–2026. '
                f'{note} Net is JPY futures, positive for long yen.')
        record('08','USDJPY',x,ref,fields,detail,label='USDJPY · '+name,
               base=base[leg].merge(z,on='pre',validate='many_to_one'))
    for side in ['Down','Up']:
        x=shock[shock.side.eq(side)]
        obs=x[x['sample'].eq('turn')].merge(z,on='pre',validate='many_to_one')
        b=x[x['sample'].eq('ordinary')]
        detail=('Prior close to D0, +1 and +2 closes in USDJPY %, cumulative. D0 touches 1.5% or more '
                f'{side.lower()} intraday from its prior close in complete 24 Dec–5 Jan windows, December '
                '1995–2025 starts. Base uses unique same-side moves in eligible ordinary eight-session windows. '
                'Reference at 24 Dec 2026 for comparison only. No such jump that day. '
                'The [jump ledger](t08_jumps.csv) splits any 31 Dec crossing at the last December close.')
        record('08','USDJPY',obs,z.loc[END],['D0','D1','D2'],detail,
               label='USDJPY · 1.5% '+side.lower()+' moves',
               base=b.merge(z,on='pre',validate='many_to_one'))
    report_states('08','USDJPY at the turn')
    return z


def stamp(day,at):
    if pd.isna(day):
        return '—'
    if pd.isna(at):
        return f'{day:%d %b}'
    return f'{at:%d %b %H:%M}'


def write_csv(p,annual,base,shock):
    def save(df,name):
        df.to_csv(CODE/('t08_'+name+'.csv'),index=False,float_format='%.8g',
                  date_format='%Y-%m-%d %H:%M')
    def dates_only(d,cols):
        for key in cols:
            d[key]=d[key].dt.strftime('%Y-%m-%d')
        return d
    # Date-only columns are session labels, clocks are first extremes in NY local time.
    dates=['pre','event','end','Range_session','Down_session','Up_session']
    save(dates_only(annual.copy(),dates),'turns')
    keep=['pre','event','end','Range','Range_session','Range_lt','Range_ht',
          'Down','Down_session','Down_lt','Down_back','Up','Up_session','Up_ht','Up_back',
          'Low','High','Close','Down_jumps','Down_retraced','Up_jumps','Up_retraced']
    rolling=base['Full'][keep].copy()
    for field in ['Range_lt','Range_ht','Down_lt','Up_ht']:
        # The local date can be the day before the session label.
        rolling[field]=rolling[field].dt.strftime('%m-%d %H:%M')
    save(dates_only(rolling,dates),'rolling')
    dates=['pre','event','D0_date','D1_date','D2_date','dec_end']
    save(dates_only(shock.copy(),dates),'jumps')
    save(dates_only(p[p.season.ge(1995)].reset_index(),['date']),'sessions')


def pct(num,n):
    return f'{100*num/n:.1f}%'


def rate(d,low,high,threshold):
    a=d[low].round(10).le(-threshold).sum()
    b=d[high].round(10).ge(threshold).sum()
    return f'{pct(a,len(d))} / {pct(b,len(d))}'


def comparison(annual,base,entry=True):
    rows=[]
    for leg,title in zip(PARTS,['24 Dec–5 Jan','24–31 Dec','After 31 Dec–5 Jan']):
        s=annual[annual.leg.eq(leg)&annual.complete_turn]
        x=base[leg]
        k=f'{x.n.min()}–{x.n.max()}' if x.n.min()!=x.n.max() else f'{x.n.min()}'
        for name,g in [(f'Other {k} sessions',x),(f'**{title}**',s)]:
            lo,hi=('Low','High') if entry else ('Down','Up')
            extremes=' / '.join(fmt(g[key].median()) for key in ['Down','Up'])
            rows.append([name,f'{len(g):,}',fmt(g.Range.median(),signed=False),extremes,
                         rate(g,lo,hi,1),rate(g,lo,hi,2)])
    return table(['Sessions','n','Range %','Day ↓ / ↑ %','1% ↓ / ↑','2% ↓ / ↑'],rows)


def peak(r):
    if r.observed==0:
        return ['—']*3
    ranges=f'{r.Range:.3f} · {r.Range_session:%d %b}'
    if pd.notna(r.Range_lt) and pd.notna(r.Range_ht):
        ranges+=f'<br>{r.Range_lt:%d %H:%M} / {r.Range_ht:%d %H:%M}'
    down=f'{fmt(r.Down,3)} · {stamp(r.Down_session,r.Down_lt)}'
    up=f'{fmt(r.Up,3)} · {stamp(r.Up_session,r.Up_ht)}'
    return [ranges,down,up]


def leg_row(r):
    return [f'{r.year} {r.leg}' if r.leg!='Jan' else f'{r.year} → Jan {r.year+1}',f'{r.pre:%Y-%m-%d} → {r.end:%Y-%m-%d}',f'{r.observed}/{r.n}',
            *peak(r),' / '.join(fmt(x) for x in [r.Low,r.High,r.Close])]


def retrace_note(sample,shock):
    a=shock[shock['sample'].eq(sample)]
    assert not a.retrace.eq('?').any()
    def num(z):
        return f'{z.retrace.ne("no").sum()}/{len(z)}'
    return [num(a),num(a[a.side.eq('Down')]),num(a[a.side.eq('Up')])]


def years_page(p,annual,base,shock,skipped,sales,remarks):
    full=annual[annual.leg.eq('Full')]
    complete=full[full.complete_turn]
    panels=[
        '# USDJPY · session extremes and full retracements',
        '[Scan](../stands_out.md) · [All prior states](t08_states.md) · [Turn sessions](t08_sessions.csv) · '
        '[Turn totals and legs](t08_turns.csv) · [Other eight-session windows](t08_rolling.csv) · '
        '[All 1.5% jumps](t08_jumps.csv) · [Topic receipts](t08_sources.csv) · [Shared receipts](market_sources.csv)',
        '## Every 24 December to 5 January, by December start year',
        'All figures in USDJPY %. From the close before the first session on or after 24 December '
        'through the last session on or before 5 January. Each leg resets at the final December close. '
        'Coverage counts usable high/low pairs over elapsed sessions. '
        'Range is the largest single-day (high − low) / previous close. '
        'Day ↓ and ↑ are the lowest low and highest high relative to each day’s own previous close. '
        'The last column measures the low, high and final close from the fixed entry close. '
        'The first table gives each full path. The second splits it at the year-end close.',
        'Session labels use the New York closing date. In the range column the second line gives '
        'the **day of month and time of the low, then high**, in New York. Day ↓ and ↑ show their '
        'actual NY print times. The print can fall on the previous evening. First occurrence wins ties. '
        'Rows with a date only use the closing-session date because there is no complete intraday tape. '
        'The 2026 times are hourly bar starts. [Exact timestamps](t08_turns.csv) include years and months.',
        'All 1995–2025 starts are complete. The 2026 window stops on 24 December and is outside '
        'the historical counts. The January leg belongs to the following calendar year.',
    ]
    headings=['Start year','Entry close → end close','Coverage','Range · session<br>low / high NY',
              'Day ↓ · NY','Day ↑ · NY','Entry low / high / close']
    panels.extend([table(headings,[leg_row(r) for r in full.itertuples()]),
                   '## December and January legs',
                   'December runs from the close before 24 December to the last close by 31 December. '
                   'January runs from that same close through the last session by 5 January. '
                   'The open December 2026 leg runs only through 24 December.',
                   table(headings,[leg_row(r) for r in annual[annual.leg.ne('Full')].itertuples()])])
    controls=base['Full']
    panels.extend([
        '## Adverse moves, by window',
        'In this table the threshold resets at **each previous close**. '
        'Count the window once for each direction and barrier reached, using unrounded prices. '
        'A fall in USDJPY hurts a long dollar position and a rise hurts a short. '
        'Range and Day columns are medians of window maxima or minima. '
        'The [main table](../stands_out.md) instead measures adverse touches from each fixed entry.',
        comparison(annual,base,entry=False),
        f'The calendar gives {complete.n.min()}–{complete.n.max()} sessions in the {len(complete)} completed turns '
        f'from December {complete.year.min()} to January {complete.year.max()+1}. '
        f'The eight-session comparison uses every rolling block of eight complete sessions from '
        f'{controls.event.min():%d %b %Y} through {controls.end.max():%d %b %Y} with no 24 Dec–5 Jan session '
        f'in the block. The entry close can border a turn. {skipped} otherwise eligible blocks lack high/lows. '
        'The December and January leg bases pool all clear rolling blocks of their observed lengths, '
        'one observation per start and length. Windows overlap heavily.',
        '## Each daily move of at least 1.5%',
        'D0, +1 and +2 are close returns from the close immediately before D0. A full retracement '
        'requires a return to that level after the directional extreme, by the end of the next two sessions. '
        'D0 checks the close of the first bar at the extreme and the high or low of all subsequent bars. '
        'A daily-only bar can establish this order only at its close. The reverse columns in the jump '
        'ledger give the furthest move back on D0, +1 and +2. '
        'Follow-up can extend beyond 5 January. Count each session and direction once, even when it belongs '
        'to several rolling windows. The ordinary denominator covers unique moves inside eligible eight-session blocks.',
        table(['Retraced by +2','Both','USDJPY ↓','USDJPY ↑'],
              [['All ordinary moves',*retrace_note('ordinary',shock)],
               ['Complete turns',*retrace_note('turn',shock)]]),
    ])
    rows=[]
    for r in shock[shock['sample'].ne('ordinary')].itertuples():
        split='—'
        if pd.notna(r.dec_end):
            split=f'{r.dec_end:%d %b} {fmt(r.dec_return)} / {fmt(r.jan_D2)}'
        rows.append([str(r.event.date()),
                     fmt(r.D0),fmt(r.D1),fmt(r.D2),fmt(r.move,3),
                     stamp(r.event,r.time_NY),r.retrace,split])
    panels.extend([
        table(['D0','D0 %','+1 %','+2 %','Extreme %','Print NY','Back','To Dec close / then to +2 %'],rows),
        'When the previous close is already the final December mark, '
        'the first leg is zero. [The jump ledger](t08_jumps.csv) also gives the separately rebased +1 return.',
        '## Official operations and warnings',
        'The [Japanese Ministry of Finance](%s) daily table covers operations through September 2026. '
        'It records no yen purchases in 24 Dec–5 Jan periods from December 1995 through January 2026. '
        'The following are **yen sales** against dollars. Daily operations for December 2026 are unknown.'
        % json.loads((CACHE/'mof_intervention.csv.meta').read_text())['url'],
        table(['Date on MoF record','JPY sold, bn'],[[d,f'{amount/10:,.1f}'] for d,_,amount in sales]),
        'Dated official cautions, monitoring statements and explicit signals on the yen. '
        'The screen covers selected Reuters reports from 2007 onward and available MoF transcripts. '
        'Dates use the official transcript, the Reuters story date encoded in its ID for older reports, '
        'or the metadata publication day for newer reports. The first twelve characters identify newer articles. '
        'These remarks can occur on a holiday. They do not establish an intervention or its timing.',
        table(['Date','Official signal','Evidence'],remarks),
        'The 24 December 2026 FinancialJuice archive includes Ueda on weak-yen cost pressure. '
        'That comment alone gives no intervention warning. Speech coverage is incomplete, especially before 2007.',
        '## Dating and checks',
        '- Weekdays excluding 25 December, 1 January and broker closures on 26 Dec 2016, 2 Jan 2017 '
        'and 26 Dec 2022. Small holiday quote fragments are excluded. Missing bars stay on the grid.\n'
        '- The early QHS daily archive uses the opening date plus one day. For its blank late Decembers, '
        'Investing.com daily bars fill gaps through 1995. Yahoo daily OHLC fills missing winters '
        'from 1996. Both use label dates checked against H.10 noon prints. Yahoo summer labels start on '
        'Sunday. For 28 May, 3 Sep and 1 Oct 1999 and 25 Aug 2004 we shifted the label forward one calendar '
        'day and checked the H.10 mark lay inside the resulting range. These are approximate close proxies.\n'
        '- MT5 minute stamps in 1999–2004 use server time less seven hours for New York, following D10b. '
        'Truncated sessions use the Yahoo proxy. OANDA minutes from 2005 run to 17:00 New York or '
        'the broker holiday close, checked against daily highs, lows and closes. The 30 Nov 2026 minute '
        'file ends early, so the daily bar supplies that session. Early closes use prior-day US controls.\n'
        '- December 2026 uses Yahoo hourly quotes grouped to 17:00 New York, except 7 December from OANDA. '
        'On 14 and 21 December two missing hourly prints leave the high and low unknown. '
        'The closing hour is present. The 22, 23 and 24 December sessions each have 24 hourly observations. '
        f'Closes were {p.close.iloc[-3]:.3f}, {p.close.iloc[-2]:.3f} and {p.close.iloc[-1]:.3f} respectively. '
        'The US two-year yield and DXY were present on those dates.\n'
        '- In [the rolling file](t08_rolling.csv) each high or low has its own New York month, day and '
        'clock time, with the year from its session date. Blank times mean daily-only data. '
        'The back columns refer to the largest qualifying jump. Jump and retracement totals include '
        'all qualifying days, with dates and follow-up in [the daily jump file](t08_jumps.csv). '
        'Spot feeds and holiday hours differ across dealers, and touched prices may have been untradeable.'
    ])
    (CODE/'t08_years.md').write_text('\n\n'.join(panels)+'\n')


def draw(annual,shock):
    observed=annual[annual.complete_turn]
    yes,other=(retrace_note(sample,shock)[0] for sample in ['turn','ordinary'])
    fig,ax=chart('USDJPY’s largest swings came after the December close',
                 'Daily low and high vs the previous close (%) within each leg, by December start year. '
                 'Dashed lines mark ±1.5%.',height=4.55)
    for leg,label,dx,color in [('Dec','24 Dec to last December close',-.19,TEAL),
                               ('Jan','After December close to 5 Jan',.19,BRICK)]:
        x=observed[observed.leg.eq(leg)]
        ax.bar(x.year+dx,x.Up-x.Down,bottom=x.Down,width=.33,color=color,label=label)
    ax.axhline(0,color=GREY,lw=.8)
    for y in [-1.5,1.5]:
        ax.axhline(y,color=NAVY,lw=.9,ls=(0,(4,3)))
    flash=observed[observed.leg.eq('Jan')].nsmallest(1,'Down').iloc[0]
    ax.annotate(f'{flash.Down_session:%-d %b %Y}   {fmt(flash.Down)}%',(flash.year+.19,flash.Down),
                xytext=(10,2),textcoords='offset points',fontsize=9,color=BRICK,weight='bold')
    ax.set_xlim(observed.year.min()-.75,observed.year.max()+.75)
    ax.set_ylim(-4.15,3.1)
    ax.set_xticks(np.arange(observed.year.min(),observed.year.max()+1,2))
    ax.set_yticks(range(-4,3),[f'{i}%' for i in range(-4,3)])
    ax.legend(loc='upper center',ncol=2,fontsize=9,handlelength=1.15,columnspacing=3)
    finish(fig,'08',f'{observed.year.nunique()} complete turns, 1995–2025 starts. Prior close revisited after the extreme by +2 '
                    f'for {yes} jumps of at least 1.5% vs {other} outside turns. '
                    'Each bar spans the two most extreme daily moves, which can fall on different dates. '
                    'QHS, Investing, Yahoo, MT5 and OANDA.')


def brief(p,z,annual,base,shock):
    full=annual[annual.complete_turn&annual.leg.eq('Full')]
    n=len(full)
    b=base['Full']
    t,d,u=retrace_note('turn',shock)
    tb,db,ub=retrace_note('ordinary',shock)
    dates=f'{full.year.min()}–{full.year.max()}'
    headline=(f'Only {t} USDJPY jumps of at least 1.5% fully retraced by +2 in {n} complete '
              f'24 Dec–5 Jan windows ({dates} starts).')
    benchmark=(f'{tb} unique jumps in {len(b):,} other rolling eight-session windows, 1995–2026. '
               'A retrace requires a return to the prior close after the extreme by the end of the second subsequent session.')
    caveat=('Jumps cluster and rolling windows overlap. Daily bars can miss a D0 reversal before the close. '
            'The early daily bars are proxies and December 2026 is still open.')
    rejection=(f'Despite the 3 Jan 2019 flash move, the median largest daily range in '
               f'24 Dec–5 Jan was {full.Range.median():.2f}% across {n} turns vs {b.Range.median():.2f}% '
               f'in {len(b):,} ordinary eight-session windows.')
    obj={'topic':'Thin-market yen jumps','headline':headline,'n':int(t.split('/')[1]),
         'base_rate':benchmark,'caveat':caveat,'assets':['USDJPY'],'as_of':str(END.date()),
         'why_rejected':rejection}
    (WORK/'t08.json').write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n')
    (WORK/'t08.bullet').write_text(
        f'**USDJPY** reached the prior close again by +2 after {t} daily moves of at least 1.5% '
        f'in 24 Dec–5 Jan vs {tb} outside. Jumps cluster and early daily bars can miss D0 reversals.\n')
    ref=z.loc['2026-12-23']
    r=full.merge(z[['pre','w']],on='pre')
    up=r[r.w>0]
    down=r[r.w<0]
    flash=p.loc['2019-01-03']
    section=[
        '## 8. Thin-market yen jumps',
        f'**{headline}** The comparison is {tb} unique jumps in ordinary windows. '
        f'USDJPY falls retraced {d} times vs {db}, rises {u} vs {ub}. A retrace requires a return to the prior close '
        'after the extreme, by the end of the second following session. Early daily bars can miss a D0 reversal.',
        'From the close before 24 December through the last session by 5 January (7–9 sessions), '
        'split at the last December close. Range and Day show median maximum high−low and worst '
        'daily moves vs each prior close. '
        'Barrier columns give the share touching either side from the **fixed entry** for that row. '
        'Other windows roll across 1995–2026 excluding any 24 Dec–5 Jan session. They overlap.',
        comparison(annual,base),
        f'**Prior week.** USDJPY fell {abs(ref.w):.2f}% over five sessions to 23 December 2026. '
        f'The median full-window low from entry after a weekly fall was {fmt(down.Low.median())}% '
        f'({len(down)}), after a rise {fmt(up.Low.median())}% ({len(up)}), vs {fmt(full.Low.median())}% '
        f'({n}) overall and {fmt(b.Low.median())}% ({len(b):,}) outside. '
        f'Only 24 December has elapsed in the current window. USDJPY closed at {p.close.iloc[-1]:.3f} '
        'at 17:00 New York.',
        f'**Mechanism.** The [RBA]({RBA}) cites thin liquidity during Japan’s holiday and retail carry '
        f'liquidations on 3 January 2019. USDJPY fell {abs(flash.Down):.2f}% to {flash.low:.3f} at '
        '06:36 Singapore. MoF recorded no yen purchases in completed turns. Its daily file ends in September 2026.',
        '[Annual extremes, dated warnings and yen sales](code/t08_years.md) · '
        '[Every other eight-session window](code/t08_rolling.csv) · '
        '[State splits and five nearest](code/t08_states.md).',
        '![USDJPY daily extremes in each leg of the turn](charts/t08.png)',
        '**Sources wanted** — Complete official warning history, missing December 2026 '
        'hours and the Q4 MoF ledger. Stooq required browser verification and Dukascopy returned HTTP 429.'
    ]
    (WORK/'t08.md').write_text('\n\n'.join(section)+'\n')


def main():
    verify()
    p=daily(panel())
    coverage(p)
    annual,base,shock,skipped=evaluate(p)
    z=controls(p,annual,base,shock)
    sales,remarks=official(),warnings()
    receipts()
    write_csv(p,annual,base,shock)
    years_page(p,annual,base,shock,skipped,sales,remarks)
    draw(annual,shock)
    brief(p,z,annual,base,shock)


if __name__=='__main__':
    main()
