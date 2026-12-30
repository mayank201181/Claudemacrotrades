"""Render the full-by-product tables from stored descriptive counts and event paths."""
import json
import pandas as pd

from common import ROOT, CACHE
from clocks import csi
from daily import paths
from event_stats import save, summarize
from t02_markets import FUT,EQUITY

DATA = ROOT/'data'
keys = ['csi','ny_AUDUSD','TFF_232741','US2Y']+['t02_'+v[0] for v in {**FUT,**EQUITY}.values()]
marks = [json.loads((CACHE/(k+'.audit')).read_text()) for k in keys]
pd.DataFrame(marks).to_csv(DATA/'t02_marks.csv',index=False)

def render(expanded=False):
    stem = 't02_expanded_' if expanded else 't02_'
    stats = pd.read_csv(DATA/f'{stem}stats.csv')
    title = '# Capacity curbs by instrument'
    if expanded:
        title += ' including the additional press archive'

    lines = [title,
             '',
             'Each cell gives the event median % (n) · all valid dates median % (n), 2015 to 25 Dec 2026, through 24 Dec for AUDUSD and 30 Dec 2022 for thermal coal. Products listed later start on their own first usable date. '+
             'From the close before the dated report to the first eligible close D0, then to the close one, two and sixty trading sessions after D0. '+
             '**+60 is background only, not caused by the event.** The last column counts nonzero D0 moves at least half reversed by +2, in either direction, events · all dates.',
             '',
             'THIN marks ten or fewer events. [Dates, positive counts, ordinary counts and descriptive binomial tails](../data/t02_stats.csv) · '+
             '[All year-crossing paths in two legs](../data/t02_turns.csv) · [Timing sensitivity](../data/t02_timing_stats.csv) · [Source notes](t02_notes.md).',
             '']
    for group,subtitle in [('words','Statements without a target'),('quota','Quotas, deadlines and explicit bans'),
                        ('shutdown','Observed equipment removal'),('rule','Rules, inspections and enforcement'),
                        ('power','Power rationing and corrections')]:
        lines.extend(['## '+subtitle,'',
                      '| Asset | D0 | +1 | +2 | +60 background | Half reversed by +2 |',
                      '|---|---:|---:|---:|---:|---:|'])
        a = stats[stats.split.eq('group '+group)]
        for asset,x in a.groupby('asset',sort=False):
            frame=x.set_index('metric')
            if frame.loc['d0','n']==0:
                continue
            row = [asset]
            for h in ['d0','d1','d2','d60','fade']:
                r = frame.loc[h]
                if r.n==0:
                    row.append('—')
                    continue
                cell = (f'{r.above}/{r.n} · {r.base_above}/{r.base_n}' if h=='fade' else
                        f"{r['median']:+.2f} ({r.n}) · {r.base_median:+.2f} ({r.base_n})")
                row.append(cell.replace('-0.00','0.00')+(' THIN' if r.n<=10 else ''))
            lines.append('| '+' | '.join(row)+' |')
        lines.append('')
    lines.extend(['A dash means no completed path. Assets with no eligible D0 in a group are omitted. '+
                  'The [instrument ledger](../data/t02_paths.csv) keeps missing observations. The [fades table](../data/t02_fades.csv) also requires a positive or negative D0 separately, and matches the sign and the prior month to ordinary dates.',''])
    text = '\n'.join(lines)
    if expanded:
        text = text.replace('../data/t02_', '../data/t02_expanded_').replace('expanded_timing_stats','expanded_delayed')
    (ROOT/'detail'/f'{stem}tables.md').write_text(text)


def clock_check():
    """Attribute each eligible CSI date to its leading statement and show clock concentration."""
    issuer = pd.concat([pd.read_csv(DATA/f't02_{key}.csv',index_col='id')
                        for key in ('sources','wire_sources')],verify_integrity=True)
    files = {'primary':'paths','alternate':'timing_paths'}
    if (DATA/'t02_expanded_paths.csv').exists():
        files['expanded'] = 'expanded_paths'
    controls = paths(csi()).loc['2015':]
    controls = controls[controls.d0>0]
    records = []
    for timing,source in files.items():
        p = pd.read_csv(DATA/f't02_{source}.csv',index_col='date')
        p = p[(p.asset=='CSI 300') & (p.group=='words') & (p.d0>0) & p.fade.notna()].copy()
        p['kind'] = 'timed press'
        p.loc[p.leader.map(issuer.kind).eq('CCTV'),'kind'] = 'CCTV'
        p.loc[p.leader.map(issuer.clock_bj).isna(),'kind'] = 'date only'
        for field,sub in [('all',p),*list(p.groupby('kind'))]:
            record = summarize(sub,controls,'fade','Half the pre-close to D0 gain reversed by D0 +2 close',
                               field,'CSI 300')
            record.update(timing=timing,complete_dates=' '.join(sub.index),lead_ids=' '.join(sub.leader))
            records.append(record)
    save(pd.DataFrame(records),DATA/'t02_clock_check.csv')


if __name__=='__main__':
    clock_check()
    render()
    if (DATA/'t02_expanded_stats.csv').exists():
        render(expanded=True)
