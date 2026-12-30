"""Apply the fixed five-fix net path to the separate restored-calendar comparison."""
import pandas as pd
import numpy as np

from fx import T, home, save, excursion


def main():
    gaps = pd.DatetimeIndex(pd.read_csv(T/'2_h10_blanks.csv').date)
    z = pd.read_csv(T/'2_h10_members.csv',parse_dates=['date','r5_date'])
    z = z[z.calendar.eq('no H10 fixing') & z.clock.eq('closing') & z.universe.eq('original') &
          z.month.str.endswith('-12')].copy()
    rows = []
    for r in z.itertuples():
        px = home(r.symbol)
        px = px[~px.index.isin(gaps)]
        forward = px.loc[r.date:].iloc[:6]
        assert len(forward)==6 and forward.notna().all() and forward.index[-1]==r.r5_date
        change = 100*(forward/forward.iloc[0]-1)
        np.testing.assert_allclose(change.iloc[-1],r.r5)
        past = px.loc[:r.date].iloc[-21:]
        assert len(past)==21 and past.notna().all()
        rows.append(dict(month=r.month,symbol=r.symbol,date=r.date,r5_date=r.r5_date,
                         adr20=np.nan,mean_abs20=100*past.pct_change(fill_method=None).abs().mean(),
                         **{f'r{k}':change.iloc[k] for k in range(1,6)}))
    members = pd.DataFrame(rows)
    save(members,'h10_path_legs')
    paths = pd.DataFrame(excursion(members,'no H10 fixing'))
    assert len(paths)==6
    save(paths,'h10_paths')


if __name__=='__main__':
    main()
