"""Audit the closing marks and the last published report for each covered market."""
from hashlib import sha256

import numpy as np
import pandas as pd

from markets import dated_brent, dxy_close, quote, final_minute
from sources import CODE, DAILY, END, OUTPUT, SPOT, WORK, verify


def main():
    verify()
    coverage = pd.read_csv(WORK / 'market_coverage.csv', index_col='asset')
    audit = []
    for asset, row in coverage.iterrows():
        file = OUTPUT / (asset + '.csv')
        assert sha256(file.read_bytes()).hexdigest() == row.sha256
        x = pd.read_csv(file, index_col='date').value
        assert x.index.is_unique and x.index.is_monotonic_increasing
        assert len(x) == row.n and x.index[0] == row.start and x.index[-1] == row.end
        assert x.iloc[-1] == row['last'] and pd.Timestamp(row.end) <= END
        assert row.stale_days == 0
        comparison, note = None, ''
        if asset in {'SPX', 'DAX'}:
            bars = quote(asset, '_check')
            times = pd.to_datetime(bars['timestamp'], unit='s', utc=True)
            px = pd.Series(bars['indicators']['quote'][0]['close'], index=times).dropna()
            comparison = px[px.index.date == END.date()].iloc[-1]
            note = 'Pre-auction hourly close. The published daily update matches the selected mark.'
            confirmed = quote(asset, '_confirmed')['meta']['regularMarketPrice']
            assert abs(confirmed - x.iloc[-1]) < .005
        elif asset in {'SOX', 'NDX', 'CAC', 'KLCI', 'HSCEI'}:
            meta = quote(asset, '_check')['meta']
            stamp = pd.Timestamp(meta['regularMarketTime'], unit='s', tz='UTC')
            assert stamp.date() == END.date()
            comparison = meta['regularMarketPrice']
            note = 'Same-date exchange price from the hourly response'
            assert abs(x.iloc[-1] - comparison) < .01
        elif asset == 'Brent':
            meta = quote(asset, '_check')['meta']
            assert pd.Timestamp(meta['regularMarketTime'], unit='s', tz='UTC').date() > END.date()
            comparison = meta['previousClose']
            note = 'Active BZ=F prior close matches March. February is the comparable listed delivery.'
            feb, mar = dated_brent('BZG27.NYM'), dated_brent('BZH27.NYM')
            assert abs(mar.at[END] - comparison) < .005
            assert np.allclose(x.iloc[-2:], feb.iloc[-2:], rtol=0, atol=.005)
            assert (x.iloc[-1] / x.iloc[-2] - 1) >= .035
        elif asset in SPOT and asset not in {'USDIDR'}:
            comparison, time = final_minute(asset)
            note = f'{time} New York, final observed minute before 17:00'
            assert abs(x.iloc[-1] - comparison) < .0001
        elif asset == 'DXY':
            hourly = dxy_close('1h')
            np.testing.assert_allclose(x.tail(len(hourly)), hourly, rtol=0, atol=.0001)
            comparison = hourly.iat[-1]
            note = '16:59 NY minute agrees with the 16:00–17:00 hourly bar, 15–22 Dec'
        audit.append(dict(asset=asset, symbol=(DAILY | SPOT | {'Brent': 'BZG27.NYM', 'USDIDR': ''}).get(asset, ''),
                          date=row.end, mark=row['last'], convention=row.source,
                          compare=comparison, comparison=note))
    pd.DataFrame(audit).to_csv(CODE / 'close_check.csv', index=False, float_format='%.12g')
    pos = OUTPUT / 'positions.csv'
    assert sha256(pos.read_bytes()).hexdigest() == (WORK / 'positions.sha256').read_text().split()[0]
    tape = pd.read_csv(pos, parse_dates=['report', 'released'])
    assert (tape.report < tape.released).all() and tape.released.max() <= END
    assert np.array_equal(tape.net, tape.long - tape.short)
    last = tape.sort_values('released').groupby('asset').tail(1).sort_values('asset').copy()
    last['age_days'] = (END - last.report).dt.days
    last.to_csv(CODE / 'position_check.csv', index=False, float_format='%.9g')
    for name in ('market_coverage.csv', 'positions.sha256', 'market_clocks.csv'):
        (CODE / name).write_bytes((WORK / name).read_bytes())
    print(f'{len(coverage)} market panels and {len(last)} futures contracts checked')


if __name__ == '__main__':
    main()
