"""Supplementary market-source checks only. Never admits an excluded weekend.

Run after oil.py. Compare existing daily marks to corroborating fields and ICE
CO proxies. Re-running the study or changing the grade is outside this check.
"""
from decimal import Decimal
from hashlib import sha256
import io
import json

import pandas as pd

from inputs import get, yahoo, OIL, OLD, common

CO = ('https://raw.githubusercontent.com/ashish1610dhiman/statistical_factors_brent/'
      'dbc6103978166944ef5bd4fffd7d7692087d28be/data/Crude%20oil/')
STRIP = ('https://raw.githubusercontent.com/Jorge2215/BreantMonitor/'
         '7454a392af93562246f2a081a3315f453c850893/Data/raw.json')
SOURCES = {
    'co1.csv': (CO+'Jun23.csv', 'edabd3eb7c6cfb1306d53b7b0f5b795bae3bd29e6a2de7fe4f0951ca00369e8b'),
    'co2.csv': (CO+'CO2.csv', '4ff6c5e74d84762bc137f98569ca5315b705c86383ed7fefd2d540fc7eee8c56'),
    'brent_curve': (STRIP, 'af5345a8ad3c2b8f29c431a44bcfcff0bff277b5f8d9c573a37ce29aa6c5b0c1'),
}
NY = 'America/New_York'


def download(name):
    url, expected = SOURCES[name]
    content = get(url,name)
    if sha256(content).hexdigest()!=expected:
        raise ValueError('Price source changed: '+name)
    return content


def curve():
    # C44's two ranked-contract archives. Reject zero volume where available.
    ranked = {}
    for rank in (1,2):
        r = pd.read_csv(io.BytesIO(download(f'co{rank}.csv')),skiprows=6)
        r.index = pd.to_datetime(r.Date,format='%m/%d/%Y')
        ranked[f'CO{rank}'] = r.PX_LAST.where(r.PX_VOLUME>0)
    old = pd.DataFrame(ranked).sort_index()
    new = pd.DataFrame(json.loads(download('brent_curve')))
    new.index = pd.to_datetime(new.Date)
    new = new[['CO1','CO2']].sort_index()
    assert old.index.is_unique and new.index.is_unique
    # Verify extension before using the second delivery. Require the C44 overlap.
    for name in new.columns:
        diff = (old[name]-new[name]).abs().dropna()
        assert len(diff)>=300 and diff.le(.0051).mean()>=.95
    return pd.concat([old,new.loc[new.index>old.index.max()]],verify_integrity=True)


def verify_bridges():
    rank = curve()
    older = pd.read_csv(io.BytesIO(get(OLD,'old.csv')))
    older.index = pd.to_datetime(older.Date,format='%m/%d/%Y')
    front = pd.concat([older.Price.sort_index().loc[:'2011'],yahoo('BZ=F').close.loc['2012':]])
    # The CO1 price must agree on the prior session AND switch day.
    # Still a rank proxy. Never relabel it a named NYMEX BZ quote.
    ledger = pd.read_csv(OIL/'excluded_rolls.csv',parse_dates=['switch','prior'])
    ledger['assessment'] = ledger.roll_usd_bbl.map(lambda x:'base paired prices' if pd.notna(x) else 'no pair')
    for i,r in ledger.iterrows():
        if r.asset!='Brent' or pd.notna(r.roll_usd_bbl):
            continue
        d, sw = r.prior, r.switch
        checks = rank.reindex([d,sw])
        if checks.isna().any().any():
            continue
        if not checks.CO1.sub(front.reindex([d,sw])).abs().le(.0051).all():
            ledger.at[i,'assessment'] = 'CO1 mismatch'
            continue
        amount = round(float(rank.at[d,'CO2']-rank.at[d,'CO1']),2)
        ledger.at[i,'roll_usd_bbl'] = amount
        ledger.at[i,'move_ex_roll_usd_bbl'] = round(r.gross_usd_bbl-amount,2)
        ledger.at[i,'assessment'] = 'supplementary ICE CO rank proxy'
        ledger.at[i,'source'] = 'co1.csv + co2.csv' if d.year<2023 else 'brent_curve'
    ledger.to_csv(OIL/'roll_checks.csv',index=False,date_format='%Y-%m-%d',float_format='%.2f')
    # Confirm the three close marks used alongside the EIA opening print.
    days = pd.DatetimeIndex(['2019-09-13','2019-09-16','2019-09-17'])
    assert rank.CO1.reindex(days).sub(older.Price.reindex(days)).abs().le(.0051).all()
    assert rank.CO1.reindex(days).sub(front.reindex(days)).abs().le(.0051).all()
    result = pd.DataFrame([dict(label=name,**json.loads((common.CACHE/(name+'.json')).read_text()))
                           for name in SOURCES])
    result.to_csv(OIL/'price_check_sources.csv',index=False)
    print(ledger.to_string(index=False))


def christmas():
    # Metadata are mutable. A different session is not valid corroboration.
    day = pd.Timestamp('2026-12-24')
    checks = []
    for r in pd.read_csv(OIL/'christmas.csv').itertuples():
        raw = json.loads(get(r.url,'y_'+r.symbol+'_1d'))['chart']['result'][0]
        meta = raw['meta']
        assert meta['symbol']==r.symbol and meta['instrumentType']=='FUTURE'
        stamp = pd.Timestamp(meta['regularMarketTime'],unit='s',tz='UTC').tz_convert(NY)
        h = yahoo(r.symbol,'1h').tz_convert(NY)
        last = h.loc[str(day.date())].dropna(subset=['close']).iloc[-1]
        precision = 4 if r.symbol.startswith('HO') else 2
        same = stamp.date()==day.date()
        implied = (Decimal(str(meta['regularMarketPrice']))-Decimal(str(meta['fulldayChange']))
                   if same else None)
        checks.append(dict(symbol=r.symbol,day=r.session,daily_close=r.close,
                           last_bar_ny=last.name.isoformat(),last_bar_close=round(last.close,precision),
                           quote_ny=stamp.isoformat(),quote=meta['regularMarketPrice'] if same else None,
                           change=meta['fulldayChange'] if same else None,implied_reference=implied,
                           compatible=bool(round(last.close,precision)==r.close and
                                           implied==Decimal(str(r.close)))))
    frame = pd.DataFrame(checks)
    frame.to_csv(OIL/'christmas_check.csv',index=False)
    print(frame.to_string(index=False))


if __name__=='__main__':
    verify_bridges()
    christmas()
