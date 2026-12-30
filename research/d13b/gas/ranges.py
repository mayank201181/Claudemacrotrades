"""Supplementary H/L checks only. No event signs, grade or match may change."""
import hashlib
from io import BytesIO
import pandas as pd
from cases import excursions, save, years
from inputs import BASE, common

URL = ('https://raw.githubusercontent.com/yaswanthdvs/time_series_forecasting/'
       '721c83fc7d8e0fb8eba5fc7a8a7b2f697b25e4c0/dutch_ttf_prices/'
       'ICE_Dutch_TTF_Natural_Gas_Futures_Historical_Data.csv')
SHA = '0368e530e4a68d10caca43a9d5d04fe15f60d90810cd6e0cab747c3ad93ccc0e'


def run():
    raw = common.get(URL, 'ice_ttf.csv')
    assert hashlib.sha256(raw).hexdigest()==SHA
    frame = pd.read_csv(BytesIO(raw),encoding='utf-8-sig')
    frame.index = pd.to_datetime(frame.Date,format='%m/%d/%Y')
    frame = frame[['Price','Open','High','Low']].astype(float).sort_index()
    frame.columns = ['close','open','high','low']
    assert frame.index.is_unique
    ledger = pd.read_csv(BASE/'ledger.csv',parse_dates=['d0','pre','end'])
    days = frame.index
    outputs = []
    for row in ledger[ledger.asset.eq('TTF')].itertuples():
        idrow = dict(event=row.event,group=row.group,effective=row.effective,d0=row.d0,
                     counted=row.counted,units='EUR/MWh',symbol='TFAc1')
        if row.pre not in days or row.end not in days or row.d0 not in days:
            outputs.append(dict(**idrow,status='outside history or date unavailable'))
            continue
        anchor = days.get_loc(row.d0)
        if days[anchor-1]!=row.pre or days[anchor+1]!=row.end or anchor<20:
            outputs.append(dict(**idrow,status='session mismatch or prior history short'))
            continue
        for h in range(3):
            if anchor+h>=len(days):
                continue
            for a,b,leg in years(days,anchor-1,anchor+h):
                stats = excursions(frame,a,b)
                status = 'full' if 'range20' in stats else 'zero leg' if a==b else 'thin or incomplete'
                outputs.append(dict(**idrow,endpoint=h,leg=leg,start=days[a],end=days[b],
                                    status=status,**stats))
    save(outputs,'ice_ranges')


if __name__=='__main__':
    run()
