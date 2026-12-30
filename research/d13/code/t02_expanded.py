"""Independent late-discovered wire archive. Keep the first pass and show the union."""
import pandas as pd
from clocks import csi
from daily import analyze
from event_stats import save
from t02_markets import assets
from t02_study import DATA, RANK, calendar, fading
from t03_receipts import receipt


def main():
    wires = pd.read_csv(DATA/'t02_wire_sources.csv',dtype=str,keep_default_na=False)
    for row in wires.itertuples():
        for key,expected in receipt(row.report,row.ref,row.anchor).items():
            assert getattr(row,key)==expected
    first = pd.read_csv(DATA/'t02_sources.csv',dtype=str,keep_default_na=False)
    q = pd.concat([first[first.group.ne('secondary')],wires[wires.group.isin(RANK)]],
                  ignore_index=True).sort_values('report',kind='stable')
    context = wires[~wires.group.isin(RANK)]
    out = {key:[] for key in ('paths','stats','fades','nearest','turns','delayed','delayed_paths','context')}
    for asset,sector,s in assets():
        fx = asset=='AUDUSD'
        grid = s if fx else csi()
        clock = None if fx else '15:00'
        def relevant(ann):
            if sector=='*':
                return ann
            hit = ann.sector.str.contains(sector,regex=False)
            if sector=='L':
                # Battery orders also map to the upstream input in the expanded pass.
                hit |= ann.sector.str.contains('B',regex=False)
            return ann[hit]
        kwargs = dict(asset=asset,code='232741' if fx else None,early=not fx)
        ev,stats,near,_,turns = analyze(s,calendar(grid,relevant(q),clock,RANK),**kwargs)
        for k,t in [('paths',ev),('stats',stats),('nearest',near),('turns',turns)]:
            out[k].append(t)
        out['fades'].append(fading(s,ev,asset,'expanded'))
        if not fx:
            # Shift only date-only incremental rows. Preserve all first-pass clocks.
            shifted = relevant(q).copy()
            delayed = shifted.id.str.startswith('t02-W') & shifted.clock_bj.eq('')
            shifted.loc[delayed,'clock_bj'] = '23:59:59'
            events = calendar(grid,shifted,clock,RANK)
            alt,metric,*_ = analyze(s,events,**kwargs)
            out['delayed_paths'].append(alt)
            out['delayed'].append(metric[metric.split.isin(['all']+['group '+k for k in RANK])])
            out['fades'].append(fading(s,alt,asset,'expanded, wire dates delayed'))
        more = relevant(context)
        if len(more):
            g = calendar(grid,more,clock,['industry','maintenance'])
            raw,*_ = analyze(s,g,**kwargs)
            out['context'].append(raw)
    for name,parts in out.items():
        save(pd.concat(parts),DATA/f't02_expanded_{name}.csv',index=name not in ('stats','fades','delayed'))


if __name__=='__main__':
    main()
