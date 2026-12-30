"""Build the dated event tables and three-leg 1m HIBOR chart."""
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.ticker import MultipleLocator
from t12_inputs import D,OUT


def read(name):
    d=pd.read_csv(OUT/f't12_{name}.csv')
    d.columns=[s.replace(' not caused by the event','') for s in d.columns]
    return d


def fmt(x):
    return '—' if pd.isna(x) else f'{x:+.3f}' if x else '0'


def date(x):
    return '—' if pd.isna(x) else x


def path(row,h):
    if h and row.id=='H3':
        return fmt(row.r0)+' / '+fmt(row['post'+str(h)])
    return fmt(row['r'+str(h)])


def label(k):
    return k.replace(' minus known SOFR',' − known').replace(' minus effective SOFR',' − matched')


def table(lines,head,rows):
    lines.extend(['| '+' | '.join(head)+' |','|'+'---|'*len(head)])
    lines.extend('| '+' | '.join(map(str,r))+' |' for r in rows)
    lines.append('')


def tables():
    x=read('paths')
    c=read('hk')
    a=read('analogues')
    s=read('stats')
    r=read('ranking')
    w=read('turn')
    lines=['# Discount lending and market prices · THIN','',
           'Through 29 December 2026. See [source and timing notes](t12.md), [daily audit](t12_audit.csv), [all levels, consecutive-session changes and state](t12_paths.csv), [all statistics](t12_stats.csv) and [year splits](t12_turn.csv).','',
           '## Hong Kong','',
           'D0 is the draw date, inferred for the final two observations. HIBOR fixes before overnight lending, so only +1 and later fixings can capture the overnight news. A calendar label by itself gives no cause.','']
    table(lines,['ID','D0','HK$bn','Evidence','Next reversal','Timing or explanation'],
          [[i.id,i.date,f'{i.hkd_m/1000:.3f}',i.kind,date(i.reversal_date),i.cause] for i in c.itertuples()])
    lines+=['### Clock and levels','',
            'H = HK fixing calendar, F = New York FX calendar. The HK clock covers HIBOR and both spreads. Each level is in percent or quoted spot. Spreads here are in percentage points. Known uses SOFR published before that HK fixing. Matched uses the same effective date retrospectively. A dash means unavailable.','']
    domestic=x[x.id.str.startswith('H')]
    table(lines,['ID','Clock','Prior','D0','+1','+2','+5 not caused by the event'],
          [[i.id,'H' if i.asset=='1M' else 'F',i.pre,i.date,date(i.end1),date(i.end2),date(i.end5)]
           for i in domestic[domestic.asset.isin(['1M','USDHKD'])].sort_values(['id','asset']).itertuples()])
    value=lambda v:'—' if pd.isna(v) else f'{v:.5f}'
    hk=domestic.sort_values('id',kind='stable')
    table(lines,['ID','Series','Prior','D0','+1','+2','+5 not caused by the event'],
          [[i.id,label(i.asset),value(i.pre_price),value(i.level0),value(i.level1),value(i.level2),value(i.level5)] for i in hk.itertuples()])
    lines+=['### Changes by case','',
            'Prior fixing or NY 17 close to D0 and each subsequent fixing or close. Rate and spread changes in bp. USDHKD in pips. Columns at right restart at D0. **H3** crosses the turn. A slash separates prior → 31 Dec 2019 and 31 Dec → endpoint. The second leg starts on the D0 fixing or close. No historical outright one-year points were recovered.','']
    table(lines,['ID','Series','D0','+1','+2','+5 not caused by the event','D0 → +1','D0 → +2','D0 → +5 not caused by the event'],
          [[i.id,label(i.asset)]+[path(i,h) for h in (0,1,2,5)]+[fmt(i['post'+str(h)]) for h in (1,2,5)] for _,i in hk.iterrows()])
    lines+=['### Direction versus all days','',
            'Five past draw dates H1–H5. Starts at the prior fixing or close. Windows end at D0, +1, +2 or +5 on that series. Up means strictly positive. Each median and count is alongside all eligible dates for that window. All changes in bp or FX pips. Tail is the simple one-sided binomial probability in the direction observed. [Underlying dates and exclusions](t12_stats.csv) also include the 28 December case where available, and D0 starts.','']
    tmp=s[(s.split=='past only')&(s.start=='pre')&(s.metric=='change')]
    def row(i):
        return [label(i.asset),i.window,f'{i.up}/{i.n}',f'{i.all_up}/{i.all_n}',fmt(i.median),fmt(i.all_median),f'{100*i.tail:.1f}%' if i.n else '—']
    table(lines,['Series','End','Up','All up','Median','All median','Tail'],[row(i) for i in tmp.itertuples()])
    lines+=['### Did both next marks extend the D0 move?','',
            'A nonflat move from the prior mark to D0 sets the sign. Both +1 and +2 must finish strictly farther from the prior mark than D0 with the same sign. Those two marks need not be monotone. D0 morning HIBOR already reflects conditions before the draw. All-day denominators require nonflat D0 and a complete path.','']
    tmp=s[(s.window=='+2')&(s.metric=='beyond D0')&((s.split=='past only')|((s.asset=='1M')&s.split.isin(['daily file only','quarter end','other than quarter end','D0 up','D0 down','ma50 above','ma50 below'])))]
    table(lines,['Series','Group','Extended','All','Tail','Dates'],
          [[label(i.asset),i.split,f'{i.up}/{i.n}',f'{i.all_up}/{i.all_n}',f'{i.tail*100:.2f}%',i.dates] for i in tmp.itertuples()])
    lines+=['### Cumulative sign and daily increments','',
            'Same five prior observations, same all-day basis. Cumulative means both changes from D−1 to +1 and +2 have the D−1 → D0 sign. Beyond D0 requires the signed move to be greater at +1 and +2 than at D0. Daily means **both** individual increments D0 → +1 and +1 → +2 match the D−1 → D0 sign. Strict inequalities throughout.','']
    tmp=s[(s.window=='+2')&(s.metric.isin(['beyond D0','cumulative sign','daily sign']))&(s.split=='past only')]
    table(lines,['Series','Definition','Matches','All','Tail','Dates'],
          [[label(i.asset),i.metric,f'{i.up}/{i.n}',f'{i.all_up}/{i.all_n}',f'{i.tail*100:.2f}%',i.dates] for i in tmp.itertuples()])
    lines+=['## Operational comparisons','',
            'The date is the incident or report anchor, not necessarily the first failed payment. The two most comparable bank settlement cases are A1 and A6. A9 was a retail payment outage. System failures, access outages and articles with uncertain onset are listed separately in [the dated register](t12_analogues.csv).','']
    table(lines,['ID','Anchor','Institution','Type','Evidence or limit'],
          [[i.id,i.date,i.institution,i.kind,i.case] for i in a.itertuples()])
    lines+=['### Changes and persistence','',
            'Each series starts from its previous observation and ends at the first session on or after the anchor, then +1 and +2. D0 can encompass pre-failure trading. A1 uses H.10 New York noon. All other FX use 17 New York. Rates use local effective dates, except the Japanese two-year close. Rates in bp and FX in pips. Last column says whether a nonzero D0 move kept the same sign and at least half its initial magnitude at **both** +1 and +2. A zero D0 counts as no.','']
    foreign=x[x.id.str.startswith('A')].copy()
    foreign['order']=foreign.id.str[1:].astype(int)
    foreign=foreign.sort_values(['order','unit'])
    held=lambda v:'—' if pd.isna(v) else 'yes' if v else 'no'
    table(lines,['ID','Asset','Prior','D0','+1','+2','Δ D0','Δ +1','Δ +2','Held'],
        [[i.id,i.asset,i.pre,i.date,date(i.end1),date(i.end2),fmt(i.r0),fmt(i.r1),fmt(i.r2),held(i.held2)] for i in foreign.itertuples()])
    lines+=['### Market-specific comparison','',
            'Same prior-to-D0 change followed by retention at each of the next two closes, compared with all eligible days in the same instrument. Cases are heterogeneous and too few to interpret small differences. No attribution to a systems failure.','']
    tmp=s[(s.asset.isin(foreign.asset))&(s.split=='all')&(s.window=='+2')&(s.metric=='retained half')]
    table(lines,['Series','Retained','All','Tail','Eligible D0'],
        [[i.asset,f'{i.up}/{i.n}',f'{i.all_up}/{i.all_n}',f'{i.tail*100:.1f}%',i.dates] for i in tmp.itertuples()])
    lines+=['## Nearest prior cases','',
            'C12 distances by series before the most recent event for that series. Return columns use the previous fixing or close to D0, +1 and +2, in bp or pips. H3 again shows two legs around 31 December. The last two columns do not enter the distance. See [target and number qualifying](t12_states.csv), [full rankings](t12_ranking.csv) and [all splits with n](t12_stats.csv).','']
    table(lines,['Target','Market','Rank','Distance','Prior case','Date','D0','+1','+2'],
        [[i.target,label(i.asset),i['rank'],f'{i.distance:.2f}',i.id,i.date]+[path(i,h) for h in (0,1,2)] for _,i in r.iterrows()])
    assert len(x)==86
    assert not (w.id.dropna()!='H3').any()
    assert x.loc[x.asset=='1M','further2'].sum()==5
    (OUT/'t12_tables.md').write_text('\n'.join(lines).rstrip()+'\n')


def chart():
    x=read('paths')
    a=x[x.asset=='1M'].reset_index(drop=True)
    s=read('stats')
    t=s[(s.asset=='1M')&(s.split=='past only')&(s.window=='+2')&(s.metric=='beyond D0')].iloc[0]
    ink='#102D40'; dim='#486678'; pos='#137369'; neg='#AC432A'
    fig,axes=plt.subplots(1,3,figsize=(11.2,5.1),gridspec_kw={'width_ratios':[.83,1,1]})
    fig.subplots_adjust(left=.2,bottom=.24,top=.738,right=.97,wspace=.175)
    fig.text(.045,.91,'Both later 1m HIBOR fixings extended the initial move',fontsize=17.5,weight='bold',color=ink)
    fig.text(.045,.847,f'THIN    Both later fixings beyond D0 in {t.up}/{t.n} completed cases    •    {t.all_up:,}/{t.all_n:,} nonflat HK days since 2005    •    {100*t["tail"]:.1f}% simple chance',fontsize=10.4,color=dim)
    for j,(ax,col,title) in enumerate(zip(axes,['r0','post1','post2'],['Prior → D0','D0 → +1','D0 → +2'])):
        ax.set_ylim(5.5,-.5)
        ax.set_xlim((-14,17) if not j else (-72,35))
        ax.set_yticks([])
        ax.axhspan(4.5,5.5,color='#EEF4F5')
        ax.axvline(0,color='#B6C9D1',lw=1.1)
        ax.set_title(title+'   ·   bp',fontsize=11,loc='left',weight='bold',pad=8,color=ink)
        ax.spines[:].set_visible(False)
        ax.tick_params(axis='x',labelsize=8,colors=dim,length=0)
        ax.xaxis.set_major_locator(MultipleLocator(10 if not j else 20))
        for i,v in enumerate(a[col]):
            if j==0:
                txt=a.loc[i,'date']+(' *' if i>=4 else '')
                ax.text(-.05,i,txt,transform=ax.get_yaxis_transform(),ha='right',va='center',fontsize=10,color=ink,weight='bold' if i==5 else 'normal')
            if pd.isna(v):
                ax.text(-14,i,'Pending',ha='right',va='center',fontsize=9,color=dim)
                continue
            color=pos if v>0 else neg
            ax.barh(i,v,height=.39,color=color)
            ax.annotate(f'{v:+.1f}',(v,i),xytext=(4 if v>0 else -4,0),textcoords='offset points',
                        ha='left' if v>0 else 'right',va='center',fontsize=9.2,weight='bold',color=color)
    fig.text(.045,.115,'D0 is an overnight draw above HK$5bn. The 11:15 HK fixing precedes it. +1 and +2 are subsequent HK fixings, each measured from D0.',fontsize=9,color=dim)
    fig.text(.045,.064,'* Draw dates inferred from next-morning reports. Earlier draws from archived HKMA data. HKAB and HKMA rates through 29 Dec 2026.',fontsize=9,color=dim)
    fig.savefig(D/'charts/t12.png',dpi=175,facecolor='white')
    plt.close(fig)


if __name__=='__main__':
    tables()
    chart()
