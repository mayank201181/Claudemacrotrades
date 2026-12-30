"""D15 §6. Manual source admission is frozen before FX joins. Run t06_search.py for source replay."""
from __future__ import annotations

import pandas as pd

from common import D
from market import fx

# Only direct unequivocal local currency views by the named offices are primary.
# Keep conditional, collective, unattributed and tentative formulations identifiable.
REVIEW = [
 ('2003-01-05','BRL','president','Lula','conditional','USD decline in joke about wages','br6.zip 04 Lula/2003/01-05-2003.txt'),
 ('2013-08-30','INR','governor','Subbarao','exclude','Cites conflicting IMF models of real value, no own view','BIS r130903d'),
 ('2015-09-22','MYR','governor','Bank Negara chief','conditional','Could recover conditional on resolving 1MDB, headline only','20150922.pkl 03:14 UTC L4N11R1HX'),
 ('2015-12-21','CLP','governor','Vergara','exclude','Real exchange rate assumption, not nominal peso','BIS r160223c'),
 ('2016-01-22','MXN','finance minister','Mexican finance minister','direct','Peso undervalued, newspaper report. Repeated wire updates are one remark.','20160122.pkl 08:54 UTC L2N1550V7'),
 ('2016-02-19','MXN','finance minister','Videgaray','conditional','Peso could appreciate further','20160219.pkl 09:32 UTC'),
 ('2017-11-17','MYR','governor','Muhammad bin Ibrahim','exclude','Attribution to analyst valuations','BIS r171122c'),
 ('2018-04-13','TRY','other','Elvan','exclude','Development minister','tr.zip 2018-04-13'),
 ('2018-08-10','TRY','other','Private business speaker','exclude','Private-sector prediction','tr.zip record 149359'),
 ('2018-08-14','TRY','finance minister','Berat Albayrak','direct','We will see the lira strengthen further','tr.zip nayn.co-2018.csv record 149999'),
 ('2020-03-09','MXN','president','López Obrador','exclude','Collective recovery, ambiguous referent','mex.zip corpus/2020-03-09.md'),
 ('2020-03-10','MXN','president','López Obrador','expectation','Expects the peso to strengthen going forward, softer than a pledge','mex.zip corpus/2020-03-10.md and mex_marzo10.csv'),
 ('2020-04-10','MXN','president','López Obrador','conditional','Oil agreement could help currencies including peso','mex.zip corpus/2020-04-10.md'),
 ('2020-04-16','MXN','president','López Obrador','expectation','Hopes peso strengthens by year end','mex_abril16.csv'),
 ('2020-05-25','MXN','president','López Obrador','expectation','Hopes dollar keeps falling','mex.zip corpus/2020-05-25.md'),
 ('2020-12-03','IDR','governor','Perry Warjiyo','direct','Fundamentally undervalued','BIS r201223n'),
 ('2022-11-30','IDR','governor','Perry Warjiyo','direct','Rupiah will appreciate and stabilize, two-column extraction noisy','BIS r230111c'),
 ('2024-01-30','MYR','other','Adnan Zaylani','exclude','Deputy governor','BIS r240130d'),
 ('2024-03-06','MYR','governor','Abdul Rasheed Ghaffour','direct','Current ringgit undervalued','BIS r240306d'),
 ('2024-05-09','MYR','other','Adnan Zaylani','exclude','Assistant governor','BIS r240510e'),
 ('2025-11-28','IDR','governor','Perry Warjiyo','expectation','Rupiah should strengthen','BIS r251209g'),
 ('2026-12-28','IDR','unknown','Unverified','exclude','Brief only. No dated attribution or text in public inputs.','D15 brief, not admitted')
]


def frozen():
    df = pd.read_csv(D/'.cache/t06/bi.csv')
    board = df[(df.lang=='id') & df.text.str.contains('(?i)undervalued|rupiah.{0,90}akan menguat',na=False)]
    extra = [(r.date, 'IDR', 'institution', 'Bank Indonesia', 'board',
              'Collective BI statement, no personal attribution', 'bi.csv '+r.code) for r in board.itertuples()]
    assert len(extra)==13
    q = pd.DataFrame(REVIEW+extra, columns=['date','ccy','role','speaker','tier','reading','source'])
    q = q.sort_values(['date','ccy']).reset_index(drop=True)
    q.to_csv(D/'t06_screen.csv',index=False)
    return q


def records(x):
    """10 calendar years of reference fixes. Require a full decade, full grid coverage and observed setup."""
    # Recheck the exact calendar anniversary on provisional highs and possible boundary differences.
    if x.first_valid_index() is None:
        return pd.Series(False,index=x.index)
    valid = (x.index>=x.first_valid_index()+pd.DateOffset(years=10)) & x.notna()
    out = pd.Series(False, index=x.index)
    for d in x.index[valid & x.ge(x.rolling('3652D',min_periods=1).max())]:
        window = x.loc[d-pd.DateOffset(years=10):d]
        out[d] = bool(window.notna().all() and window.max() == x[d])
    return out


def admission():
    q = frozen()
    for code, sub in q.groupby('ccy'):
        x = fx(code)
        rec = records(x)
        for i, row in sub.iterrows():
            d = pd.Timestamp(row.date)
            j = x.index.searchsorted(d)
            if j >= len(x):
                continue
            dates = rec.iloc[max(0,j-3):j+4]
            nearby = dates.index[dates]
            q.at[i,'session'] = x.index[j].strftime('%Y-%m-%d')
            q.at[i,'past_or_today'] = ' '.join(nearby[nearby<=d].strftime('%Y-%m-%d'))
            q.at[i,'future_only_check'] = ' '.join(nearby[nearby>d].strftime('%Y-%m-%d'))
    q['near'] = (q.past_or_today.str.len().gt(0)|q.future_only_check.str.len().gt(0)) & q.tier.ne('exclude')
    q['primary'] = q.near & q.tier.eq('direct')
    q.to_csv(D/'t06_admission.csv',index=False)
    return q


if __name__ == '__main__':
    q = admission()
    print(q[['date','ccy','tier','near','past_or_today','future_only_check']].to_string(index=False))
