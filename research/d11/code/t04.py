"""D11.4. USD/CNH declines, the observed fixing and same-date regional returns."""
import json

import numpy as np
import pandas as pd

from common import price, states, record, report_states, chart, finish, table, fmt, NAVY, TEAL, BRICK, GREY
from sources import CODE, END, WORK, verify

TITLE = 'Big offshore yuan gains and the PBoC fixing'
CNH = 'USDCNH'
FX = ['USDKRW','USDTWD','USDMYR','USDTHB','USDSGD','USDINR','USDIDR','AUDUSD']
ASSETS = [CNH, *FX]
LABEL = {a: a[:3] + '/' + a[3:] for a in ASSETS}
CLOCK = '1 Jan 2015–24 Dec 2026. Last close before the fall → D0, +1 and +2 CNH sessions, cumulative %'
NAMES = ['D0', '+1', '+2']
SETS = ['All dates', 'All falls', 'Stronger', 'Weaker', 'No new fix']
DATES = pd.date_range('2026-12-22', END)


def pct(x, y):
    return (100 * (x/y-1)).round(10)


def slope(x, y):
    """OLS with intercept, y on x. Caller supplies pairwise complete observations."""
    assert x.index.equals(y.index) and x.notna().all() and y.notna().all()
    if len(x)<2 or x.nunique()==1:
        return np.nan
    return y.cov(x)/x.var()


def panel():
    data = {a:price(a) for a in ASSETS + ['US2Y','DXY','CNYfix']}
    assert all(x.reindex(DATES).notna().all() for x in data.values())
    # AUD shares CNH's 17:00 New York calendar, including dates missing on the 2014 CNH tape.
    days = data['AUDUSD'].loc['2014':].index
    assert days[days.year>=2015].equals(data[CNH].loc['2015':].index)
    x = pd.DataFrame(data, index=days)
    fix = data['CNYfix']
    z = pd.DataFrame(dict(event=days, fix=x.CNYfix, last_fix=fix.shift().reindex(days),
                          last_fix_date=fix.index.to_series().shift().reindex(days)))
    z['bucket'] = np.select([z.fix<z.last_fix, z.fix>z.last_fix, z.fix==z.last_fix],
                            ['Stronger','Weaker','Unchanged'], default='No new fix')
    z['prev'] = z.event.shift()
    for h in range(3):
        z['end_'+str(h)] = z.event.shift(-h)
    z['turn'] = pd.Series(days,index=days).groupby(days.year).transform('max').shift()
    # Local gains are positive. All USD-first returns enter with reversed sign.
    orient = pd.Series({a:1 if a in ('DXY','AUDUSD') else -1 for a in ASSETS+['DXY']})
    px = x[orient.index]
    daily = pct(px,px.shift()).mul(orient)
    out = {}
    for a in ASSETS:
        # Only adjacent complete daily pairs inside the fixed 252-session grid.
        # The current return never enters the estimated DXY sensitivity.
        dollar = daily.DXY.where(daily[a].notna())
        prior = dollar.rolling(252, min_periods=180)
        g = (prior.cov(daily[a])/prior.var()).shift()
        n = prior.count().shift()
        assert g.loc['2015':].notna().all() and n.loc['2015':].min()>=180
        v = z.copy()
        v['dxy_loading'] = g
        v['fit_n'] = n
        for h, label in enumerate(NAMES):
            # Never span a missing mark, even inside an otherwise observed path.
            prices = px[[a, 'DXY']]
            good = prices.notna().rolling(h+2).sum().shift(-h).eq(h+2)
            returns = pct(prices.shift(-h),prices.shift()).mul(orient[[a,'DXY']]).where(good)
            v[label] = returns[a]
            v['DXY'+str(h)] = returns.DXY
            v['net'+str(h)] = (returns[a] - g*returns.DXY).round(10)
        out[a] = v.loc['2015':].copy()
    base = out[CNH]
    for a,v in out.items():
        v['x'] = base.D0
        v['net_x'] = base.net0
        v['fall'] = base.D0.ge(.35)
    assert not base.loc[base.fall,'bucket'].eq('Unchanged').any()
    assert base.loc[END,'fall'] and base.loc[END,'bucket']=='Stronger'
    assert base.loc[END,['+1','+2','net1','net2']].isna().all()
    return data, out


def subset(v, group):
    if group=='All dates':
        return v
    e=v[v.fall]
    return e if group=='All falls' else e[e.bucket.eq(group)]


def outcomes(out):
    rows=[]
    for a in FX:
        v=out[a]
        for mode,col in [('Raw','x'),('Net','net_x')]:
            for h,clock in enumerate(NAMES):
                key=clock if mode=='Raw' else 'net'+str(h)
                for group in SETS:
                    t=subset(v,group).dropna(subset=[col,key])
                    rows.append(dict(asset=a,mode=mode,window=clock,group=group,
                                     beta=slope(t[col],t[key]),hits=t[key].gt(0).sum(),n=len(t),
                                     hit_pct=t[key].gt(0).mean()*100))
    return pd.DataFrame(rows)


def paths(data, out):
    """One row per observed trigger and market, including holidays without a new fixing."""
    all_rows = []
    for a,v in out.items():
        t = v[v.fall].copy()
        t['asset'] = a
        for label,key in [('prior','prev'),('day','event'),('day1','end_1'),('day2','end_2')]:
            t[label] = data[a].reindex(t[key]).to_numpy()
        t['turn'] = t.turn.where(t.prev.dt.year.lt(t.end_2.dt.year))
        t['x_level'] = data[CNH].reindex(t.index)
        t['x_prior'] = data[CNH].reindex(t.prev).to_numpy()
        all_rows.append(t)
    all_rows = pd.concat(all_rows,ignore_index=True)
    all_rows.to_csv(CODE/'t04_paths.csv', index=False, float_format='%.11g', date_format='%Y-%m-%d')


def turns(data, out):
    """Separate both legs for every year-crossing response, including all-date bases."""
    parts=[]
    for a,v in out.items():
        sign = 1 if a=='AUDUSD' else -1
        for h,label in enumerate(NAMES):
            end = v['end_'+str(h)]
            subset = v[v.prev.dt.year.lt(end.dt.year)]
            for r in subset.itertuples():
                boundary = r.turn
                finish = end[r.event]
                assert r.prev<=boundary<finish
                row = dict(asset=a,event=r.event,window=label,group=r.bucket if r.fall else 'Other',
                           pre=r.prev,last_dec=boundary,end=finish)
                for side,lo,hi in [('to_turn',r.prev,boundary),('from_turn',boundary,finish)]:
                    ix = data[CNH].loc[lo:hi].index
                    x = data[a].reindex(ix)
                    d = data['DXY'].reindex(ix)
                    raw = net = np.nan
                    if len(ix)>1 and x.notna().all():
                        raw = 100*sign*(x.iloc[-1]/x.iloc[0]-1)
                        if d.notna().all():
                            net = raw-r.dxy_loading*100*(d.iloc[-1]/d.iloc[0]-1)
                    row[side] = raw
                    row[side+'_net'] = net
                full = v.at[r.event,label]
                if pd.notna(full):
                    # Recompose using unrounded quoted returns, including the AUD sign.
                    first = row['to_turn'] if r.prev<boundary else 0.
                    last = row['from_turn']
                    assert np.isclose(full,first+last+sign*first*last/100)
                parts.append(row)
    result=pd.DataFrame(parts)
    result.to_csv(CODE/'t04_turn.csv', index=False, float_format='%.10g', date_format='%Y-%m-%d')
    return result


def retention(t):
    # A fraction of a fall is defined on initial declines only. Keep the same raw
    # denominator after removing the broad-dollar contribution to the +2 move.
    rows=[]
    for group in SETS:
        u=subset(t,group)
        u=u.loc[u.D0.gt(0)]
        cells=[]
        for h in ['+2','net2']:
            f=(100*u[h]/u.D0).dropna()
            cells.append(f'{f.median():.1f}% ({len(f):,})')
        rows.append(['All CNH gains' if group=='All dates' else group,*cells])
    return table(['D0 sample','Raw remaining','Net remaining'],rows)


def condition(data, out):
    for a,v in out.items():
        z = states(a, px=data[a]).reindex(v.prev)
        z.index = v.index
        # A missing immediately prior market mark invalidates the return and setup.
        assert z.pre.eq(v.prev).eq(z.pre.notna()).all()
        assert v.loc[z.pre.isna(),NAMES].isna().all().all()
        target = z.loc[END].copy()
        target['event'] = END
        assert target.pre == pd.Timestamp('2026-12-23')
        cols = ['event','bucket','fix','last_fix','x','net_x','dxy_loading','end_1','end_2']
        moves = NAMES+['net0','net1','net2']
        joined = z.join(v[cols+moves])
        joined['context'] = v.bucket
        for group in ['Stronger','Weaker']:
            note = (CLOCK+'. '+LABEL[a]+' prior state in quoted orientation. Outcomes positive for '
                    'local appreciation. Raw first, then net of DXY. Base includes all starts. '
                    '[Clocks and year-end legs](t04_windows.md).')
            obs=joined.loc[v.fall & v.bucket.eq(group)]
            near=record('04',a,obs,target,moves,note,label=LABEL[a]+' · '+group,base=joined)
            assert len(near)==5
    report_states('04',TITLE)


def line_lookup(stats):
    panel=stats.set_index(['asset','mode','window','group'], verify_integrity=True)
    def pick(a,mode,h,g):
        return panel.loc[(a,mode,h,g)]
    return pick


def direction(v,h='net2'):
    s=v[h].dropna()
    return f'{s.gt(0).sum():,}/{len(s):,}'


def cell(r,full=True):
    ratio=f'{int(r.hits):,}/{int(r.n):,}'
    return f"{fmt(r.beta)} · "+(f'{r.hit_pct:.1f}% ({ratio})' if full else ratio)


def matrix(stats,mode):
    pick=line_lookup(stats)
    rows=[[LABEL[a]+' · '+h,*[cell(pick(a,mode,h,g)) for g in SETS]]
          for a in FX for h in NAMES]
    return table(['Market · end',*SETS],rows)


def top_table(stats):
    pick=line_lookup(stats)
    groups=['Stronger','Weaker','All dates']
    rows=[[LABEL[a],*[cell(pick(a,m,'+2',g), False) for m in ['Raw','Net'] for g in groups]] for a in FX]
    return table(['Market',*[m+' · '+g.lower() for m in ['Raw','Net'] for g in groups]],rows)


def prior_text(out):
    a='USDSGD'
    z=states(a)
    v=out[a].copy()
    v['prior_week']=z.w.reindex(v.prev).to_numpy()
    assert v.loc[END,'prior_week']<0
    down=v[v.prior_week.lt(0)]
    up=v[v.prior_week.gt(0)]
    return ('**Prior five closes.** USD/SGD fell into 23 Dec. After such declines, SGD gained net of DXY '
            f'through +2 on {direction(subset(down,"Stronger"))} stronger-fix signals vs {direction(down)} '
            f'all such starts. After a rise, {direction(subset(up,"Stronger"))} vs {direction(up)}. '
            '[All splits and five nearest](code/t04_states.md)')


def breakdown(out):
    s=out['USDSGD']
    strong=subset(s,'Stronger')
    weak=subset(s,'Weaker')
    return dict(strong=direction(strong),weak=direction(weak),base=direction(s),
                held=direction(strong[strong.net2>0],'net0'),
                held_base=direction(s[s.net2>0],'net0'))


def turn_panel(t):
    """Show each eligible trigger, including both legs when the year-end boundary is internal."""
    u=t[t.group.ne('Other')]
    rows=[]
    for a in ASSETS:
        for r in u[u.asset.eq(a)].itertuples():
            def pair(k):
                return fmt(getattr(r,k))+' / '+fmt(getattr(r,k+'_net'))
            rows.append([LABEL[a],f'{r.event:%Y-%m-%d} · {r.group}',r.window,
                         f'{r.pre:%d %b} → {r.last_dec:%d %b}',pair('to_turn'),
                         f'{r.last_dec:%d %b} → {r.end:%d %b}',pair('from_turn')])
    return table(['Market','D0 · fix','End','To 31 Dec','Raw / net %','From 31 Dec','Raw / net %'],rows)


def details(stats,out,t):
    text=f"""# Offshore yuan and regional FX · 1 Jan 2015–24 Dec 2026

[Scan](../stands_out.md) · [All signal dates and prices](t04_paths.csv) · [Cells](t04_summary.csv) · [Year-end legs including bases](t04_turn.csv) · [States](t04_states.md) · [Market receipts](market_sources.csv)

A positive move means local appreciation. A hit means the local currency finished above its starting value in that orientation. For the seven USD-first quotes, take minus the simple percent return. For AUD/USD, take the simple percent return. Apply the same sign to USD/CNH as to USD/KRW.

- **Clock.** Cumulative change from the last mark before D0 through the D0 mark or one or two further CNH sessions. Dates follow the 17:00 New York close. Require an observed quote on every corresponding date from the start through the endpoint. Any missing intermediate or endpoint mark invalidates that return. No carry-forward or shorter clock.
- **Signal.** USD/CNH fell at least 0.35% on D0. A lower official CNY-per-USD parity than the preceding published fixing is stronger. An increase is weaker. The previous published fixing can precede a mainland holiday. Thirteen signals had no fixing that day and none had an unchanged fixing. The all-date base includes every eligible start, regardless of CNH direction.
- **Beta.** Within each column, regress the local cumulative move on the D0 CNH gain with an intercept. Beta is the slope in percentage points per percentage point. The hit rate is the share of positive moves. A high hit rate and a negative slope can coexist when large gains are already required at entry. The selected sample has a narrow range of D0 gains.
- **Net of DXY.** Keep the same raw trigger. From each signed return subtract its own prior DXY slope times DXY’s change over the corresponding dates. Estimate the slope with an intercept using adjacent one-session returns over the prior 252 CNH sessions, minimum 180 complete pairs, ending before D0. The net beta relates the adjusted local move through the stated endpoint to the adjusted D0 CNH gain. Net hits require a positive adjusted local move. Missing DXY marks reduce n.
- **Timing.** ECB reference crosses for KRW, MYR, SGD, INR and IDR use same-day EUR rates around 14:15 Central European time. TWD uses the Federal Reserve H.10 noon New York series through November 2026. Both marks precede the 17:00 New York signal. CNH, THB and AUD use OANDA closes dated the day after each New York 17:00 open. December 2026 uses Yahoo 16:00–17:00 New York hourly bars for these three and TWD. DXY uses the dated index close. The D0 and longer results include co-movement already realised before confirmation. The adjusted results also require the same date’s DXY close.
- **Coverage.** Official CNY/USD central parity comes from the SAFE series per 100 USD, then ChinaMoney actuals in 2026. The archives agree on 486 common dates. Shared [22–24 Dec checks](market_coverage.csv) use the underlying marks. CFTC leveraged funds exist for AUD. Five CNH futures reports in 2022 and 2024 have a ten-day freshness limit. Positive nets refer to futures as quoted. No direct net is substituted for the other currencies. Prior states use the last mark before D0, and the 23 Dec 2026 snapshot is the reference for both fixing groups.

## Raw · prior mark → D0, +1 or +2 CNH sessions

**Beta · hit rate (positive moves / n)** for each 2015–24 Dec 2026 sample. The all-date column is the full base. The all-falls column combines stronger, weaker and no new fix.

{matrix(stats,'Raw')}

## Net of DXY · prior mark → D0, +1 or +2 CNH sessions

**Beta · hit rate (positive moves / n)** on observed FX and dollar-index dates, 2015–24 Dec 2026.

{matrix(stats,'Net')}

## How much of the initial USD/CNH fall remained at +2?

Median share left (n), 2015–24 Dec 2026. For each date divide the prior-close → +2 CNH gain by the prior-close → D0 raw CNH gain. The net column first removes the dollar component from the +2 numerator, preserving the same initial fall as denominator. Negative values mean reversal and values above 100% mean extension. A positive D0 CNH gain is required for this comparison. The 24 Dec 2026 response is still open.

{retention(out[CNH])}

## Year-end paths

Each 2015–24 Dec 2026 signal whose window spans 31 Dec shows the gain from the prior mark to the last CNH session on or before 31 Dec and from there to the endpoint. Each leg uses its own start and the original DXY loading. A dash means a missing mark or an empty first leg when the window starts at the year-end close. The [ledger](t04_turn.csv) also splits all comparable dates. These returns are individual observations.

{turn_panel(t)}
"""
    (CODE/'t04_windows.md').write_text(text)


def draw(stats,out):
    pick=line_lookup(stats)
    groups=['Stronger','Weaker','All dates']
    cols=[TEAL,BRICK,GREY]
    markers=['o','s','D']
    order=sorted(FX,key=lambda a:pick(a,'Net','+2','Stronger').hit_pct,reverse=True)
    fig,ax=chart('SGD gained most often through +2 after a stronger fixing',
                 '1 Jan 2015–24 Dec 2026  •  Net of DXY, prior mark → second CNH session after D0  •  Local gains / n',5.05)
    ax.grid(False)
    ax.set_xlim(38,124)
    ax.set_ylim(-.78,8.5)
    ax.set_yticks(np.arange(7,-1,-1),[a[3:] if a!= 'AUDUSD' else 'AUD' for a in order],weight='bold')
    ax.set_xticks([40,50,60,70,80],['40%','50%','60%','70%','80%'])
    ax.spines.bottom.set_visible(False)
    for point in (40,50,60,70,80):
        ax.vlines(point,-.45,7.45,colors='#d5e0e4' if point==50 else '#e9eef1',linewidth=.9,zorder=0)
    for i in (1,3,5,7):
        ax.axhspan(i-.5,i+.5,color='#f4f7f8',zorder=-1)
    ax.text(38,8.05,'Share of dates with a local gain',va='center',ha='left',fontsize=9,color=GREY)
    for j,head in enumerate(groups):
        x=91.5+12*j
        ax.scatter(x-4.8,8.05,s=28,marker=markers[j],c=cols[j])
        ax.text(x+.5,8.05,head,va='center',ha='center',weight='bold',fontsize=9,color=cols[j])
    for i,a in enumerate(order):
        y=7-i
        cells=[pick(a,'Net','+2',g) for g in groups]
        ax.hlines(y,min(c.hit_pct for c in cells),max(c.hit_pct for c in cells),color='#bdcbd0',lw=1.4)
        for j,r in enumerate(cells):
            # Separate equal rates vertically so that both symbols remain visible.
            offset=[.14,-.14,0][j] if abs(cells[0].hit_pct-cells[1].hit_pct)<1.4 else 0
            ax.scatter(r.hit_pct,y+offset,s=[43,33,29][j],marker=markers[j],c=cols[j],
                       edgecolors='white',linewidths=.65,zorder=3)
            ax.text(92+12*j,y,f'{int(r.hits):,}/{int(r.n):,}',va='center',ha='center',color=cols[j],
                    weight='bold' if j==0 else 'normal',fontsize=9)
    q=breakdown(out)
    finish(fig,'04','D0 means USD/CNH fell ≥0.35%. Fixing vs prior published parity. '
           f'SGD was already up by D0 in {q["held"]} stronger-fix hits vs {q["held_base"]} all-date hits. '
           'The ECB mark precedes the 17:00 New York CNH close.')


def summary(out,stats):
    q=breakdown(out)
    v=out[CNH]
    current=v.loc[END]
    strong,weak,all_gains=subset(v,'Stronger'),subset(v,'Weaker'),v[v.D0>0]
    sg=out['USDSGD'].loc[END]
    pick=line_lookup(stats)
    slope_strong=fmt(pick('USDSGD','Net','+2','Stronger').beta)
    slope_base=fmt(pick('USDSGD','Net','+2','All dates').beta)
    def share(s,key='+2'):
        m=100*s[key]/s.D0
        return f'{m.median():.1f}% (n={m.count():,})'
    head=(f'With USD/CNH down ≥0.35% and a stronger fixing, SGD gained net of DXY on {q["strong"]} dates '
          'from the prior mark through +2 CNH sessions. '
          f'It was already up on D0 in {q["held"]} of those gains.')
    base=(f'1 Jan 2015–24 Dec 2026, prior mark → second CNH session after D0. SGD gained net of DXY '
          f'on {q["weak"]} weaker-fix dates vs {q["base"]} all dates. Of the latter gains, {q["held_base"]} had begun on D0.')
    caveat=('The SGD mark precedes the 17:00 New York signal. Windows overlap. The +2 beta to '
            f'D0 CNH after removing DXY was {slope_strong} vs {slope_base} across all comparable dates.')
    reject=(f'A stronger fixing did little for CNH persistence. At +2, the median remaining share of '
            f'the USD/CNH fall was {share(strong)} with a stronger fix vs {share(weak)} with a weaker one '
            f'and {share(all_gains)} on all USD/CNH declines.')
    section=f"""## 4. Yuan gains · SGD often moved before the signal was confirmed

**The ECB mark comes before the 17:00 New York CNH close.** From the prior mark through +2 CNH sessions, SGD gained net of DXY on **{q["strong"]}** stronger-fix signals vs {q["weak"]} weaker and {q["base"]} all dates in 2015–24 Dec 2026. Of the stronger-fix gains, {q["held"]} were already positive on D0 vs {q["held_base"]} overall. The stronger-fix +2 beta was {slope_strong} vs {slope_base} overall.

**23 → 24 Dec 2026.** USD/CNH fell {current.D0:.3f}% and the fixing strengthened from {current.last_fix:.4f} to {current.fix:.4f} CNY per USD. SGD gained {sg.D0:.3f}% raw and {sg.net0:.3f}% net. The +1 and +2 outcomes are pending.

**USD/CNH retention at +2.** The median share of the D0 fall left at +2 was {share(strong)} with a stronger fixing vs {share(weak)} with a weaker fixing and {share(all_gains)} for all USD/CNH declines. Removing DXY from the cumulative gain gives {share(strong,'net2')} vs {share(weak,'net2')} and {share(all_gains,'net2')} respectively.

**1 Jan 2015–24 Dec 2026 · prior mark → +2 CNH sessions.** β · local gains/n. D0 requires USD/CNH down ≥0.35%. Beta is the slope against the D0 CNH gain, with an intercept. Net removes the estimated dollar move from both sides using prior 252-session slopes. Marks must cover every date. Of 241 signals, 123 had a stronger fixing, 105 weaker and 13 no new fixing.

{top_table(stats)}

{prior_text(out)}

[D0, +1 and +2 betas, hits, CNH retention and 31 Dec legs](code/t04_windows.md) · [All signals](code/t04_paths.csv)

![SGD, MYR and six other currencies through the second session net of DXY](charts/t04.png)
"""
    item=dict(topic=TITLE,headline=head,n=int(len(subset(out['USDSGD'],'Stronger').net2.dropna())),
              base_rate=base,caveat=caveat,assets=ASSETS,as_of=str(END.date()),why_rejected=reject)
    bullet=(f'**SGD** gained net of DXY in {q["strong"]} stronger-fix cases vs {q["base"]} all dates, '
            f'prior mark → +2 CNH sessions after USD/CNH fell ≥0.35% in 2015–24 Dec 2026. Already up on D0 in {q["held"]} hits '
            f'vs {q["held_base"]}. The ECB mark precedes confirmation.')
    for suffix, content in [('json',json.dumps(item,ensure_ascii=False,indent=2,allow_nan=False)),
                            ('md',section.strip()),('bullet',bullet)]:
        (WORK/('t04.'+suffix)).write_text(content+'\n')


def audit(data,out,stats):
    v=out[CNH]
    assert len(v)==3106
    assert v[v.fall].bucket.value_counts().to_dict()=={'Stronger':123,'Weaker':105,'No new fix':13}
    assert breakdown(out)==dict(strong='83/103',weak='68/92',base='1,348/2,672',
                                held='65/83',held_base='904/1,348')
    assert v.loc[END,'fix']==6.7040 and v.loc[END,'last_fix']==6.7081
    # Check every conditional slope against a direct design matrix.
    for row in stats.itertuples():
        a=out[row.asset]
        h=NAMES.index(row.window)
        col,key=('x',row.window) if row.mode=='Raw' else ('net_x','net'+str(h))
        t=subset(a,row.group)[[col,key]].dropna()
        design=np.column_stack((np.ones(len(t)), t[col]))
        b=np.linalg.lstsq(design,t[key].to_numpy(),rcond=None)[0]
        assert len(t)==row.n and np.isclose(b[1],row.beta) and t[key].gt(0).sum()==row.hits
    # Confirm that no FX or DXY gap is crossed, and each current loading uses only prior marks.
    dates=data['AUDUSD'].loc['2014':].index
    for a,p in out.items():
        x=data[a].reindex(dates)
        d=data['DXY'].reindex(dates)
        for h,k in enumerate(NAMES):
            raw=pd.concat([x.shift(-j) for j in range(-1,h+1)],axis=1).notna().all(axis=1)
            dx=pd.concat([d.shift(-j) for j in range(-1,h+1)],axis=1).notna().all(axis=1)
            assert p[k].notna().equals(raw.loc[p.index])
            assert p['net'+str(h)].notna().equals((raw&dx).loc[p.index])
        returns=pd.concat([d,x],axis=1).pct_change(fill_method=None).iloc[-253:-1].dropna()
        check=np.polyfit(returns.iloc[:,0],returns.iloc[:,1],1)[0] * (1 if a=='AUDUSD' else -1)
        assert np.isclose(check,p.loc[END,'dxy_loading'])


def main():
    verify()
    data,out=panel()
    stats=outcomes(out)
    audit(data,out,stats)
    stats.to_csv(CODE/'t04_summary.csv', index=False, float_format='%.10g')
    paths(data,out)
    t=turns(data,out)
    details(stats,out,t)
    condition(data,out)
    draw(stats,out)
    summary(out,stats)
    print('D11.4',len(stats),'cells,',len(t),'turn legs by horizon.',breakdown(out))


if __name__=='__main__':
    main()
