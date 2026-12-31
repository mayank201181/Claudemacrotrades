"""Supplemental checks after primary estimation. Follow is a first passage.
Measure how often that sign survives, with the same unconditional risk set."""
from state_B import *
from core import avg
def run():
    s=pd.read_pickle(WORK/'state.pkl')
    key=pd.MultiIndex.from_arrays([s.market,s.index])
    z=pd.read_csv(OUT/'lag_events.csv.gz',usecols=['market','class','frame','period','h','date','turn','week','weekly_mom','sign_mom_date','running_same_dates_mom_date'],
                   parse_dates=['date','sign_mom_date','running_same_dates_mom_date'])
    z=z.loc[(z.frame=='W_last')&(z.h==20)&(z.weekly_mom*z.turn<0)].reset_index(drop=True)
    def pos(field):
        return key.get_indexer(pd.MultiIndex.from_arrays([z.market,z[field]]))
    idx=pos('date')
    closed=pos('sign_mom_date')
    running=pos('running_same_dates_mom_date')
    assert (idx>=0).all()
    side=z.turn.to_numpy()
    mom=s.W_last_mom_sign.to_numpy()
    assert (mom[idx]*side<0).all()
    assert np.array_equal(closed>=0,z.sign_mom_date.notna())
    assert np.array_equal(running>=0,z.running_same_dates_mom_date.notna())
    assert (side[closed>=0]*mom[closed[closed>=0]]>0).all()
    end=idx+20
    seg=s.segment.to_numpy()
    week=z.week.to_numpy()
    dt=s.index
    # Last print in the hit week becomes public at its Friday close or on the
    # following week's first row. A later release must be observable in-era.
    period=dt.to_period('W-FRI')
    final=np.r_[np.flatnonzero((period[:-1]!=period[1:])|(seg[:-1]!=seg[1:])),len(s)-1]
    bar=final[np.searchsorted(final,np.maximum(0,running))]
    pub=bar+np.asarray(dt.day_of_week[bar]!=4,dtype=int)
    inbounds=pub<len(s)
    pub=np.minimum(pub,len(s)-1)
    year=dt.year.to_numpy()
    # If the next print also is a Friday, the earlier shortened week has no
    # standalone W_last publication. Omit it from the first-print comparison.
    seen=(running>=0)&inbounds&(seg[pub]==seg[idx])&((year[idx]<2019)==(year[pub]<2019))&((pub==bar)|(dt.day_of_week[pub]!=4))
    assert (s.W_now_mom_sign.to_numpy()[bar[seen]]==mom[pub[seen]]).all()
    records=[]
    for period in PERIODS:
        ok=np.ones(len(z),bool) if period=='all' else z.period.eq(period).to_numpy()
        for name,ii in [('all',np.arange(len(z))),*z.groupby('class').indices.items()]:
            base=np.zeros(len(z),bool)
            base[ii]=ok[ii]
            for event,cond,hit in [
                    ('running_by20',base,running>=0),
                    ('first_running_hit_missing_at_week_close',seen,mom[pub]*side<0),
                    ('interim_only_missing_at_week_close',seen&(running<pub),mom[pub]*side<0),
                    ('no_completed_hit_by20_given_running',running>=0,closed<0),
                    ('no_longer_aligned_at20_given_completed',closed>=0,mom[end]*side<0),
                    ('aligned_at20',base,mom[end]*side>0)]:
                select=base&cond
                rate,n,score=avg(week[select],hit[select])
                records.append(dict(period=period,group=name,measure=event,events=select.sum(),weeks=n,
                                    count=hit[select].sum(),rate=rate,lo95=rate-1.96*hac(score),hi95=rate+1.96*hac(score)))
    save('persistence.csv',records)
if __name__=='__main__':run()
