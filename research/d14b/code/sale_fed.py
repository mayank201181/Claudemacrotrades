"""Calendar correction only. Retain D14's scheduled-only matches as the audit baseline.

The Fed table records implementation dates since liftoff. Matching uses the
public announcement date, strictly before the sale, as in sale.py. The separate
CSV preserves which date changed without overwriting the scheduled-only run.
"""
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment

TABLE = Path('tables')
FED = 'https://www.federalreserve.gov/'
SOURCE = FED+'monetarypolicy/openmarket.htm'
SOURCE_SHA256 = '486f7ae68e915a0f9fe5c5ee1e3dded4088421aa8cc6d7dda176289c6cdbf016'
# Every changed target in the Fed register through Dec 2026, plus the previous
# announcement needed for the first five sales of 2003. No target changes in
# omitted years. The 2020 March 4 implementation includes the Fed's correction.
EFFECTIVE = {
    2002:'1106', 2003:'0625', 2004:'0630 0810 0921 1110 1214',
    2005:'0202 0322 0503 0630 0809 0920 1101 1213', 2006:'0131 0328 0510 0629',
    2007:'0918 1031 1211', 2008:'0122 0130 0318 0430 1008 1029 1216',
    2015:'1217', 2016:'1215', 2017:'0316 0615 1214', 2018:'0322 0614 0927 1220',
    2019:'0801 0919 1031', 2020:'0304 0316', 2022:'0317 0505 0616 0728 0922 1103 1215',
    2023:'0202 0323 0504 0727', 2024:'0919 1108 1219', 2025:'0918 1030 1211',
    2026:'0917 1210'
}
EXTRA = {
    '2002-11-06':'boarddocs/press/monetary/2002/20021106/default.htm',
    '2008-01-22':'newsevents/pressreleases/monetary20080122b.htm',
    '2008-10-08':'newsevents/pressreleases/monetary20081008a.htm',
    '2020-03-03':'newsevents/pressreleases/monetary20200303a.htm',
    '2020-03-15':'newsevents/pressreleases/monetary20200315a.htm'
}


def register():
    impl = pd.to_datetime([str(y)+d for y, group in EFFECTIVE.items() for d in group.split()], format='%Y%m%d')
    dates = impl-pd.to_timedelta((impl.year>=2015).astype(int),unit='D')
    urls = [FED+EXTRA[str(d.date())] if str(d.date()) in EXTRA else SOURCE for d in dates]
    return pd.DataFrame(dict(decision=dates,effective=impl,source=urls))


def assign(data, use):
    # Same distance and assignment as sale.controls. The input is the only change.
    def features(f):
        return np.column_stack([f.month,np.log1p(f[use]),f.vol20_bp])
    pool=data[data.date.dt.month.ne(12)].copy()
    scale=np.nanstd(features(pool),axis=0,ddof=1)
    pool=pool.dropna(subset=['month','vol20_bp',use]).reset_index(drop=True)
    cases=data[data.holiday]
    cases=cases.loc[cases.index.repeat(5)].reset_index(drop=True)
    cost=np.linalg.norm((features(cases)[:,None,:]-features(pool)[None,:,:])/scale,axis=2)
    cost[cases.month.gt(0).to_numpy()[:,None]!=pool.month.gt(0).to_numpy()[None,:]]=np.inf
    i,j=linear_sum_assignment(cost)
    assert len(j)==65 and len(set(j))==65
    cols=['date','d0','month','vol20_bp','days_fed','days_all','last_move_date','decision']
    a=cases.iloc[i][cols].reset_index(drop=True)
    b=pool.iloc[j][cols].reset_index(drop=True).add_prefix('match_').rename(columns={'match_date':'match'})
    result=pd.concat([a,b],axis=1).assign(distance=cost[i,j]).sort_values(['date','distance','match'])
    result['rank']=result.groupby('date').cumcount()+1
    return result.reset_index(drop=True)


def main():
    x=pd.read_csv(TABLE/'1_d14_replay.csv',parse_dates=['date','last_move_date'])
    moves=register()
    data=pd.merge_asof(x,moves,left_on='date',right_on='decision',allow_exact_matches=False)
    data['days_all']=(data.date-data.decision).dt.days
    # A disagreement outside an intermeeting move requires manual inspection.
    revised=data[data.decision.ne(data.last_move_date)]
    assert revised.decision.dt.strftime('%Y-%m-%d').isin(EXTRA).all()
    baseline=pd.read_csv(TABLE/'1_matches.csv',parse_dates=['date','match'])
    expected=assign(data,'days_fed')
    assert expected[['date','match']].equals(baseline[['date','match']])
    corrected=assign(data,'days_all')
    moves.to_csv(TABLE/'1_fed_moves.csv',index=False)
    corrected.to_csv(TABLE/'1_matches_all_moves.csv',index=False,float_format='%.9g')
    print('Dates with revised lag',len(revised))
    for label,frame,lag in [('scheduled',expected,'days_fed'),('all decisions',corrected,'days_all')]:
        print(label,'hits',frame.match_d0.gt(0).sum(),'up21',frame.loc[frame.month.gt(0),'match_d0'].gt(0).sum())
        print(frame[['month','match_month','vol20_bp','match_vol20_bp',lag,'match_'+lag,'match_d0']].median())


if __name__=='__main__':
    main()
