"""D12.6 | Public nearby prices, roll calendars and target-weight transcriptions.

Run from research/d12 after sourcing code/env.sh. All GitHub data are versioned
public files. Only content retrieved from the listed public source URLs is read.
"""
import base64
from datetime import UTC, datetime
from hashlib import sha256
from io import BytesIO
import json
import exchange_calendars as xc
import numpy as np
import pandas as pd
import requests

from common import CHECK, US_END, yahoo
from sources import CACHE, TABLES, yf_file

NAMES = dict(BZ='Brent', CL='WTI', HO='Heating oil', GC='Gold', SI='Silver', HG='Copper', NG='Natural gas')
FILES = dict(BZ='Brent(CO)', CL='Crudeoil', HO='Heatingoil(HO)', GC='Gold', SI='Silver(SI)',
             HG='Copper', NG='Naturalgas')
PIN = {
    'basket': ('BMR-Com/US-commodity-desk', 'b15f27c0541868748ae2f1da26036ce72da3db3a'),
    'rules': ('hoff01/roll-tracker', '0483624aabfbbfcdcb1db12c0323b622339d2652'),
    'bcom': ('perion0x/index', '164ca7bef825fa384f7c835b6d49a0d75a36380e'),
    'curve': ('aaryan-gandhi/commodity_carry_project', 'd635210c2238b6aa7b072a69e35e5d8d5256aaf5'),
}
receipts = []


def github(key, path):
    repo, rev = PIN[key]
    url = f'https://api.github.com/repos/{repo}/contents/{path}?ref={rev}'
    cache = CACHE / ('t6_' + path.rsplit('/', 1)[1] if '/' in path else 't6_' + path)
    receipt = cache.with_suffix(cache.suffix + '.meta')
    if not cache.exists():
        result = requests.get(url, timeout=45, allow_redirects=False)
        result.raise_for_status()
        doc = result.json()
        assert doc['path'] == path and doc['encoding'] == 'base64'
        raw = base64.b64decode(doc['content'])
        assert len(raw) == doc['size']
        receipt.write_text(json.dumps(dict(file=cache.name, url=url, sha256=sha256(raw).hexdigest(),
                                           fetched_utc=datetime.now(UTC).isoformat(timespec='seconds'))))
        cache.write_bytes(raw)
    raw = cache.read_bytes()
    meta = json.loads(receipt.read_text())
    assert meta['url'] == url and sha256(raw).hexdigest() == meta['sha256']
    receipts.append(meta)
    return raw


def current(symbol, rows):
    p = yahoo(symbol).close
    receipts.append(json.loads((CACHE/(yf_file(symbol).name + '.meta')).read_text()))
    assert p.index[-1] == US_END and p.reindex(CHECK[:3]).notna().all() and CHECK[-1] not in p.index
    rows.append(dict(symbol=symbol, end=US_END.date(), **{str(day.date()): p.at[day] for day in CHECK[:3]},
                     **{str(CHECK[-1].date()): 'closed'}))
    return p


def input_prices():
    """A complete historical panel and a separate provisional target to avoid splicing maturities."""
    rows = []
    gsci = current('^SPGSCI', rows)
    ref = xc.get_calendar('XNYS', start='2006-01-01', end='2027-12-31')
    assert ref.sessions_in_range('2007-01-01', US_END).equals(gsci.loc['2007':].index)
    raw = github('bcom', 'BCOM_historical.csv')
    bcom = pd.read_csv(BytesIO(raw), skiprows=3, header=None, index_col=0, parse_dates=[0])[1]
    assert bcom.index.max() == pd.Timestamp('2026-04-27') and bcom.index.is_unique
    windows = []
    method = json.loads(github('rules', 'public_roll/config/index_methodologies.json'))
    for family, ticker, spot in [('BCOM', 'BCOM', bcom), ('GSCI', 'SPGSCI', gsci)]:
        rule, = [x for x in method['indexes'] if x['id'] == ticker]
        positions = rule['roll_business_days']
        assert positions == ([6, 7, 8, 9, 10] if family == 'BCOM' else [5, 6, 7, 8, 9])
        for year in range(2008, 2028):
            jan = ref.sessions_in_range(f'{year}-01-01', f'{year}-01-24')[:10]
            if year < 2027:
                actual = spot.loc[f'{year}-01'].iloc[:10]
                assert actual.notna().all() and actual.index.equals(jan), (family, year)
            dates = [jan[i-1] for i in positions]
            windows.append(dict(index=family, year=year,
                                rule=f'Jan BD{positions[0]}-{positions[-1]}', **{
                                    f'd{i}': day for i, day in enumerate(dates)},
                                clock='10 observed index dates match XNYS' if year < 2027 else 'projected XNYS',
                                provider_notice='unverified'))
    calendars = pd.DataFrame(windows)
    calendars.to_csv(TABLES/'t6_calendar.csv', index=False)

    past, live = {}, {}
    # Preserve exceptional full futures dates inside the index grid.
    # January 2007 is only a warm-up for the earliest rolling state.
    grid = gsci.loc['2006-12-01':'2026-01-31'].index.union(pd.to_datetime([
        '2012-10-29', '2012-10-30', '2018-12-05', '2025-01-09']))
    for key, file in FILES.items():
        blob = github('curve', f'data/raw/{file}.csv')
        # D11 T07's archive. For natural gas the source contains overlapping
        # records from March 2026, outside this explicitly bounded history.
        if key == 'BZ':
            assert sha256(blob).hexdigest() == '10227b0fcd6d8b60a0a96b7514f51b161cd8521ce91ca8d88880b5890b6e47b3'
        raw = pd.read_csv(BytesIO(blob), index_col=0, parse_dates=[0],
                          date_format='%d/%m/%Y', usecols=[0, 1])
        marks = raw.iloc[:, 0]
        marks = marks[(marks.index >= grid[0]) & (marks.index <= grid[-1])]
        assert marks.index.is_unique and marks.index.is_monotonic_increasing
        hist = marks.reindex(grid) / (100 if key in ('HG', 'HO') else 1)
        assert hist.notna().all() and hist.ne(0).all()
        past[key] = hist
        tape = current(key+'=F', rows)
        live[key] = tape.reindex(gsci.loc['2025-10-01':].index)
        assert live[key].notna().all()
        named = {'BZ':'BZG27.NYM', 'HO':'HOF27.NYM', 'CL':'CLG27.NYM'}.get(key)
        if named:
            dated = current(named, rows)
            assert np.allclose(tape.loc[CHECK[:3]], dated.loc[CHECK[:3]])
    pd.DataFrame(rows).to_csv(TABLES/'t6_tail.csv', index=False, float_format='%.5f')
    return calendars, past, live, {'GSCI':gsci, 'BCOM':bcom}


def targets():
    weights = json.loads(github('basket', 'data/index_flows/index_defs.json'))
    check = json.loads(github('rules', 'public_roll/config/index_weights.json'))['weight_sets']
    rows = []
    for index, col in [('BCOM', 'bcom_target'), ('GSCI', 'gsci_reference')]:
        lookup = weights[col]
        for year, data in lookup.items():
            assert abs(sum(data.values()) - 100) < .0001
            for symbol, wt in data.items():
                last = lookup.get(str(int(year)-1), {}).get(symbol, np.nan)
                asset = {'BRN':'BZ', 'LCA':'HG'}.get(symbol, symbol)
                rows.append(dict(index=index, year=int(year), symbol=symbol,
                                 commodity=weights['markets'][symbol]['name'],
                                 price_proxy=asset if asset in NAMES else '',
                                 weight_pct=wt, previous_pct=last, change_pp=wt-last,
                                 measure='target' if index == 'BCOM' else 'reference dollar weight'))
        # Separate public transcription for the 2026 energy subset.
        secondary, = [x for x in check if x['index_id'] == ('SPGSCI' if index == 'GSCI' else 'BCOM')]
        assert secondary['weight_year'] == 2026
        for item in secondary['components']:
            key = dict(wti='CL', brent='BRN', ulsd='HO', natural_gas='NG',
                       gasoil='ULS', rbob='RB')[item['product']]
            assert abs(lookup['2026'][key]-item['target_weight_pct']) < .000051
    frame = pd.DataFrame(rows)
    frame.to_csv(TABLES/'t6_weights.csv', index=False, float_format='%.6f')
    pd.DataFrame(receipts).drop_duplicates().to_csv(TABLES/'t6_sources.csv', index=False)
    return frame.loc[frame.price_proxy.ne('')].set_index(['index','year','price_proxy'])


if __name__ == '__main__':
    windows, history, latest, indexes = input_prices()
    print(windows.tail(3))
    print(targets().tail())
