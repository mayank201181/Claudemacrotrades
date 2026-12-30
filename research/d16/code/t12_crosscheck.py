"""Dated HKMA secondary snapshots. Check levels without equating stocks and gross draws."""
import json
import pandas as pd
from common import AUDIT
from t12_inputs import VINTAGE,C,OUT
from t12_marks import HK,hk_series


def check():
    script=(C/'indicator.txt').read_text()
    for key in ('hibor_fixing_1m','hibor_overnight','closing_balance'):
        assert key in script
    rec=[]
    for rev in VINTAGE:
        name='market_'+rev[:7]+'.json'
        d=json.loads((C/name).read_text())['macro_indicators']
        on,mo,bal=d['hiborON'],d['hibor1m'],d['aggBalance']
        assert on['date']==mo['date']==bal['date']
        rec.append(dict(date=pd.to_datetime(on['date']),file=name,HKMA_ON_daily_pct=on['value'],
                        HKAB_1m_pct=mo['value'],aggregate_balance_HKD_m=bal['value']))
        if rev==VINTAGE[0]:
            alt=pd.Series({pd.Timestamp(k):v for k,v in mo['series']})
            assert alt.index.max()==AUDIT[-1]
            ref=hk_series()['1M'].reindex(alt.index)
            assert ref.notna().all() and len(alt)==90
            diff=(ref-alt).abs()
            print('one month',len(ref),'maximum difference in bp',diff.max()*100)
            assert diff.max()<.000011
    dates=pd.date_range('2026-11-11','2026-11-13').union(AUDIT)
    panel=pd.DataFrame(rec).drop_duplicates('date').set_index('date').sort_index().reindex(dates)
    assert panel.aggregate_balance_HKD_m.dropna().index.equals(dates.intersection(HK))
    daily=panel.loc[HK.intersection(dates),'aggregate_balance_HKD_m']
    assert daily.tail(3).to_list()==[54208,89516,54208]
    assert daily.head(3).to_list()==[56575,61710,54055]
    panel['change_HKD_m']=daily.groupby(daily.index.month).diff()
    panel['status']=['available' if dt in HK else 'closed' for dt in dates]
    panel.to_csv(OUT/'t12_snapshot.csv',index_label='date')
    print(panel.to_string())


if __name__=='__main__':
    check()
