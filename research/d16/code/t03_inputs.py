"""Read C45/C58 and public extended tapes. No redirects or substitutions."""
import io
import re
from zipfile import ZipFile
from datetime import datetime, timezone
from hashlib import sha256
from functools import lru_cache

import requests
import pandas as pd
import numpy as np

from t03_events import D, OUT, C45, C58, table

CACHE = D / '.cache' / 't03'
CARVER = 'https://raw.githubusercontent.com/robcarver17/pysystemtrade/bbf5cf823e16be1cca27493a94099eb8cf33f6e7/data/futures/multiple_prices_csv/'
ICE = 'https://raw.githubusercontent.com/rellis3/MacroFXModel/6e6fd91597a8d9b9a354cf580d5df2e7f0ccf3ec/analysis/output/stir_1m/'
BTP = 'https://raw.githubusercontent.com/jacopobb/BTP-BUND_Spread_R/95b686c1003795948d203d14710213098f781e64/ADJ_R2/'
ECB = 'https://data-api.ecb.europa.eu/service/data/EXR/D.USD.EUR.SP00.A?startPeriod=2010-01-01&endPeriod=2026-12-29&format=csvdata'
NY, BERLIN, LONDON = 'America/New_York', 'Europe/Berlin', 'Europe/London'
MIN = pd.Timedelta(minutes=1)
END = pd.Timestamp('2026-12-29')


def inputs():
    a = table('tables/market_sources.csv')
    b = table('inputs/sources.csv')
    for r in a.loc[a.file.isin(['EURUSD.zip','bund.zip','f_BUND.csv','f_SHATZ.csv','bb2.csv'])].itertuples():
        yield r.file, r.url, r.sha256
    for k, digest in [
            ('BUND','ee0602bfabc3e8aaf2d34a5772c7b5aae8be765e9285ccef51a136235fb47beb'),
            ('SHATZ','667e1d898f619123805341e51daf5b888d15e0ed982c7762ea25ff8cee779ca3'),
            ('EURIBOR-ICE','1c4a9595a55c4e4f757524c423cbb326ec93aea3c03f2afb91bb4c525e84f228'),
            ('BTP','1a000a8bad73ca818f1ade8aabe0654b85fa3b12c1e472e1128c9ed758932602')]:
        yield 'adj_'+k+'.csv', CARVER.replace('multiple_prices_csv','adjusted_prices_csv')+k+'.csv', digest
    ff = b.loc[b.file=='ff.csv'].iloc[0]
    yield ff.file, ff.url, ff.sha256
    yield 'f_EURIBOR-ICE.csv',CARVER+'EURIBOR-ICE.csv','91d1ba6cc827dc63cb2336052314d6338a6f9026bb2124b7d0002b1db1183290'
    yield 'f_BTP.csv',CARVER+'BTP.csv','a8c972149a657320ca2ef7a74ca9a1f9530ccf1cbb9c4327f4c9e450a489bd71'
    yield 'er_Z6.parquet',ICE+'ICEEU_ER3Z6.parquet','5976cce95739ee32895287b333cabcc3572036ee38b9fa19e9700c32c3fce397'
    yield 'ecb.csv',ECB,'0572117981ba0f842b070505366d299882a6944b3c32f9ec80ee071deb063e82'
    yield 'spread.xlsx',BTP+'Spread_daily_30_04.xlsx','068adadcfd71becc667c91c8b6020533a326bd5634f0f42b27ee3f35cb77a809'
    yield 'spread.rmd',BTP+'arma_garch_final.Rmd','ea5fc370d27552dc929fcc091537f62917f17ee5d7c278acb3647961b3fc9596'


def verify():
    CACHE.mkdir(exist_ok=True, parents=True)
    rows = []
    for name, url, digest in inputs():
        file = CACHE / name
        if not file.exists():
            r = requests.get(url, timeout=120, allow_redirects=False)
            assert r.status_code == 200, (name, r.status_code)
            assert sha256(r.content).hexdigest() == digest, name
            file.write_bytes(r.content)
        assert sha256(file.read_bytes()).hexdigest() == digest, name
        rows.append(dict(name=name, sha256=digest, accessed_utc=datetime.fromtimestamp(
            file.stat().st_mtime, timezone.utc).isoformat(timespec='seconds'), url=url))
    for ref,path in [(C45,'c45/inputs/events.csv'),(C45,'c45/inputs/indicators.csv'),
                     (C45,'c45/tables/euro_residuals.csv'),(C58,'c58/tables/windows.csv.gz')]:
        rows.append(dict(name=path,sha256='',accessed_utc='2026-12-30',url=f'https://github.com/mayank201181/Claudemacrotrades/blob/{ref}/research/{path}'))
    if not (OUT/'t03_sources.csv').exists() or len(pd.read_csv(OUT/'t03_sources.csv')) != len(rows):
        pd.DataFrame(rows).to_csv(OUT/'t03_sources.csv',index=False)


@lru_cache(None)
def raw(key):
    p = pd.read_csv(CACHE / f'f_{key}.csv',index_col='DATETIME',parse_dates=True)
    p = p[['PRICE','PRICE_CONTRACT']].sort_index().loc['2010':]
    assert p.index.is_unique
    return p


@lru_cache(None)
def cfd():
    # C45 market_clock.parquet_spot. Last valid quote in each 5-minute bucket.
    quotes = []
    with ZipFile(CACHE/'bund.zip') as z:
        for f in z.namelist():
            m = re.search(r'/1/[^/]+_1_(\d{4})-', f)
            if not m or int(m.group(1)) < 2012 or not f.endswith('.parquet'):
                continue
            p = pd.read_parquet(io.BytesIO(z.read(f)))
            ok = p.volume.gt(0) & p.close.between(p.low,p.high) & p.open.between(p.low,p.high)
            ok &= p.low.ge(75) & p.high.le(230) & (p.high <= 1.1*p.low)
            p = p.loc[ok]
            ends = pd.to_datetime((p.time//300+1)*300,unit='s',utc=True)
            quotes.append(pd.Series(p.close.values,index=ends).groupby(level=0).last())
    x = pd.concat(quotes).sort_index()
    assert x.index.is_unique
    return x


def carver_quotes(asset, width):
    p = raw(asset).between_time('06:00','20:59')
    p = p[(p.index.second==0) & (p.index.minute % width==0)].copy()
    if width == 15:
        p = p.loc['2013':'2019']
        t = (p.index-300*MIN).tz_localize(NY).tz_convert('UTC')
    else:
        p = p.loc['2013' if asset=='EURIBOR-ICE' else '2022':]
        t = p.index.tz_localize(LONDON).tz_convert('UTC')
        if asset == 'EURIBOR-ICE':
            # Historical ICE series uses UTC wall time. Clock moved during July 2023.
            t = t.where(p.index >= pd.Timestamp('2023-07-01'), p.index.tz_localize('UTC'))
            keep = (p.index < pd.Timestamp('2023-07-01')) | (p.index >= pd.Timestamp('2023-08-01'))
            p, t = p[keep].copy(), t[keep]
    p.index = t
    return p


def clock(asset, width):
    """Compare raw regular-hours returns to OANDA for clock identification only."""
    p = carver_quotes(asset,width)
    p = p[(p.index.hour>=7) & (p.index.hour<16)]
    def delta(x, step):
        return x - x.shift(freq=step*MIN).reindex(x.index)
    a = delta(p.PRICE,width).where(delta(p.PRICE_CONTRACT,width)==0).dropna()
    b = delta(cfd(),width).dropna()
    checks = []
    shifts = [-120,-60,-30,-15,0,15,30,45,60,75,90,120]
    wide = pd.DataFrame({k:b.shift(freq=-k*MIN).reindex(a.index) for k in shifts})
    for (yr,season),g in wide.groupby([wide.index.year,wide.index.tz_convert(LONDON).strftime('%Z')]):
        if len(g) < 120:
            continue
        corr = g.corrwith(a.loc[g.index])
        if not corr.notna().any():
            continue
        best = int(corr.idxmax())
        n = int(g[best].count())
        checks.append(dict(asset=asset,width=width,year=yr,season=season,n=n,peak_min=best,
                           peak_corr=corr[best],next_best=corr.drop(best).max()))
    return pd.DataFrame(checks)


def clocks():
    results = pd.concat([clock(a,w) for a,w in [('EURIBOR-ICE',60),('BTP',15),('BTP',60),('BUND',15),('BUND',60)]])
    p = pd.read_parquet(CACHE/'er_Z6.parquet')
    p.index = pd.to_datetime(p.time, utc=True) + MIN
    five = lambda s: (s - s.shift(freq=5*MIN).reindex(s.index)).dropna()
    x = five(p.close).between_time('08:00','16:00')
    y = five(cfd())
    a = pd.Series({k:x.corr(y.shift(freq=-k*MIN)) for k in (-60,-5,0,5,60)})
    assert a.idxmax() == 0 and a[0] > 0.40
    results.loc[len(results)+1] = ['ERZ6',5,2026,'BST',len(x.index.intersection(y.index)),0,a[0],a.drop(0).max()]
    results.to_csv(OUT/'t03_clock.csv',index=False,float_format='%.5f')
    return results


if __name__ == '__main__':
    verify()
    print(clocks().round(3).to_string(index=False))
