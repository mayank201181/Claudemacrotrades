"""Window sensitivity, coverage, and links to all the broad-universe overlays."""
from pathlib import Path
import json
import hashlib

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Patch

import figures
from paths import alias, MAIN, METHODS, HORIZONS
from wide import WIDTHS
from atlas import table
from current_text import amount,medrange
from read_windows import summary


def width_diagnostic(temp,src,df,folder):
    rows=[]
    series={}
    watch=['SPX','BASKET','NDX','RSP','SOX','XLK','BKX','XLU','XLE','HYG','SX5E','NKY','HSI','KOSPI',
           'EURUSD','GBPUSD','AUDJPY','DXY','US10Y','US2Y10Y','VIX','BRENT','GOLD','COPPER','BTCUSD']
    for r in src[src.matches>0].itertuples():
        a=r.asset
        alive=pd.read_parquet(temp/a/'matches.parquet')
        if r.restricted:
            continue
        hist=pd.read_parquet(temp/a/'episodes.parquet')
        if a=='BASKET':
            hist=hist[hist.leg=='SPX']
        hist=hist.set_index('end')
        for method,x in alive.groupby('method',sort=False):
            ww=np.arange(5,max(756,int(r.max_width))+1)
            slots=np.full((len(ww),5),-1,dtype=int)
            it=hist.index.get_indexer(x.end)
            assert it.min()>=0
            slots[x.window.to_numpy()-5,x['rank'].to_numpy()-1]=it
            usable=(slots>=0).all(axis=1)
            for h in HORIZONS:
                moves=hist[f'next_{h}'].to_numpy()[slots[usable]]
                median=np.median(moves,axis=1)
                if h==20 and method=='vol' and a in watch:
                    series[a]=np.full(len(ww),np.nan)
                    series[a][usable]=np.median(hist.next_20_vol.to_numpy()[slots[usable]],axis=1)
                sign=np.sign(median)
                rows.append(dict(asset=a,leg=hist.leg.iloc[0],method=method,horizon=h,
                    as_of=r.last,full_windows=len(median),higher=int((median>0).sum()),
                    flat=int((median==0).sum()),lower=int((median<0).sum()),
                    distinct_endpoints=len(np.unique(slots[usable])),
                    sign_changes=int(((np.diff(ww[usable])==1)&(np.diff(sign)!=0)).sum()) if len(sign) else 0,
                    smallest_median=median.min() if len(median) else None,
                    largest_median=median.max() if len(median) else None,unit=hist.unit.iloc[0]))
    table(pd.DataFrame(rows),folder/'sensitivity.csv')
    keys=[a for a in watch if a in series]
    if not keys:
        return
    grid=np.stack([series[k][:len(WIDTHS)] for k in keys])
    figures.init()
    f=plt.figure(figsize=(7.4,11.1))
    figures.section(f,'WINDOW SENSITIVITY',str(src.loc[src.asset=='SPX','last'].iloc[0]),.963)
    figures.txt(f,.055,.915,'What changes with the lookback?',18.3,figures.INK,'bold')
    figures.txt(f,.055,.87,'Median move 20 sessions later, in units of 20-day volatility.',11,figures.CALM)
    figures.txt(f,.055,.84,'Each column draws on five paths. Adjacent columns reuse history.',10.7,figures.CALM)
    ax=f.add_axes([.224,.192,.73,.62])
    cm=LinearSegmentedColormap.from_list('sign',['#963902','#f3b286','#f5f4ee','#8ec8ce','#005381'])
    cm.set_bad('#CFD4D8')
    art=ax.imshow(grid,cmap=cm,origin='upper',aspect='auto',interpolation='nearest',
                  vmin=-1.25,vmax=1.25,extent=(4.5,756.5,len(keys)-.5,-.5))
    ax.set_yticks(range(len(keys)),['Basket SPX' if k=='BASKET' else k for k in keys])
    for i in range(1,len(keys)):
        ax.axhline(i-.5,color='white',lw=1.55)
    xticks=[5,60,120,250,378,504,630,756]
    ax.set_xticks(xticks)
    ax.tick_params(labelsize=9.7,pad=5)
    ax.set_xlabel('Lookback in observed sessions',fontsize=10,labelpad=9)
    cb=f.colorbar(art,cax=f.add_axes([.224,.102,.73,.018]),orientation='horizontal',ticks=[-1.25,-.5,0,.5,1.25])
    cb.ax.set_xticklabels(['≤−1.25σ','−0.5σ','0','+0.5σ','≥+1.25σ'])
    cb.ax.tick_params(labelsize=9.4)
    figures.txt(f,.055,.048,'Blue means higher, including yields and volatility. Grey means fewer than five.',9.45,figures.CALM)
    figures.txt(f,.055,.026,'The basket row shows SPX on its common clock. Each row ends on its own last close.',9.1,figures.CALM)
    f.savefig(folder/'sensitivity.png',dpi=145,metadata={'Software':'C04 · Matplotlib'})
    plt.close(f)


def report(out,temp,src,df,catalog,cutoff):
    width_diagnostic(temp,src,df,out)
    full=src.loc[src.matches.gt(0)].copy()
    summaries=[]
    for a,g in df.groupby('asset',sort=False):
        q=summary(g)
        q.insert(0,'asset',a)
        q.insert(1,'window',g.window.iloc[0])
        summaries.append(q)
    table(pd.concat(summaries,ignore_index=True),out/'analogs_spread.csv')
    charts=[]
    for r in full.itertuples():
        slug=catalog[r.asset]
        png='' if r.restricted else ('../charts/' if r.code in MAIN or r.asset=='BASKET' else 'charts/')+r.asset+'.png'
        if png:
            assert (out/png).is_file(),png
        charts.append(dict(asset=r.asset,offline_file=slug,chart=slug+f'#{r.asset}/{int(r.chart_window)}/vol/0',
                  default_png=png,displayed='SPX' if r.restricted else 'six legs' if r.asset=='BASKET' else r.asset))
    ct=pd.DataFrame(charts)
    table(ct,out/'chart_index.csv')
    available=ct.set_index('asset')
    links=' · '.join('['+p[6:-5].replace('_','–')+']('+p+')' for p in sorted(set(catalog.values())))
    lines=['# Every daily lookback','',
        f'**{len(full):,} searchable markets and baskets.** The search covers every length from 5 to 756 observations. '
        f'Of {int(full.widths.sum()):,} available volatility-adjusted windows, {int(full.full_widths.sum()):,} have all five histories. '
        f'The three lenses retain {int(full.matches.sum()):,} path references, frequently to the same dates.', '',
        '**Download a chart book by symbol** · '+links,'',
        'Open a downloaded file in a modern browser. Select the instrument, type the exact number of sessions or drag the slider, then choose volatility, shape or time warping. '
        'The dark path ends at zero. Each coloured legend gives both dates and the end of the historical continuation. Select a row to isolate that comparison. '
        'The six-market view has a leg selector. Offline chart IDs take the form `#SPX/120/vol/0`.','',
        f'Observation cutoff {cutoff:%d %b %Y, %H:%M UTC}. All lengths use the [core rules](../method.md). '
        'For Bitcoin the search continues through three full calendar years of seven-day trading. Gaps exceeding 14 calendar days break a path. '
        'A latest observation more than 14 calendar days behind the market clock is not a current comparison. '
        'The ledger includes the instrument-specific latest date and missing histories.','',
        '[Snapshot matches](analogs_now.csv) · [Counts and ranges](analogs_spread.csv) · [Coverage](coverage.csv) · '
        '[All lengths](windows/) · [Sensitivity](sensitivity.csv) · [Chart index](chart_index.csv) · [Source receipts](sources.csv.gz)','',
        '![Twenty-session medians across the entire lookback axis](sensitivity.png)','',
        '## How much history supports the comparisons?','',
        '|Group|In inventory|Searchable|All 752 lengths with 5 matches|',
        '|---|---:|---:|---:|']
    for g,z in src.groupby('asset_class'):
        lines.append(f'|{g}|{len(z)}|{(z.matches>0).sum()}|{z.full_widths.ge(len(WIDTHS)).sum()}|')
    lines+=['','Coverage counts include individual curves, spreads, index funds and indices. Several track the same underlying market. '
            'The six-market basket counts once. No addition across instruments or horizons produces independent evidence.','',
            '## Instrument conventions','',
            '- For futures and price indices, positive means a higher price. Most funds use split-adjusted exchange closes without reinvested distributions. '
            'The DAX series follows its published index convention. The [cash inventory](../../cash_extended_notes.md) and [fund list](../../supplement_notes.md) separate tracking funds from their benchmarks. '
            'The WTI and gas close-to-next-open links remove any genuine movement across that interval along with the roll. '
            'Front Brent, gold, silver and copper retain vendor switch effects. See [contract conventions](../../cash_notes.md).',
            '- For spot FX, a rise means more of the second currency per unit of the first. Only complete [17:00 New York rolls](../../extended_fx_notes.md) qualify. '
            'Missing onshore hours can prevent a match even if a local fixing exists. Twenty complete rolls can span far more than four weeks. '
            'Check [elapsed days by currency](../fx_continuity.md#elapsed-time-by-pair) and '
            '[direct quote discrepancies](../fx_triangles.md). The dollar index has its own clock.',
            '- For [curves](../../curves_notes.md), units are bp. A slope is longer minus shorter. A butterfly is twice the middle rate less both wings. '
            'Only common, observed dates enter. UK zero coupons are separate from UK10Y. Unavailable legs are explicit.',
            '- For [restricted credit data](../../credit_notes.md), the public comparison shows SPX after matching the spread. '
            'The date belongs to the credit match. Equity observation windows end on or before that date. '
            'Historical spread levels, paths and changes stay in the private work folder. HYG and LQD are ETF prices, with duration exposure.',
            '- The single published HTML files contain only derived display coordinates. All searches use unrounded inputs. '
            'Displayed paths differ by at most 0.0011 daily volatility units from direct rebasing. Public lookup distances and moves are stored as float32 after ranking.',
            '', '## Read any selection without rerunning the scan','',
            '```bash','python code/read_windows.py SPX 153 --method dtw','python code/read_windows.py BASKET 252 --method shape','```','',
            'Use the reader from the research directory. In each alphabet partition, join matches to outcomes on **asset and end**, and to support on **asset and window**. '
            'For a basket this expands to six legs. Rank is within asset, method and length. The shape distance is one minus the correlation. '
            'The reader also returns z-scored Euclidean distance for the same ordering. '
            'In sensitivity.csv, each row counts signs of medians across fully populated lookbacks. Missing columns do not constitute a direction.','',
            '## Snapshot by market','',
            'Figures show the 120-session volatility match where supported. Each row gives a historical 20-session distribution. '
            'A star indicates a lag versus the expected market date. Credit rows labelled SPX and the basket report SPX outcomes.','']
    for g,z in full.groupby('asset_class'):
        lines.extend([f'### {g}','','|Instrument|History starts|Latest|Window|Closest end|Higher|Median and range|','|---|---|---|---:|---|---:|---:|'])
        for r in z.itertuples():
            a=r.asset
            b=df[df.asset.eq(a)]
            if a=='BASKET':
                b=b[b.leg=='SPX']
            png=available.loc[a,'default_png']
            tag=a+(' → SPX' if r.restricted else '')
            ref=png or available.loc[a,'chart']
            lines.append(f'|[{tag}]({ref})|{r.first}|{r.last}'+(' ★' if r.stale_days else '')+
                f'|{int(r.chart_window)}|{b.end.iloc[0]}|{(b.next_20>0).sum()}/{len(b)}|{medrange(b,20,b.unit.iloc[0])}|')
        lines.append('')
    lines+=['## No comparison','']
    for kind,grp in src.loc[src.matches==0].groupby('issue',sort=True):
        lines+=[f'- {kind} · '+', '.join(grp.asset)]
    lines+=['','See [source availability](../../sources_wanted.md) for unavailable histories. A proxy retains its own symbol, currency and start.','']
    (out/'analogs_now.md').write_text('\n'.join(lines).replace('\\'+chr(96),chr(96)))
    manifest=dict(as_of_utc=cutoff.isoformat(),width_min=int(WIDTHS.min()),width_max=int(WIDTHS.max()),crypto_max=int(src.loc[src.asset=='BTCUSD','max_width'].fillna(0).max()),
                  searches=int(full.widths.sum()),retained=int(full.matches.sum()),width_date_pairs=int(full.evaluated.sum()),
                  inventory=len(src),searchable=len(full),outputs={})
    for p in sorted(out.rglob('*')):
        if p.is_file() and p.name not in {'checks.csv','manifest.json'}:
            assert p.stat().st_size<20_000_000,p.name
            manifest['outputs'][str(p.relative_to(out))]=hashlib.sha256(p.read_bytes()).hexdigest()
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
