"""Readable matrices and chart for the T09 frozen roster."""
from math import comb
import os
import numpy as np
from t09_inputs import C,D,O,pd
os.environ.setdefault('MPLCONFIGDIR',str(C/'mpl'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.colors import to_rgb

A=pd.read_csv(O/'t09_roster.csv')
W=pd.read_csv(O/'t09_windows.csv')
F=pd.read_csv(O/'t09_nearest.csv')
P=W[(W.country=='JP') & W.market.eq('10s30s')]
CUT=P[P.share.eq('cut')]
COLS=['before10','D0','D1','D2','to_dec','january']
assert len(A)==68 and A.annual.sum()==45 and len(W)==272 and len(CUT)==5
assert CUT.date.to_list()==['2017-12-22','2018-12-21','2020-12-21','2024-12-27','2025-12-26']
assert [(int((CUT[c]<0).sum()),int((P[c]<0).sum()),P[c].count()) for c in COLS]==[
    (5,12,16),(1,6,17),(2,9,16),(5,9,16),(1,4,14),(4,7,14)]
assert np.isclose(CUT.D2.median(),-1.2) and np.isclose(P.D2.median(),-.25)
assert P.held_to_jan.sum()==8 and CUT.held_to_jan.sum()==4
assert P.lower_through2.sum()==8 and CUT.lower_through2.sum()==3
assert CUT.loc[CUT.D0<0,'held_to_jan'].sum()==0
assert CUT.long_change.gt(0).sum()==1 and CUT.loc[CUT.long_change.gt(0),'date'].item()=='2020-12-21'
kr=W[(W.country=='KR') & W.date.eq('2026-12-29') & W.market.eq('10s30s')].iloc[0]
assert kr.before10==11.7 and kr.from_Dminus10==8.6 and kr.prior_pct==.276 and pd.isna(kr.D0)
assert kr.D0_date=='2026-12-30'
assert np.isclose(comb(9,5)/comb(16,5),.028846153846153848)


def sig(v,prec=2):
    if pd.isna(v):return '—'
    return f'{v:+.{prec}f}'.rstrip('0').rstrip('.') if abs(v)>.000001 else '0'


def desc(v):
    z=v.dropna()
    return f'{(z<0).sum()}/{len(z)} · {sig(z.median())}' if len(z) else '—'


def count(v):
    z=v.dropna()
    return f'{int(z.sum())}/{len(z)}' if len(z) else '—'


def table(grouped,header):
    rows=[]
    for label,g in grouped:
        rows.append([label,len(g),*[desc(g[c]) for c in COLS],count(g.lower_through2),count(g.held_to_jan)])
    return pd.DataFrame(rows,columns=[header,'Plans','−11→−1','−1→D0','D0→+1','+1→+2','−1→Dec','Dec→Jan','Lower at +2','Lower Jan end']).to_markdown(index=False)


def state_table():
    summary=pd.read_csv(O/'t09_summary.csv')
    sample=summary[(summary.country=='JP')&(summary.market=='10s30s')&summary['sample'].eq('annual')]
    buckets={'all':'All','w5':'Curve, 5d','w21':'Curve, 21d','ma50':'50d mean','ma200':'200d mean',
             'rv':'Vol vs median','y5':'2y, 5d','y21':'2y, 21d'}
    rows=[]
    for key,label in buckets.items():
        for bucket,g in sample[sample.split==key].groupby('bucket'):
            cells=[]
            for win in ['D0','D1','D2','january']:
                r=g[g.window.eq(win)].iloc[0]
                cells.append(f"{r.lower}/{r.n} · {sig(r['median'])}" if r.n else '—')
            rows.append([label,bucket,*cells])
    return pd.DataFrame(rows,columns=['Japan 10s30s','D−1 state','−1→D0','D0→+1','+1→+2','Dec→Jan']).to_markdown(index=False)


def generate():
    sections=['# T09 · Supply plans and local market reactions',
       'Each return cell gives **lower / valid n · signed median bp**. Lower means a flattening for 10s30s, measured as 30y yield less 10y. The first four windows use local closes. D0 is the first eligible close. The last two columns count levels below D−1, allowing a reversal in between. Individual moves across 31 Dec are split in the [event ledger](t09_windows.csv) and [year-end details](t09_turns.csv).',
       'The pre-window measures the ten daily changes into D−1. A separate D−10 to D−1 column is in the event ledger. Windows crossing a year-end are excluded from any unsplit size statistic. Dec and Jan are background only, **not caused by the event**. Dec runs to the last local close on or before 31 Dec, Jan from there to the last local January close. January announcements are tracked separately to that month end. Missing windows remain unknown.',
       '## Japan · only country with historical matched share cuts',
       'The all-plans row is the base in each market. The last two rows in each block substitute a cut in absolute 20y+ amount or a cut in share of six nominal tenors for the main calendar share test. Those alternatives overlap.',
       ]
    for m in ['10s30s','3','10','30']:
        p=W[W.market.eq(m) & W.country.eq('JP')]
        sections.append(table([('All',p),('Lower share',p[p.share=='cut']),('Higher share',p[p.share=='raise']),
                               ('Unchanged',p[p.share=='flat']),('Lower amount',p[p.long_change<0]),
                               ('Lower vanilla share',p[p.vanilla_change<0])],m if m=='10s30s' else m+'y'))
    sections+=['### Individual 10s30s cases · bp',
               'Five share cuts, with the exact date of the second close. The 2024 D+2 leg starts at the 30 Dec Tokyo close. Its cumulative move has a +1.3bp December leg and a −1.2bp January leg.',
               CUT[['date','share_change','long_change','before10','D0','D1','D2','D2_date','to_dec','january']].rename(columns={'share_change':'Δ pp','long_change':'Δ ¥tn','before10':'−11→−1','D1':'D0→+1','D2':'+1→+2'}).to_markdown(index=False,floatfmt='.2f'),
               '## Cross-country bases',
               'The first table uses only dated annual plans and reports. Each market has its own base. The second keeps component or budget dates separate. ID has one annual observation with unavailable contemporaneous daily prices. IT has no verified whole-programme announcement. The [119-cell country-year grid](t09_grid.csv) retains every gap.',
               table([(c+' '+m,g) for (c,m),g in W[W.annual].groupby(['country','market'])],'Annual'),
               table([(c+' '+m,g) for (c,m),g in W[~W.annual].groupby(['country','market'])],'Other context'),
               '## Before the announcement',
               'Japan, all programmes. Above and below compare the prior move to zero, the level to its moving average or realised volatility to its own trailing median. Korea into 29 Dec was above both averages with a steeper 5- and 21-day curve, lower 2y yields and realised volatility at 1.02 times its median.',
               state_table(),
               'The full [pre-state splits](t09_summary.csv) include same-market all-date bases in the last four columns. [Five nearest](t09_nearest.csv) lists same-country and pooled matches to the latest dated annual event of each country with usable history. Korea has one earlier domestic sale plan. Below are the five closest pooled curve observations to the 29 Dec Korean pre-release state. The pool includes other markets and need not have long-share disclosure.',
               F[(F.target=='KR')&(F.market=='10s30s')&(F.scope=='pooled')][['rank','country','date','blocks','distance','share','D0','D1','D2']].replace(-0.,0.).to_markdown(index=False,floatfmt='.2f'),
               '[Source and definition notes](t09_notes.md) · [Complete roster](t09_roster.csv) · [Latest marks](t09_audit.csv)']
    (O/'t09_tables.md').write_text('\n\n'.join(sections)+'\n')


def chart():
    navy,grey,teal,orange='#123043','#506779','#08756d','#bf4828'
    fig=plt.figure(figsize=(12.3,6.2),facecolor='white')
    ax=fig.add_axes([0,0,1,1])
    ax.set_axis_off()
    def tx(x,y,label,size=10,color=navy,ha='left',bold=False):
        ax.text(x,y,label,ha=ha,va='center',size=size,color=color,weight='bold' if bold else 'normal')
    tx(.035,.937,'Japan’s curve flattened ahead of all five cuts to the long end',18,bold=True)
    tx(.035,.869,'Only one flattened on announcement day. All five flattened on day two, when three finished below the pre-release slope.',11,grey)
    tx(.035,.78,'MOF plan',10,bold=True)
    tx(.182,.78,'20y+ share',10,navy,'center',True)
    tx(.182,.744,'change, pp',9,grey,'center')
    cols=[.315,.426,.537,.648,.783,.902]
    for x,h,b in zip(cols,['Prior 10','Release','Next day','Day two','To year-end','January'],['−11 → −1','−1 → D0','D0 → +1','+1 → +2','−1 → Dec','Dec → Jan']):
        tx(x,.78,h,10,navy,'center',True)
        tx(x,.744,b,9,grey,'center')
    for i,r in enumerate(CUT.itertuples()):
        y=.675-.078*i
        tx(.035,y,pd.Timestamp(r.date).strftime('%d %b %Y'),10.2,bold=True)
        tx(.182,y,f'{r.share_change:+.2f}',10.5,grey,'center')
        for x,c in zip(cols,COLS):
            v=getattr(r,c)
            alpha=min(.98,.12+.19*abs(v))
            col=np.array(to_rgb(teal if v<0 else (orange if v>0 else grey)))
            ax.add_patch(Rectangle((x-.053,y-.035),.106,.07,color=col*alpha+(1-alpha),lw=0))
            tx(x,y,f'{v:+.1f}',11.5,'white' if alpha>.65 else navy,'center',True)
    for row,(g,lbl) in enumerate([(CUT,'Flatter · share cuts'),(P,'Flatter · all plans')]):
        y=.261-.06*row
        tx(.035,y,lbl,10.8,navy if not row else grey,bold=not row)
        for x,c in zip(cols,COLS):
            tx(x,y,f'{(g[c]<0).sum()}/{g[c].count()}',11,navy if not row else grey,'center',not row)
    tx(.035,.122,'30y less 10y yield change, bp',10,navy,bold=True)
    tx(.296,.122,'■  Flatter',10,teal,bold=True)
    tx(.394,.122,'■  Steeper',10,orange,bold=True)
    tx(.525,.122,'Background through January is not caused by the event.',10,grey)
    tx(.035,.061,'Japan MOF initial plans and reference rates, 2010–26. Tokyo closes. December ends at the last local close on or before 31 Dec.',9.3,grey)
    fig.savefig(D/'charts'/'t09.png',dpi=155,facecolor='white')
    plt.close(fig)


if __name__=='__main__':
    generate()
    chart()
