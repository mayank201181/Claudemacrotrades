"""C45 reproducible public price acquisition. No macro outcomes or model reads."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from urllib.parse import quote
import csv
import time
import zipfile

import requests

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / '.cache' / 'markets'
TABLES = ROOT / 'tables'
RAW = 'https://raw.githubusercontent.com/'
DESK = RAW + 'mayank201181/Claudemacrotrades/'
SPOT = {
    'EURUSD': '9cf33603df4a6c66573fca4ffbeee03e5557c64c',
    'USDCHF': '406ce0b11ef2cc83d2b7b5ebd7e422b9212867c7',
    'GBPUSD': '8d799c3d364597a6d1c4d706ca4b9953d18ade67',
    'USDJPY': '4b79b8f4e6b74e295e4ba61a9d6f5c9cc0900cf5',
    'USDCAD': '5684f716c4bfcdd82b01cdc08105ba4d4a43ba64',
    'AUDUSD': '50b59a4eecaa348956205c1c7ed8bf7b64bcf6ba',
    'NZDUSD': 'd1072bdfb21b5e9109d2a6a8641987891d5b85ae',
    'USDCNH': '28ad0dd629c2f22ad2cfab57ee82a476e5e6a0ae',
    'USDTHB': 'e651ca492ce3018aadcf40d65d816e34d710720d',
    'USDSGD': '6242d3f83b035e8a193c9d7e7e2d137d9e5850bf',
    'bund': 'b53de9f6e1e2a4b57d0c673515095598b3ef9836',
}
FUT = ['SHATZ', 'BUND', 'OAT', 'BONO', 'CH10']
MINUTE = {
    'FGBS': ['20251208','20260306','20260608','20260908','20261208'],
    'FGBL': ['20261208'],
}
CASH = 'https://data-api.ecb.europa.eu/service/data/'
EM = ['KRW', 'IDR', 'PHP']
ASIA = ('KRW', 'IDR', 'PHP', 'THB', 'CNY', 'SGD', 'USD', 'JPY', 'AUD')


def urls():
    """Each archived file is identified by commit and/or SHA256 receipt."""
    jobs = {}
    for key, pin in SPOT.items():
        repo = 'DE10YBEUR_Bund' if key == 'bund' else key + '_' + key
        jobs[key + '.zip'] = 'https://codeload.github.com/bunqii/OANDA_' + repo + '/zip/' + pin
    for key in FUT:
        prefix = RAW + 'robcarver17/pysystemtrade/bbf5cf823e16be1cca27493a94099eb8cf33f6e7/'
        jobs['f_' + key + '.csv'] = prefix + 'data/futures/multiple_prices_csv/' + key + '.csv'
    prefix = RAW+'rellis3/MacroFXModel/6e6fd91597a8d9b9a354cf580d5df2e7f0ccf3ec/analysis/output/stir_1m'
    for symbol,contracts in MINUTE.items():
        for expiry in contracts:
            folder='_bonds' if symbol=='FGBL' else ('_hist' if expiry<'20260908' else '')
            file=f'EUREX_{symbol}_{expiry}_M.parquet'
            jobs[file]=prefix+folder+'/'+file
    for key in ('de', 'es'):
        prefix = RAW + 'julesvntr/sovereign-rates/620e74367c6b33fad541d4746fb05488abd1be48/'
        jobs[key + '_curve.csv'] = prefix + 'docs/data/curves/' + key + '.csv'
    jobs['de_yield.csv'] = RAW + 'datasets/germany-government-bond-yields/aa5d06728097b9677c6e0dc576ce622430401705/data/daily.csv'
    jobs.update({
        'g10.json': RAW + 'danielprudhomme/fx-yields-2y/c4009bcbaa4e98075128c54bcf4a846d57e2fc8a/yields2y.json',
        'kept.json': DESK + 'a690c26b156f9c76c200639c4b736cd3a711ffb6/moves_kept.json',
        'RBA.csv': 'https://www.rba.gov.au/statistics/tables/csv/f2-data.csv',
        'bb2.csv': RAW + 'poctave/gas-bund-curve/51f2fe11001e19edb531f1ccfdde3f0b813bc9d6/data/raw/bbk_bund_2y_BBSSY.D.REN.EUR.A610.000000WT0202.A.csv',
        'bb10.csv': RAW + 'poctave/gas-bund-curve/51f2fe11001e19edb531f1ccfdde3f0b813bc9d6/data/raw/bbk_bund_10y_BBSSY.D.REN.EUR.A630.000000WT1010.A.csv',
        'phei_igsyc.csv': RAW + 'Seravians/SVAR/d28f09ca1ed3a47c387f4bc6130a895c5d02f083/data/raw/markets/phei_igsyc.csv',
        'id_curves_data.json': RAW + 'black-knight-research/Dashboard/583ca2a2de7b5677820084c23d973f51f66095e1/indonesia/data/curves.json',
        'id_curve.csv': RAW + 'AsiaDecoded/Asia-vitals/60389a4548176349e8964300da1a9eab3feba6e4/data/id/djppr/id_yield_daily.csv',
        'cn_curve.csv': RAW + 'ericxuzhesheng/China-US-Rate-Mechanism/58043c3a72fd2b226b15d6f0520876fb93308ea4/data/cn_bond_yield.csv',
        'cgb_ytm.json': RAW + 'jy-zhang-sig/bond-yield-curve/fd55ae481545b6906f253e42835a569dc39e9294/data_gov_ytm.json',
        'kr10.csv': RAW + 'Hamnipig/liquidity-monitor/af8894e582662f1e5228445daf9a12ef7d21027a/regime/regime_data/raw/ecos_817Y002_010210000.csv',
        'kr_bonds.csv': RAW + 'dlrjsdndlsepdy/rate-dashboard/03dfc0294fd1bebf04a2ae55dd8b3ffbc5e45e6c/data/rates.csv',
        'ph.csv': RAW + 'minjoukang-jpg/benchmarkrates/9eacf980f8bc503b060694d3fb4f205bad18d817/data/BVAL.csv',
        'ca_all.csv': RAW + 'Max123-cloud37672/goc-yield-analysis/45b27d2a7504ec36786271e22631f7a233411b06/data/bond_yields_all.csv',
        'ca_core.csv': RAW + 'CSCoder33/Yield_Curve_History_Dashboard_U.S._Canada/a9f7a884b3d0cdb40b281f1541141c19254bef99/data/processed/daily.csv',
        'ch.csv': RAW + 'EduardoVieiraBeltrao/swiss-bond-yield-forecasting/12cfb3e08fcc3d7ae0455dd0707aaf68c348cb71/data/processed/swiss_yields_daily.csv',
    })
    for nation in ['fr','ger']:
        for tenor in [2,10]:
            jobs[f'{nation}{tenor}.csv'] = (RAW + 'rrawatt/10-2-year-bonds-as-recession-predictors/'
                          f'45f4ea3795770de21e3213540e8d58aed636ad25/data%20historical/{nation}{tenor}year.csv')
    jobs['jgb.csv'] = DESK + '7347b50e9ea982b251341c058608c93cbc1b2d0a/jp/mof_jgb_yields.csv'
    jobs['jgb_live.csv'] = 'https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv'
    jobs['es2.csv'] = (RAW+'LordNeverWinter/datos_master/1cc87f0942586a1724514cada321b93462cabe36/'
                       +'actividad1_sis_trading/Spain%202-Year%20Bond%20Yield%20Historical%20Data%282%29')
    for y in [1,10]:
        jobs[f'th{y}.csv'] = (RAW+'wthanan/MFIN20BLUE/519949a8db72b19d53c2fa4d88d76b2fdf6d6e4b/'
                              +f'Thailand_{y}Y_Bond_Yield_Historical_Data.csv')
    # Individual official yield series preserved as dated open archives.
    ratesplot = RAW + 'TerryJDeveau/ratesplot/e718f8a8837fcf388e493ce9636a02c5c37b7fbd/ratesplot/data/'
    for y in [2,10]:
        for nation,stem in {
            'snb':f'snb/rendeiduebd.CHF.{y}J',
            'mofcn':f'mofcn/YIELD.{y}Y',
            'boc':f'boc/BD.CDN.{y}YR.DQ.YLD',
            'fr':f'webstat/FM.D.FR.EUR.FR2.BB.FRMOYTEC{y}.HSTA',
            'de':f'bbk/BBSIS.D.I.ZST.ZI.EUR.S1311.B.A604.R{y:02d}XX.R.A.A._Z._Z.A',
            'jp':f'mof/{y}Y',
            'au':f'rba/FCMYGBAG{y}D',
        }.items():
            jobs[f'{nation}{y}_official.csv'] = ratesplot+stem+'.csv'
    for key in ASIA:
        jobs[key + '_ref.csv'] = CASH + 'EXR/D.' + key + '.EUR.SP00.A?startPeriod=2009-12-01&format=csvdata'
    for symbol in EM + ['SGD','JPY','THB','AUDUSD','CNY','CNH','EURUSD','GBPUSD','CHF','CAD','NZDUSD']:
        for width, start in [('1h', 1735689600), ('5m', 1793404800), ('30m', 1793404800)]:
            if width=='30m' and symbol not in EM + ['SGD','JPY','AUDUSD']:
                continue
            jobs[symbol + '_' + width + '.json'] = ('https://query1.finance.yahoo.com/v8/finance/chart/'
                    + quote(symbol + '=X') + f'?period1={start}&period2=1798156800&interval={width}')
    return jobs


def retrieve(item):
    key, url = item
    target = CACHE / key
    if not target.is_file():
        for retry in range(3):
            try:
                resp = requests.get(url, headers={'User-Agent': 'C45-public-data-study/1.0'}, timeout=240)
                if resp.status_code == 429:
                    time.sleep(max(5, int(resp.headers.get('Retry-After', '30'))))
                    continue
                resp.raise_for_status()
                data = resp.content
                if key.endswith('.zip'):
                    assert zipfile.is_zipfile(BytesIO(data)), key
                    target.write_bytes(data)
                elif key.endswith('.json'):
                    assert resp.json()
                    target.write_bytes(data)
                else:
                    assert data and b'<html' not in data[:512].lower()
                    target.write_bytes(data)
                print('Downloaded', key, len(data), flush=True)
                break
            except (requests.RequestException, AssertionError, ValueError) as exc:
                print(key, str(exc)[:160], flush=True)
                time.sleep(1 + 3*retry)
    if not target.exists():
        return dict(file=key,url=url,bytes=0,sha256='',fetched_utc='')
    stamp = datetime.fromtimestamp(target.stat().st_mtime, timezone.utc).isoformat(timespec='seconds')
    return dict(file=key, url=url, bytes=target.stat().st_size, sha256=sha256(target.read_bytes()).hexdigest(), fetched_utc=stamp)


def fetch():
    CACHE.mkdir(exist_ok=True, parents=True)
    jobs = urls()
    first = [(k, v) for k,v in jobs.items() if k.endswith('.zip')]
    second = [(k, v) for k,v in jobs.items() if not k.endswith('.zip')]
    with ThreadPoolExecutor(2) as big, ThreadPoolExecutor(2) as small:
        prices = big.map(retrieve, first)
        records = list(small.map(retrieve, second)) + list(prices)
    dest = TABLES / 'market_sources.csv'
    if dest.exists():
        stored = {r['file']:r['sha256'] for r in csv.DictReader(dest.open())}
        changed = [r['file'] for r in records if stored.get(r['file']) and stored[r['file']] != r['sha256']]
        if not changed and set(stored)==set(jobs) and all(r['bytes'] for r in records):
            return
        if changed:
            print('Revised data versus study, inspect before replay', changed)
            dest = CACHE / 'new_sources.csv'
    with dest.open('w', newline='') as fd:
        writer = csv.DictWriter(fd, fieldnames=records[0].keys(), lineterminator='\n')
        writer.writeheader()
        writer.writerows(sorted(records,key=lambda r:r['file']))
    if any(not r['bytes'] for r in records):
        raise RuntimeError('Missing source. Check manifest.')


if __name__ == '__main__':
    fetch()
