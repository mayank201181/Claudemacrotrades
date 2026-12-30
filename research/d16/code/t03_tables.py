"""Human-readable extract with ordinary and all-day references in the same row."""
import pandas as pd
import numpy as np
from t03_events import OUT
from t03_markets import WINDOWS, UNITS, CLOSE, START

HEADERS = {'++':'Both beat', '--':'Both miss', '+-':'Beat / miss', '-+':'Miss / beat',
           '00':'Ordinary', 'opposed':'Opposite', 'paired':'All paired'}
WINDOW = {'m30':'+30m', 'm60':'+60m', 'close':'D0 close', 'next':'Next close',
          'close_to_next':'D0 close → next close'}
ASSET = {'EURUSD':'EUR/USD','FGBL':'Bund', 'FGBS':'Schatz','BTP_Bund':'BTP−Bund cash',
         'FBTP_proxy':'BTP underperformance proxy','ER':'Euribor, deferred','ERZ6':'Euribor Dec 2026',
         'FGBSset':'Schatz daily', 'FGBLset':'Bund daily', 'ERset':'Euribor daily','BundCFD':'Bund CFD'}


def cell(r):
    if not r.n:
        return '0 obs'
    return f'{int(r.up)}/{int(r.n)} · {r["median"]:+.2f} · {r.median_abs:.2f}'


def report():
    q = pd.read_csv(OUT/'t03_reactions.csv')
    p = q[q.split.eq('overall')].set_index(['asset','window','packet'])
    rows = ['# Euro flash HICP and core, paired observations',
            'All numbers are **up / n · signed median · median absolute move** in the units shown. '
            'Each row includes its ordinary and unconditional comparisons. Up means price up for futures and FX, '
            'spread wider for cash or BTP price underperformance for the proxy. Negative, flat and positive counts and '
            'all other combinations are in [reactions](t03_reactions.csv). Zero observations means the mark is unavailable.',
            'Headline is first. Both signs compare the actual to its own calendar forecast. Ordinary means both exactly '
            'as forecast. The 160 paired announcements run from 30 Aug 2013 to 1 Dec 2026. '
            'The next close is the next weekday with an exact mark required on **both** weekdays. No reaction crosses a year-end. '
            'See [sources, clocks and contract rules](t03_notes.md).']
    tags = ['-+','+-','--','++','00','paired']
    for name,asset in ASSET.items():
        rows.extend([f'## {asset} · {UNITS[name]}',
                     f'From {START.get(name,"immediately before the release")} to each endpoint, except the final incremental row. '
                     f'Close at {CLOSE[name]}.',
                     '| Horizon | '+' | '.join(HEADERS[t] for t in tags)+' |\n|---|'+'---:|'*len(tags)+'\n'+'\n'.join(
                         '| '+WINDOW[w]+' | '+' | '.join(cell(p.loc[(name,w,t)]) for t in tags)+' |'
                         for w in WINDOWS if p.loc[(name,w,'paired'),'n'])])
    s = pd.read_csv(OUT/'t03_splits.csv')
    s = s[(s.asset=='EURUSD') & (s.window=='m60')].set_index(['split','bucket','packet'])
    rows.extend(['## EUR/USD pre-release splits',
                 'Last complete price before the announcement → +60 minutes, pips. '
                 'State is through the last preceding close only. Compare the seven opposed prints with the same state '
                 'on every paired release, then all 160. Missing data are a separate bucket. '
                 'See [all markets, horizons and states](t03_splits.csv).'])
    groupnames = dict(w5='5d',w21='21d',ma50='vs 50d',ma200='vs 200d',rv='20d RV / prior-year median',
                      y5='US 2y 5d',y21='US 2y 21d',de5='DE 2y 5d',de21='DE 2y 21d',
                      pos='EUR net',pctile='EUR percentile')
    lines = ['| Prior state | Miss / beat | Beat / miss | Opposite | Same state, paired | All paired |',
             '|---|---:|---:|---:|---:|---:|']
    for feature,bucket in s.index.droplevel('packet').unique():
        if not s.loc[(feature,bucket,'paired'),'n']:
            continue
        values = [cell(s.loc[(feature,bucket,t)]) for t in ('-+','+-','opposed','paired')]
        values += [cell(p.loc[('EURUSD','m60','paired')])]
        lines.append('| '+groupnames[feature]+' '+bucket+' | '+' | '.join(values)+' |')
    rows.append('\n'.join(lines))
    rows += ['## What had the country releases already shown?',
             'EUR/USD pips from immediately before the euro release to +60 minutes. '
             'The country flags require Spain, France and Germany to have released before that minute. '
             'Annual-only results remove every French monthly fallback from the known groups.']
    lines = ['| Prior releases | Miss / beat | Beat / miss | Both miss | Both beat | Same state, paired | All paired |',
             '|---|---:|---:|---:|---:|---:|---:|']
    for mode in ['countries','annual only']:
        for flag in ['three misses','three beats','mixed or flat','unknown']:
            d = q[(q.asset=='EURUSD') & (q.window=='m60') & (q.split==mode) & (q.bucket==flag)].set_index('packet')
            values = [cell(d.loc[t]) if t in d.index else '0 obs' for t in ('-+','+-','--','++','paired')]
            values += [cell(p.loc[('EURUSD','m60','paired')])]
            lines.append('| '+mode+' · '+flag+' | '+' | '.join(values)+' |')
    rows.append('\n'.join(lines))
    (OUT/'t03_tables.md').write_text('\n\n'.join(rows)+'\n')


if __name__=='__main__':
    report()
