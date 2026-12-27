"""Additional direct nickel prices at the task's pre-specified Jan 2020 cutoff.
Availability was established after the freeze. Keep out of every graded statistic.
"""
import hashlib
from io import BytesIO
import pandas as pd
from inputs import common
from cases import excursions, move, reference, save, years

LME = ('https://raw.githubusercontent.com/okankoken/Copper_Prediction_with_Machine_Learning/'
       '6c85e7313e274e3940759e5c66e7f188ed0aba4f/data/raw/market/lme_other_metals_daily.csv')
MCX = ('https://raw.githubusercontent.com/kafkafadillah/nickel-price-risk-contract-pricing/'
       'a991ab0cbbedfe13715dfb405836b0709f1d5f09/data/raw/Nickel_Historical_Data.csv')


def frames():
    raw = common.get(LME,'lme_other_metals_daily.csv')
    assert hashlib.sha256(raw).hexdigest()=='8558fbdd56af3283138327e64ae2ef576617e775340070de000ed500faffa6f9'
    m = pd.read_csv(BytesIO(raw), index_col='date', parse_dates=True).sort_index()
    for label in ('cash','3_month'):
        yield 'LME '+label,m['nickel_'+label+'_usd_per_ton'].to_frame('close'),'USD/t',LME
    raw = common.get(MCX,'Nickel_Historical_Data.csv')
    assert hashlib.sha256(raw).hexdigest()=='820a3126e69525e2b2af5635e9b00affbe1462bcd209b24be72ded69c815ab5b'
    x = pd.read_csv(BytesIO(raw),thousands=',')
    x.index = pd.to_datetime(x.Date,format='%d-%m-%Y')
    x = x[['Price','High','Low']].sort_index().astype(float)
    x.columns = ['close','high','low']
    yield 'MCX', x, 'INR/kg',MCX


def main():
    windows,path = [],[]
    for label,x,unit,url in frames():
        d = x.index
        assert d.is_unique and d.is_monotonic_increasing
        t = d.searchsorted(pd.Timestamp('2020-01-01'))
        ref = reference(x.close).dropna()
        idrow = dict(asset=label,unit=unit,d0=d[t],effective='2020-01-01',
                     event='Indonesia nickel ore',base_lower=int((ref<0).sum()),base_n=len(ref),
                     roll='zero cash' if label=='LME cash' else 'tenor or contract effect unknown')
        for h in range(3):
            for a,b,leg in years(d,t-1,t+h):
                ch,pct=move(x.close,a,b)
                windows.append(dict(**idrow,endpoint=h,leg=leg,start=d[a],end=d[b],change=ch,pct=pct,
                                    source=url, **excursions(x,a,b)))
        for h in range(-10,11):
            a,b,leg=years(d,t-10,t+h)[-1]
            ch,pct=move(x.close,a,b)
            path.append(dict(**idrow,offset=h,day=d[b],leg=leg,start=d[a],change=ch,pct=pct,
                             scope='reaction' if 0<=h<=2 else 'background'))
    save(windows,'nickel_windows')
    save(path,'nickel_path')


if __name__=='__main__':
    main()
