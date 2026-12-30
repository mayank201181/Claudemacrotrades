"""Readable companions to the machine-readable D16 credit tables."""
from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP
import pandas as pd
D=Path(__file__).resolve().parents[1]/'details'
layer=pd.read_csv(D/'t05_layers.csv')
gap=pd.read_csv(D/'t05_gap.csv')
linked=pd.read_csv(D/'t05_linked.csv')
state=pd.read_csv(D/'t05_state.csv')
paths=pd.read_csv(D/'t05_paths.csv')
layers=layer.set_index(['era','layer','regime','asset','h'])
cuts=state.set_index(['layer','split','bucket','asset','h'])
lines=[]
write=lines.append

def table(header,rows):
    write('')
    write('| '+' | '.join(header)+' |')
    write('|'+'---|'+'---:|'*(len(header)-1))
    for row in rows:
        write('| '+' | '.join(map(str,row))+' |')
    write('')


def rate(z,med=False):
    def side(k,n,v):
        if n==0:
            return '—'
        rounded=Decimal(str(v)).quantize(Decimal('0.01'),rounding=ROUND_HALF_UP)
        return f'{k:,}/{n:,}'+(f' · {rounded:+.2f}' if med else '')
    return side(z.hits,z.n,z['median'])+' vs '+side(z.all_hits,z.all_n,z.all_median)


def entry(a,h,tag='joint',era='all',reg='all',med=False):
    return rate(layers.loc[era,tag,reg,a,h],med)


def build():
    write('# 5 · Credit and VIX tables')
    write('')
    write('[Definitions, sources, gaps and dates](t05.md) · [Every dated response](t05_paths.csv) · [Split year turns](t05_turn.csv)')
    write('')
    write('**THIN throughout.** Each cell gives hits/n for starts vs hits/n on all eligible closes. '
          'When shown, the second number on each side is the signed median change. '
          'Credit hits mean a tighter spread. All other hits mean a rise. '
          'D0 uses D−1 close to signal close. Other horizons start at the signal close and end the indicated number of NYSE sessions later. '
          'Cross-year intervals are separate. Longer horizons are background only, not caused by the event.')
    write('')
    write('## At the signal')
    assets=[('HY','HY tighter · bp'),('VIX','VIX up · pts'),('RUT','Russell up · %'),('BKX','Banks up · %'),
            ('USDJPY','USDJPY up · %'),('AUDJPY','AUDJPY up · %'),('Y10','10y up · bp'),('SPX','S&P up · %'),
            ('DXY','DXY up · %'),('VVIX','VVIX up · pts')]
    table(['Joint start','D0','+1','+2'],[[label]+[entry(a,h,med=True) for h in (0,1,2)] for a,label in assets])
    for era,heading in [('all','All years'),('2016+','After 2015')]:
        write('## '+heading)
        table(['Joint start','+5','+10','+20'],[[label]+[entry(a,h,era=era,med=True) for h in (5,10,20)] for a,label in assets])
        write('### Which layer changed the frequency?')
        write('')
        write('These are separate clocks. The joint start can occur well after the first wide spread. The low-VVIX layer requires a fresh 252-session closing low or a tie on the joint date.')
        tags=[('wide','Wide HY'),('quiet','Low VIX'),('joint','Joint'),('strict','Joint · complete ranks'),
              ('lowVVIX','VVIX low'),('jointLow','Joint + VVIX low')]
        table(['Layer','Horizon','HY tighter','VIX higher','Russell up'],
              [[label,'+'+str(h)]+[entry(a,h,tag,era) for a in ('HY','VIX','RUT')] for tag,label in tags for h in (5,10,20)])
        write('### Regime on the joint closing date')
        write('')
        write('Each sign splits both the episodes and all-date base. The curve is 10y less 2y. Fed decision compares the last meeting or exceptional decision to zero. Fed change skips holds. The final rows require all five signs to match the indicated date.')
        rows=[]
        regimes=layer.loc[(layer.layer=='joint')&(layer.regime!='all'),'regime'].unique()
        for regime in regimes:
            rows.append([regime]+[entry(a,h,'joint',era,regime) for a in ('HY','VIX','RUT') for h in (5,10,20)])
        table(['D0 regime']+[f'{a} +{h}' for a in ('HY','VIX','RUT') for h in (5,10,20)],rows)
        write('### Which market adjusted?')
        write('')
        write('Tighter HY and higher VIX are the two possible directions of adjustment. An exit means that the market is outside its original qualifying condition at the horizon, using refreshed thresholds. '
              'Direction compares all eligible dates. Exit compares all joint-flag dates, including repeat days. [Full paired denominators and all-date comparisons](t05_gap.csv).')
        y=gap[(gap.era==era)&(gap.layer=='joint')&(gap.regime=='all')]
        rows=[]
        for method in ('direction','exit'):
            for h in (5,10,20):
                row=[method,'+'+str(h)]
                for route in ('credit_only','VIX_only','both','neither'):
                    z=y[(y.h==h)&(y.route==route)&(y.measure==method)].iloc[0]
                    prefix='all_' if method=='direction' else 'flagged_'
                    row.append((f'{z.hits}/{z.n}' if z.n else '—')+f' vs {z[prefix+"hits"]}/{z[prefix+"n"]:,}')
                rows.append(row)
        table(['Method','Horizon','HY only','VIX only','Both','Neither'],rows)
        write('### When credit and shares pointed opposite ways')
        write('')
        write('Credit votes for lower linked markets when HY widens. Shares vote for higher linked markets when the S&P rises. Cells count votes for credit on conflicts only, compared with all dates of conflict. [Shares, ties and inverse VIX as a second benchmark](t05_linked.csv).')
        y=linked[(linked.era==era)&(linked.layer=='joint')&(linked.regime=='all')&(linked.benchmark=='SPX')]
        rows=[]
        for a in ('RUT','BKX','USDJPY','AUDJPY','Y10'):
            row=[a]
            for h in (5,10,20):
                z=y[(y.asset==a)&(y.h==h)].iloc[0]
                row.append((f'{z.credit}/{z.n}' if z.n else '—')+f' vs {z.all_credit}/{z.all_n:,}')
            rows.append(row)
        table(['Credit agreement','+5','+10','+20'],rows)
    write('## State before the joint episode')
    write('')
    write('Through the last native close before D0. The +5 column for each asset uses its own state. [Other horizons, assets, ties and unknowns](t05_state.csv).')
    rows=[]
    for field,cut in [('w5',0),('w21',0),('ma50',0),('ma200',0),('rv',1),('y5',0),('y21',0),('pos',0),('pctile',50)]:
        for sign in ['>','<']:
            row=[field+sign+str(cut)]
            for a in ('HY','VIX','RUT','BKX','USDJPY','AUDJPY','Y10'):
                idx=('joint',field,sign+str(cut),a,5)
                row.append(rate(cuts.loc[idx]) if idx in cuts.index else 'n/a')
            rows.append(row)
    table(['Prior split','HY tighter','VIX up','RUT up','BKX up','USDJPY up','AUDJPY up','10y up'],rows)
    write('## Dates and responses')
    write('')
    write('First joint close to +5 NYSE close. Percent changes for equities and FX, bp changes for HY and the 10y, points for VIX. [All starts and regime levels](t05_cases.csv).')
    y=paths[(paths.layer=='joint')&(paths.h==5)]
    assets=['HY','VIX','RUT','BKX','USDJPY','AUDJPY','Y10','SPX']
    table(['Signal','End']+assets,[[v.signal,v.end]+[f'{v[a]:+.2f}' for a in assets] for _,v in y.iterrows()])
    write('## Five nearest by market')
    write('')
    write('Ranked separately against the state through 17 Dec 2026 before the 18 Dec joint start. Entries give the historical signal date and +5 result, in the units above. [All distances, end dates, +10, +20 and the separate layers](t05_nearest.csv).')
    n=pd.read_csv(D/'t05_nearest.csv')
    n=n[(n.layer=='joint')&(n.h==5)]
    rows=[]
    for a in assets:
        rows.append([a]+[f'{z.date} · {z.change:+.2f}' for z in n[n.asset==a].itertuples()])
    table(['Market','1','2','3','4','5'],rows)
    (D/'t05_tables.md').write_text('\n'.join(lines).rstrip()+'\n')


if __name__=='__main__':
    build()
