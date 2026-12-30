"""Event paths in chronological order, with matched comparison tables for T03."""
from pathlib import Path
import os
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/'data'
os.environ.setdefault('MPLCONFIGDIR', str(ROOT/'.cache'/'t03'/'mpl'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

INK,TEAL,ORANGE = '#122942','#087E7D','#C45D27'
MUTE,LINE = '#4B6175','#D3E0E5'
p = pd.read_csv(DATA/'t03_paths.csv')
m = pd.read_csv(DATA/'t03_matched.csv')
assets = ['CSI 300','HSCEI','USDCNH']
view = p[(p.asset=='CSI 300')&p.group.eq('formal')&p.d2.notna()].copy()
view['dt'] = pd.to_datetime(view.date)
b = m[(m.asset=='CSI 300')&m.prior_index.eq('CSI 300')&m.month_sign.eq('all') & m.split.eq('formal')
      &m.metric.eq('d2')&m.timing.eq('primary')].iloc[0]
assert len(view)==b.n and int((view.d2>0).sum())==b.above
fig=plt.figure(figsize=(10.6,6.5),facecolor='white')
fig.text(.045,.925,'CSI 300 after official backing for a stabilisation mechanism',fontsize=15.8,weight='bold',color=INK)
fig.text(.045,.873,'Last pre-report close to two sessions after the first eligible close (D0). No purchase or new facility reported in these rows.',fontsize=9.5,color=MUTE)
fig.text(.045,.817,f"Above the starting close on {b.above}/{b.n} dates   •   All sessions {b.base_above:,}/{b.base_n:,}, median {b.base_median:+.2f}%",fontsize=10.8,color=INK,weight='bold')
ax=fig.add_axes([.185,.19,.60,.555])
ax.set_xlim(-4,5.1)
ax.set_ylim(-.6,len(view)-.4)
ax.set_xticks([-4,-3,-2,-1,0,1,2,3,4,5])
ax.xaxis.set_major_formatter(FuncFormatter(lambda x,_:f'{x:+.0f}%' if x else '0'))
ax.tick_params(length=0,labelsize=8.8,colors=MUTE,pad=4)
ax.set_axisbelow(True)
ax.grid(axis='x',color=LINE,lw=.75)
ax.axvline(0,lw=.9,color=INK)
ax.axvline(b.base_median,lw=1.1,color=MUTE,ls=(0,(2,2)))
ys=range(len(view)-1,-1,-1)
ax.barh(ys,view.d2,color=[ORANGE if i else TEAL for i in view.role],height=.62)
ax.set_yticks(list(ys),view.dt.dt.strftime('%d %b %Y'))
for side in ax.spines.values():
    side.set_visible(False)
for y,x in zip(ys,view.itertuples()):
    h=ax.get_position().y0+ax.get_position().height*(y+.6)/(len(view)+.2)
    fig.text(.83,h,f'{x.d2:+.2f}%',ha='right',va='center',color=INK,fontsize=8.7)
    fig.text(.945,h,f'{x.csi300_month:+.2f}%',ha='right',va='center',color=ORANGE if x.csi300_month>0 else MUTE,fontsize=8.7)
for xpos,title in [(.18,'D0 date'),(.83,'By +2'),(.945,'Prior 21')]:
    fig.text(xpos,.757,title,ha='right',color=MUTE,fontsize=9,weight='bold')
fig.text(.045,.105,'■  Wider framework',color=TEAL,fontsize=10,weight='bold')
fig.text(.259,.105,'■  Explicit Huijin backing',color=ORANGE,fontsize=10,weight='bold')
fig.text(.537,.105,'Prior 21 shows the return through the pre-event close.',color=MUTE,fontsize=9.1)
fig.text(.045,.055,'2015 to 25 Dec 2026. Complete paths only. Dotted line shows the ordinary median. Reports cluster and their windows can overlap.',color=MUTE,fontsize=8.8)
fig.savefig(ROOT/'charts'/'t03.png',dpi=165,facecolor='white')

lines=['# Equity support by prior index performance','',
       'Each cell shows positive counts then median %, events · all comparable dates. Both are measured from the last pre-report close to the first eligible mark D0 or to one or two venue closes later. Comparators start in 2015 and end 25 Dec 2026 in Shanghai and 24 Dec for Hong Kong and New York. Uses the same prior-index sign on both sides. A rise in USDCNH is a weaker CNH.','',
       'THIN denotes ten or fewer complete paths. The [matched table](../data/t03_matched.csv) gives all thin dates and illustrative binomial tails. [Year-end legs](../data/t03_turns.csv) use the last close on or before 31 December. [Alternate date results](../data/t03_timing_stats.csv) and [ledger definitions](t03_notes.md) identify the clock exposure.','']
labels={'words':'General statements','formal':'Institutional backing','role only':'Of which explicit Huijin role',
        'role incl mixed tools':'Huijin role incl. mixed tools','cash':'Huijin ETF intervention',
        'credit':'Executed lending or swaps','tools':'Facility terms or tenders','rules':'Administrative rules',
        'disclosure':'Retrospective holdings','all':'All support records'}
for asset in assets:
    lines += ['## '+asset,'']
    for index in ['CSI 300','HSCEI']:
        if asset=='CSI 300' and index=='HSCEI':
            continue
        lines += [f'### Prior {index} move over 21 sessions through the last pre-report close','',
                  '| Announcement | Prior month | D0 | +1 | +2 |','|---|---|---:|---:|---:|']
        frame=m[(m.timing=='primary')&m.asset.eq(asset)&m.prior_index.eq(index)]
        for code,label in labels.items():
            for state in ('all','up','flat or down'):
                row = frame[frame.split.eq(code)&frame.month_sign.eq(state)].set_index('metric')
                if not len(row) or row.n.max()==0:
                    continue
                cells=[label,state]
                for key in ['d0','d1','d2']:
                    r=row.loc[key]
                    cell=(f"{r.above}/{r.n} {r['median']:+.2f} · {r.base_above}/{r.base_n} {r.base_median:+.2f}"+
                          (' THIN' if r.n<=10 else '')) if r.n else '—'
                    cells.append(cell.replace('-0.00','0.00'))
                lines.append('| '+' | '.join(cells)+' |')
        lines.append('')
lines += ['The explicit role cut is a subset of institutional backing. Including mixed tools also admits the May 2025 consolidation of existing quotas. Interventions with other announcements on the same session take priority. See the [event paths](../data/t03_paths.csv) for the source IDs and [current state](../data/t03_target.csv) for endpoints.','']
(ROOT/'detail'/'t03_tables.md').write_text('\n'.join(lines))
