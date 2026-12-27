"""Estimate a fixed-delivery NBP benchmark on the same ICE front calendar.

The UKG front and all original grades remain unchanged. This comparison
replaces just the nine direct ICE NBP exposures in the full-history check.
Keep missing second-month marks explicit and bound the effect of them all.
"""
import json
import holidays
import numpy as np
import pandas as pd
from inputs import BASE
from cases import save,reference
import direct_gas
from expiry import schedule


def main():
    tapes=direct_gas.load()
    c=tapes['NBP1'].close
    d=c.index
    second=tapes['NBP2'].close.reindex(d)
    # Extend the event study's expiry calendar to 1997. Count from the
    # last published trading date, excluding England bank holidays.
    holidays_eng=holidays.country_holidays('GB',subdiv='ENG',years=range(1997,2028))
    observed=c.dropna().index
    days=observed.append(pd.bdate_range(observed[-1]+pd.Timedelta(days=1),'2027-03-31'))
    days=days[~days.isin(pd.to_datetime(list(holidays_eng)))]
    months=pd.period_range('1997-02','2027-02',freq='M')
    offsets=days.searchsorted(months.to_timestamp())-2
    assert offsets.min()>=0
    dates=days[offsets]
    shared=schedule('NGLNMc1',tapes['NBP1'])
    assert dates[months.isin(shared)].equals(shared.index)
    month=pd.Series(dates.searchsorted(d),index=d)
    switches=month.shift(-1)-month.shift(1)
    eligible=reference(c).dropna().index
    assert switches.loc[eligible].isin([0,1]).all()
    start=c.shift().where(switches.eq(0),second.shift())
    fixed=(c.shift(-1)-start).loc[eligible]
    model=pd.DataFrame(dict(change=fixed,roll=(start-c.shift()).loc[eligible],
                            front=(c.shift(-1)-c.shift()).loc[eligible],switch=switches.loc[eligible]))
    model['complete']=model.change.notna()
    paired=model.loc[model.complete]
    assert np.allclose(paired.front,paired.change+paired['roll'],atol=1e-7)
    years=[]
    for year,g in model.groupby(model.index.year):
        years.append(dict(year=year,eligible=len(g),switches=int(g.switch.sum()),
                 missing=int((~g.complete).sum()),lower_front=int((g.front<0).sum()),
                 lower_front_paired=int(((g.front<0)&g.complete).sum()),
                 lower_fixed=int((g.change<0).sum())))
    save(years,'fixed_years')
    windows=pd.read_csv(BASE/'estimated_roll.csv',parse_dates=['effective','start','end'])
    group=windows[(windows.ric=='NGLNMc1') & windows.grouped & windows.endpoint.eq(1)
                  & windows.start.ne(windows.end)]
    assert group.fixed_change.notna().all() and group.effective.is_unique
    for event in group.itertuples():
        anchor=d[d.searchsorted(event.effective)]
        pos=d.get_loc(anchor)
        assert d[pos-1]==event.start and d[pos+1]==event.end
        assert np.isclose(model.at[anchor,'change'],event.fixed_change)
    source=pd.read_csv(BASE/'ledger.csv',parse_dates=['effective'])
    rest=source[source.fresh & source.hit.notna() & (source.asset!='UKG=F')]
    assert rest.effective.is_unique and not set(rest.effective).intersection(group.effective)
    fixed_hits=int((group.fixed_change<0).sum())
    k=int((model.change<0).sum())
    n=int(model.complete.sum())
    missing=int(len(model)-n)
    def pooled(rate):
        return (len(group)*rate+(rest.base_hits/rest.base_n).sum())/(len(group)+len(rest))
    report=dict(ICE_events=len(group),fixed_hits=fixed_hits,front_hits=int((group.change<0).sum()),
        eligible=len(model),raw_front_lower=int((model.front<0).sum()),
        paired_front_lower=int(((model.front<0)&model.complete).sum()),paired_n=n,
        paired_fixed_lower=k,paired_fixed_rate=k/n,missing_pairs=missing,
        first_quote=str(d[0].date()),first_quote_value=c.iloc[0],
        missing_D0=[str(dt.date()) for dt in model.index[~model.complete]],
        pooled_n=len(group)+len(rest),pooled_hits=fixed_hits+int(rest.hit.sum()),
        pooled_base=pooled(k/n),pooled_base_all_missing_up=pooled(k/len(model)),
        pooled_base_all_missing_down=pooled((k+missing)/len(model)))
    (BASE/'fixed_nbp.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report)


if __name__=='__main__':
    main()
