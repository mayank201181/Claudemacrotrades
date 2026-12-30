"""D15 §7. Outcomes and policy are joined only after the state ledger has been frozen."""
from math import comb
import numpy as np
import pandas as pd

from common import D, END, state, nearest, FIELDS
from t07_freeze import CCY, FUNDS, TRY_HOLES, MEETINGS, TMP, reference

GROUPS = ['All', 'ex TRY', *CCY]
HORIZONS = ['next5', 'next20', 'uncapped20']
FEATURES = {'w5':0, 'w21':0, 'ma50':0, 'ma200':0, 'rv':1, 'y5':0, 'y21':0, 'pos':0, 'pctile':50}


def policy(cases, meetings):
    """Next announcement strictly after the month-end. Never bridge a gap in coverage."""
    out = []
    dates = pd.DatetimeIndex(meetings.date)
    for r in cases.itertuples():
        i = dates.searchsorted(r.date, side='right')
        d = dict(meeting=pd.NaT, direction='unknown', note='outside calendar')
        if 0 < i < len(dates):
            gap = (dates[i]-dates[i-1]).days
            omitted = r.code=='TRY' and dates[i].strftime('%Y-%m') in TRY_HOLES
            if gap > (110 if r.code=='TWD' else 90) or omitted:
                d.update(note='gap in meeting coverage')
            else:
                m = meetings.iloc[i]
                d.update(meeting=dates[i], direction=m.direction, note=m.source)
        out.append(d)
    return pd.DataFrame(out,index=cases.index)


def assets(code, anchors, meetings):
    y = reference(code)
    setup = state(y, FUNDS.get(code), early=True)
    setup.index.name='date'
    x = anchors.join(setup,on='date')
    x = x.join(policy(x,meetings[meetings.code.eq(code)]))
    sessions = y.index.to_series()
    end_dec = sessions.groupby(sessions.index.year).max()
    for h in (5,20):
        end = sessions.shift(-h).reindex(x.date)
        end.index = x.index
        net = ((y.shift(-h)/y-1)*100).where(y.rolling(h+1).count().shift(-h).eq(h+1))
        forward = net.reindex(x.date)
        forward.index = x.index
        in_month = end.dt.to_period('M').eq(x.date.dt.to_period('M')+1)
        x[f'end{h}'] = end
        x[f'next{h}'] = forward.where(in_month)
        if h==20:
            # Only show both legs on non-Dec paths straddling 31 December.
            cross = end.dt.year.gt(x.date.dt.year)
            interior = cross & ~x.year_end
            x['uncapped20'] = forward.mask(interior)
            x['dec_close'] = x.date.dt.year.map(end_dec).where(cross)
            dec_price = x.dec_close.map(y)
            x['until_dec_close_pct'] = ((dec_price/x.mark-1)*100).where(cross & forward.notna())
            x['after_dec_close_pct'] = ((end.map(y)/dec_price-1)*100).where(cross & forward.notna())
            x.loc[cross & x.year_end & forward.notna(), 'until_dec_close_pct'] = 0.
            assert x.loc[cross & x.year_end,'dec_close'].eq(x.loc[cross & x.year_end,'date']).all()
    return x


def groups(panel):
    for name in GROUPS:
        if name=='All':
            yield name,panel
        elif name=='ex TRY':
            yield name,panel[panel.code.ne('TRY')]
        else:
            yield name,panel[panel.code.eq(name)]


def count(q, key, prefix=''):
    g = q.dropna(subset=[key])
    a = g[key]
    return {prefix+'n':len(g), prefix+'up':int(a.gt(0).sum()), prefix+'flat':int(a.eq(0).sum()),
            prefix+'median_pct':a.median()}


def chance(up, n, orig_up, orig_n):
    if not n or not orig_n:
        return np.nan
    p = orig_up / orig_n
    return sum(comb(n,i)*p**i*(1-p)**(n-i) for i in range(up,n+1))


def comparison(panel):
    rows, splits, policy_rows = [], [], []
    for name,x in groups(panel):
        # The scan stops on 28 December. Never call it a completed December.
        x = x[~x.live & x.qualifies.ne('unknown')]
        dec = x[x.year_end]
        other = x[~x.year_end]
        serial = dec[dec.qualifies.eq('yes')]
        match = other[other.qualifies.eq('yes')]
        for key in HORIZONS:
            row = {'group':name, 'horizon':key}
            for g,prefix in [(serial,''),(match,'other_'),(dec,'all_dec_'),(other,'all_other_')]:
                row.update(count(g,key,prefix))
            row['chance_at_least_up'] = chance(row['up'],row['n'],row['other_up'],row['other_n'])
            row['chance_at_most_up'] = chance(row['n']-row['up'],row['n'],
                                                row['other_n']-row['other_up'],row['other_n'])
            row['dates'] = ' '.join(g.code+'-'+str(g.date.year) for g in serial.dropna(subset=[key]).itertuples())
            rows.append(row)
            if key=='uncapped20':
                continue
            for feature,bar in FEATURES.items():
                for side,test in [(f'>{bar}',x[feature].gt(bar)),(f'<={bar}',x[feature].le(bar)),
                                  ('unknown',x[feature].isna())]:
                    a = serial.loc[test.reindex(serial.index)]
                    b = match.loc[test.reindex(match.index)]
                    row = dict(group=name,horizon=key,feature=feature,side=side)
                    for g,prefix in [(a,''),(b,'other_'),(serial,'unsplit_'),(match,'other_unsplit_')]:
                        row.update(count(g,key,prefix))
                    row['dates'] = ' '.join(g.code+'-'+str(g.date.year) for g in a.dropna(subset=[key]).itertuples())
                    splits.append(row)
        for sample,g in [('qualifying Dec',serial),('qualifying other',match),
                         ('all Dec',dec),('all other',other)]:
            counts = g.direction.value_counts()
            policy_rows.append(dict(group=name,sample=sample,n=len(g),
                                   **{level:counts.get(level,0) for level in ['raise','hold','cut','unknown']}))
    pd.DataFrame(rows).to_csv(D/'t07_comparison.csv',index=False,float_format='%.6f')
    pd.DataFrame(splits).to_csv(D/'t07_splits.csv',index=False,float_format='%.6f')
    pd.DataFrame(policy_rows).to_csv(D/'t07_policy.csv',index=False)
    return pd.DataFrame(rows)


def neighbours(panel):
    serial = panel[panel.year_end & panel.qualifies.eq('yes') & ~panel.live].copy()
    months = panel[~panel.year_end & panel.qualifies.eq('yes') & panel.next20.notna()].copy()
    matches=[]
    for _,live in panel[panel.live].iterrows():
        for universe,g in [('Dec cross-country',serial),('same pair other month-ends',months[months.code.eq(live.code)])]:
            nn = nearest(g,live).copy()
            nn['target'] = live.code
            nn['target_passes'] = live.qualifies
            nn['universe'] = universe
            nn['rank'] = range(1,len(nn)+1)
            matches.append(nn)
    pd.concat(matches).to_csv(D/'t07_nearest.csv',index=False,float_format='%.6f')


def run():
    anchors = pd.read_csv(D/'t07_screen.csv',parse_dates=['date','start','previous_252_from'])
    assert anchors.live.sum()==11 and anchors.date.max()==END
    calendar = pd.read_csv(MEETINGS,parse_dates=['date'])
    panel = pd.concat([assets(c,anchors[anchors.code.eq(c)].copy(),calendar) for c in CCY])
    assert len(panel)==4224 and panel.index.is_unique
    assert panel[panel.live][['next5','next20','uncapped20']].isna().all().all()
    panel.to_csv(D/'t07_months.csv',index=False,float_format='%.6f')
    yearly = panel[panel.year_end & panel.qualifies.eq('yes')]
    yearly.to_csv(D/'t07_cases.csv',index=False,float_format='%.6f')
    comp = comparison(panel)
    neighbours(panel)
    print(comp[comp.horizon.eq('next20')].iloc[:,:14].to_string(index=False))
    print(yearly[['code','date','hits','gap_pct','next5','next20','uncapped20','meeting','direction']].to_string(index=False))


if __name__=='__main__':
    run()
