"""Fixed comparison and matched-pair tables for item 3."""
import numpy as np
import pandas as pd

from minutes import save


def describe(sample, asset, q, field='hit'):
    r=q[q[field].notna()]
    out=dict(asset=asset,sample=sample,outcome=field,n=len(r),hits=r[field].sum(),
             fraction=r[field].mean())
    if field=='hit':
        out.update(flat_second=int(r.second_points.eq(0).sum()),
                   median_gross_points=(r.second_points*np.sign(r.first_points)).median(),
                   mean_net_price_bp=r.end_price_bp.mean(),median_net_price_bp=r.end_price_bp.median(),
                   net_positive=r.end_price_bp.gt(0).sum(),paths=r.end_price_bp.count(),
                   median_worst_price_bp=r.worst_price_bp.median(),
                   median_best_price_bp=r.best_price_bp.median())
    return out


def summarize(x,controls,foreign):
    rows=[]
    pairs=[]
    sizes=[]
    dealer=pd.read_csv('tables/3_dealer.csv',parse_dates=['date'])
    for asset,allrows in x.groupby('asset'):
        z=allrows[allrows.action_bp.gt(0)]
        h=z[z.hit.notna()]
        broker=dealer[dealer.asset.eq(asset)&dealer.action_bp.gt(0)]
        for label,g in [('all minutes',allrows),('hikes',z),('holds',allrows[allrows.action_bp.eq(0)]),
                        ('cuts',allrows[allrows.action_bp.lt(0)]),('non-hikes',allrows[allrows.action_bp.le(0)]),
                        ('official clock hikes',z[z.status.eq('official')]),
                        ('complete grid hikes',z[z.missing_bars.eq(0)]),
                        ('available in D14 hikes',z[z.scan_m30.notna()&z.scan_m60.notna()]),
                        ('outside roll watch hikes',z[~z.roll_watch]),
                        ('dealer hikes',broker),('dealer paired hikes',broker[broker.exchange_hit.notna()]),
                        ('dealer-only coverage hikes',broker[broker.exchange_hit.isna()])]:
            for field in ('hit','next_hit','overlap_hit'):
                rows.append(describe(label,asset,g,field))
        comp=controls[controls.asset.eq(asset)]
        for label,g in comp.groupby('kind'):
            rows.append(describe(label,asset,g))
        for label in ['same day','same clock']:
            group=comp[comp.kind.eq(label)].groupby('anchor').hit
            matched=h.set_index('date')[['hit']].join(group.mean().rename('matched_hit'))
            matched['n_matches']=group.count()
            matched['difference']=matched.hit-matched.matched_hit
            matched['kind']=label
            matched['asset']=asset
            pairs.append(matched.reset_index())
        for label,g in [('all minutes',allrows),('hikes',z),('official hikes',z[z.status.eq('official')]),
                        ('last 20 minutes releases',allrows.tail(20))]:
            for name,col in [('14:00-14:30','first_points'),('14:30-15:00','second_points')]:
                # Size, not conditional hit rate. Include unchanged signed moves.
                a=g[col].dropna().abs()
                sizes.append(dict(asset=asset,sample=label,clock_et=name,n=len(a),
                                  p25_points=a.quantile(.25),median_points=a.median(),
                                  p75_points=a.quantile(.75),median_32nds=32*a.median(),
                                  median_price_bp=(a*1e4/g.loc[a.index,'p0' if col=='first_points' else 'p30']).median()))
    for (bank,asset,source),panel in foreign.groupby(['kind','asset','source']):
        for label,subset in [('all',panel),('hikes',panel[panel.action_bp.gt(0)])]:
            rows.append(describe(f'{bank} {source} {label}',asset,subset))
    save(pd.DataFrame(rows),'comparisons')
    match=pd.concat(pairs,ignore_index=True)
    save(match,'matched')
    m=match.dropna(subset=['difference']).groupby(['asset','kind'])
    save(m.agg(anchors=('hit','size'),hits=('hit','sum'),rate=('hit','mean'),
               matched_rate=('matched_hit','mean'),mean_gap=('difference','mean'))
         .reset_index(),'matched_summary')
    save(pd.DataFrame(sizes),'usual')
