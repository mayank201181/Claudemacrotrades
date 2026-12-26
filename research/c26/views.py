"""Reader views of the frozen sample. No test selection by performance."""
import json
import numpy as np
import pandas as pd

from definitions import EAST, NY_SOURCES, ASIA_SOURCES, WEST
from results import load_cases, split
from study import TABLES, export


def outcome_views():
    coverage = pd.read_csv(TABLES/'coverage.csv')
    t = pd.read_csv(TABLES/'tests.csv',low_memory=False)
    core = t.loc[t.kind.ne('pool') & (t.state == 'all')].copy()
    core['pid'] = core.test.str.split('.').str[0].astype(int)
    frame = pd.read_csv(TABLES/'responses.csv.gz')
    chosen = coverage.loc[
        coverage.source.isin(NY_SOURCES) & coverage.target.isin(EAST)
        & coverage.lane.isin(['direct','proxy','regional','par'])].copy()
    if len(chosen)!=len(NY_SOURCES)*len(EAST) or chosen.duplicated(['source','target']).any():
        raise ValueError('Incomplete source-target grid')
    columns = ['pid','sample','dates','carry','no_beta','raw_gap_n','raw_gap','raw_day_n','raw_day',
               'raw_total_n','raw_total','raw_next_n','raw_next','raw_next5_n','raw_next5','close_n','close_z',
               'gap_n','gap_z','day_n','day_z','direction','day_open_fraction','day_weak',
               'next_n','next_z','next5_n','next5_z','five_paired','five_total','five_post',
               'five_open_fraction','five_weak','plus5_open_fraction']
    all_periods = chosen.merge(pd.DataFrame({'sample':['all','to18','from19']}),how='cross')
    response = frame.loc[frame.state.eq('all'),columns].rename(columns={'direction':'open_to_close'})
    result = all_periods.merge(response,on=['pid','sample'],how='left',validate='1:1')
    panel = core.loc[core.measure == 'day']
    scores = []
    for tag, prefix in [('all',''),('to18','to18_'),('from19','from19_')]:
        fields = ['n','cost','net','hit','matched_n','paired_net','paired_hit','matched','matched_hit','edge','q']
        d = panel[['pid','grade']+[prefix + a for a in fields]].copy()
        d.columns = ['pid','day_grade_full']+['scored_day_'+a for a in fields]
        scores.append(d.assign(sample=tag))
    result = result.merge(pd.concat(scores),on=['pid','sample'],how='left',validate='1:1')
    export(result, 'pairs.csv')
    # Western windows need both signs. A positive beta-signed response may
    # equally refer to a rise or a fall. Give the unconditioned source sign too.
    west = coverage.loc[coverage.direction.eq('west') & coverage.kind.eq('main')]
    if len(west) != 2*len(ASIA_SOURCES)*len(WEST):
        raise ValueError('Incomplete western grid')
    cross = core.loc[core.pid.isin(west.pid)]
    fields = ['pid','test','n','gross','cost','net','hit','matched_n','paired_net','paired_hit','matched','matched_hit','edge',
              'to18_n','to18_net','from19_n','from19_net','p','to18_q','q','grade','drop_best','drop_crises']
    observed = load_cases()
    d = observed.loc[observed.pid.isin(west.pid)].copy()
    d['raw_window'] = np.sign(d.shock)*d.session
    d['positive_beta'] = (d.beta>0).where(d.beta.notna()).astype(float)
    g = d.groupby('pid').agg(raw_n=('raw_window','count'),raw_z=('raw_window','mean'),
                             mean_beta=('beta','mean'),positive_beta=('positive_beta','mean'))
    export(west.merge(cross[fields],how='left',on='pid',validate='1:1').join(g,on='pid'), 'west.csv')
    all_pools = t.loc[(t.target == 'ALL') & (t.kind=='pool')].copy()
    export(all_pools, 'pools.csv',9)


def thin_snapshot():
    # Snapshot analogues never enter inference or grades. Preserve every
    # thin analogue date and outcome beside single-pair thin cohorts.
    today = json.loads((TABLES/'today.json').read_bytes())
    extra = []
    for e in today['big_moves']+today['daily_crosscheck']:
        for dst in e['targets']:
            for horizon in ['next_1','next_5']:
                thin = ((dst.get('past_gaps') or {}).get(horizon) or {}).get('thin')
                if thin:
                    name = '.'.join(['today',e['mode'],e['source'],e['date'],dst['market'],horizon])
                    row = dict(test=name,sample='analogues',n=len(thin['dates']),wins=thin['wins'],
                               p_fair_sign=thin['p_fair_sign'])
                    for col in ('source_dates','dates','through','shock_z','gross_z','cost_z','net_z'):
                        row['target_dates' if col=='dates' else col] = '|'.join(map(str,thin[col]))
                    extra.append(row)
    if extra:
        file = pd.read_csv(TABLES/'thin.csv')
        file = file.loc[~file.test.str.startswith('today.')]
        export(pd.concat([file,pd.DataFrame(extra)],ignore_index=True),'thin.csv')


if __name__ == '__main__':
    outcome_views()
    thin_snapshot()
