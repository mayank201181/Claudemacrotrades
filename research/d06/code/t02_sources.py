"""T02 public archives. Only article identifiers, codes and derived moves leave WORK."""
from functools import lru_cache
from hashlib import file_digest, sha256
from io import BytesIO
import json
from urllib.parse import urlsplit
from zipfile import ZipFile

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
import requests

from sources import CODE, WORK, NY, END

ROOT = WORK / 't02'
RECEIPTS = pd.read_csv(CODE / 't02_sources.csv').set_index('file', verify_integrity=True)
HOUR = {'USDKRW': ('KRW', 'KR'), 'USDBRL': ('BRL', 'BR'), 'USDINR': ('INR', 'IN'),
        'USDCOP': ('USDCOP', 'CO'), 'USDRUB': ('USDRUB', 'RU'), 'USDUAH': ('USDUAH', 'UA')}
HOSTS = {'github.com', 'raw.githubusercontent.com', 'home.treasury.gov',
         'query1.finance.yahoo.com', 'stats.bis.org'}
START = pd.Timestamp('2025-01-20 12:00', tz=NY)
THROUGH = END.tz_localize(NY) + pd.Timedelta(hours=17)


def download(url, path):
    for _ in range(2):
        with requests.get(url, timeout=180, stream=True, allow_redirects=False,
                          headers={'User-Agent': 'D06-public-research/1.0'}) as response:
            if response.is_redirect:
                assert urlsplit(url).hostname == 'github.com'
                url = response.headers['Location']
                assert urlsplit(url).hostname == 'release-assets.githubusercontent.com'
                assert urlsplit(url).scheme == 'https'
                continue
            if response.status_code != 200:
                raise ValueError(f'{path.name}: HTTP {response.status_code}')
            part = path.with_suffix(path.suffix + '.part')
            with part.open('wb') as handle:
                for piece in response.iter_content(2**20):
                    handle.write(piece)
            part.replace(path)
            return
    raise ValueError('Unexpected redirect')


@lru_cache(maxsize=None)
def asset_file(name):
    ROOT.mkdir(parents=True, exist_ok=True)
    path = ROOT / name
    assert path.name == name
    source = RECEIPTS.loc[name]
    route = urlsplit(source.url)
    assert route.scheme == 'https' and route.hostname in HOSTS
    if not path.is_file():
        download(source.url, path)
    with path.open('rb') as f:
        digest = file_digest(f, 'sha256').hexdigest()
    # Yahoo metadata, Treasury navigation and later BIS dates can change.
    # FX replay also checks the exact dated series used, excluding those fields.
    if route.hostname in {'github.com', 'raw.githubusercontent.com'}:
        assert digest == source.sha256, f'Changed immutable {name}'
    elif digest != source.sha256:
        print(f'{name} differs from original response, checking fields used.')
    return path


def wires():
    """Shared v7 dated headline archive, checksum required before opening."""
    return asset_file('wires.zip')


def headline_index():
    with ZipFile(wires()) as z:
        frames = []
        for f in sorted(z.namelist()):
            if '/headlines/' not in f or not f.endswith('.parquet'):
                continue
            if not any(f'publication_year={y}/' in f for y in (2025, 2026)):
                continue
            fields = ['article_id', 'provider', 'headline_semantics', 'publication_day', 'headline']
            frames.append(pq.read_table(BytesIO(z.read(f)), columns=fields).to_pandas())
    df = pd.concat(frames, ignore_index=True)
    df['date'] = pd.to_datetime(df.publication_day)
    df = df[df.date.between(pd.Timestamp('2025-01-01'), END)]
    return df.set_index(df.article_id.str.slice(0, 16), verify_integrity=True)


def public_text():
    # Never fetch links, images or stories inside a record.
    sources = [('truthsocial-archiver-posts.jsonl', 'id', 'created_at', 'text'),
               ('fj-news-archive.jsonl', 'guid', 'ts', 'headline')]
    output = {}
    for name, id_field, time_field, text_field in sources:
        for line in asset_file(name).open(encoding='utf8'):
            item = json.loads(line)
            ts = pd.Timestamp(item[time_field]).tz_convert(NY)
            if START <= ts <= THROUGH:
                if id_field == 'id':
                    assert item['profile_username'] == 'realDonaldTrump'
                else:
                    assert item['source'] == 'financialjuice'
                key = str(item[id_field])
                value = ts, item[text_field]
                assert key not in output or output[key] == value
                output[key] = value
    return output


def treasury():
    for key, words in [('jy2777', ['2025-01-10', 'Gazprom Neft', 'Surgutneftegas']),
                       ('sb0290', ['2025-10-22', 'Rosneft', 'Lukoil']),
                       ('sb0292', ['2025-10-24', 'Gustavo Petro']),
                       ('sb0135', ['2025-05-08', 'Hebei Xinhai']),
                       ('sb0613', ['2026-08-24', 'Operation Economic Outcast', 'Secondary Sanctions'])]:
        html = asset_file(key + '.html').read_text().lower()
        date = pd.Timestamp(words[0])
        assert words[0] in html or date.strftime('%B %-d, %Y').lower() in html
        assert all(w.lower() in html for w in words[1:])
    return pd.read_csv(asset_file('tariff-rate-tracker-revision_dates.csv')).set_index('revision')


def hourly_marks(ticker):
    """The hour stamped 16:00 NY supplies the closing quote at 17:00 NY."""
    raw = json.loads(asset_file(ticker + '.json').read_bytes())
    (r,) = raw['chart']['result']
    assert r['meta']['symbol'] == ticker + '=X'
    t = pd.to_datetime(r['timestamp'], unit='s', utc=True).tz_convert(NY)
    close = pd.Series(r['indicators']['quote'][0]['close'], index=t).dropna()
    d = close.index
    valid = ((d.hour <= 16) & (d.minute == 0) & (d.weekday < 5)
             & (d.year >= 2025) & (d <= THROUGH)
             & ~d.strftime('%m-%d').isin(['01-01', '12-25']))
    close = close.loc[valid]
    close = close.groupby(close.index.normalize()).tail(1)
    assert close.index.is_monotonic_increasing and (close > 0).all()
    ending = close.index.hour + 1
    close.index = close.index.tz_localize(None).normalize()
    return close, pd.Series(ending, index=close.index)


def restricted_check():
    """Do not turn a static quote or a series break into a measured response."""
    cup, _ = hourly_marks('USDCUP')
    irr, _ = hourly_marks('USDIRR')
    assert len(cup) == 510 and cup.nunique() == 1
    assert irr.pct_change().abs().idxmax() == pd.Timestamp('2026-01-06')
    assert irr.loc['2026-01-06'] / irr.loc['2025-12-31'] > 20


def thin_fx(symbol):
    """BIS only for C12 warm-up. Keep actual ending hour on every later mark."""
    ticker, code = HOUR[symbol]
    close, ending = hourly_marks(ticker)
    past = pd.read_csv(asset_file(code + '.csv'), parse_dates=['TIME_PERIOD'])
    assert past.REF_AREA.eq(code).all() and past.CURRENCY.eq(symbol[-3:]).all()
    past = past.set_index('TIME_PERIOD').OBS_VALUE.dropna().sort_index()
    past = past[(past.index.year < 2025) & (past.index.weekday < 5)]
    x = pd.concat([past, close])
    hours = ending.reindex(x.index)
    digest = sha256(pd.DataFrame({'value': x, 'end': hours}).to_csv(
        date_format='%Y-%m-%d', float_format='%.11g', lineterminator='\n').encode()).hexdigest()
    pins = pd.read_csv(CODE / 't02_clocks.csv').set_index('asset')
    assert digest == pins.loc[symbol, 'series_sha256'], f'Dated marks changed for {symbol}'
    return x, hours


# US Census country codes from the daily_by_country.csv in the same Yale release.
COUNTRIES = {'CN': '5700', 'KR': '5800', 'JP': '5880', 'CA': '1220', 'MX': '2010',
             'CO': '3010', 'BR': '3510', 'IN': '5330', 'RU': '4621', 'FR': '4279',
             'DE': '4280', 'ES': '4700', 'GB': '4120', 'DK': '4099', 'NO': '4039',
             'NL': '4210', 'FI': '4050', 'SE': '4010', 'IT': '4759', 'UA': '4623'}


def tariff_history():
    """Cross-check selected statutory tiers, never project the July file beyond publication.

    Use only the Yale actual/ panel snapshots. Dates indicate first
    panel observation, not necessarily legal commencement or customs collection.
    """
    path = asset_file('yale.zip')
    derived = ROOT / 'tariff_checks.csv'
    # Reuse derived tier maxima only if they match the validated extraction.
    pin = '6e095783f017b64dd014f37a9d8533d88beb862f36fc0e8bd72c3a91273f1b6c'
    if derived.is_file() and sha256(derived.read_bytes()).hexdigest() == pin:
        return pd.read_csv(derived, parse_dates=['date']).set_index(['iso', 'date'])
    codes = {v: k for k, v in COUNTRIES.items()}
    columns = ['hts10', 'country', 'statutory_rate_ieepa_recip', 'statutory_rate_ieepa_fent',
               'statutory_rate_232', 'statutory_rate_s122']
    stats = []
    with ZipFile(path) as z:
        for f in sorted(z.namelist()):
            if '/actual/snapshots/' not in f or not f.endswith('/rates.parquet'):
                continue
            date = pd.Timestamp(f.split('valid_from=')[1][:10])
            if date > pd.Timestamp('2026-07-24'):
                continue
            pf = pq.ParquetFile(BytesIO(z.read(f)))
            batches = []
            for b in pf.iter_batches(columns=columns, batch_size=200_000, use_threads=False):
                mask = pc.is_in(b.column('country'), value_set=pa.array(list(codes)))
                batches.append(b.filter(mask))
            x = pa.Table.from_batches(batches).to_pandas()
            x.columns = ['hts10', 'iso', 'recip', 'fent', 's232', 's122']
            x['iso'] = x.iso.map(codes)
            assert set(x.iso.unique()) == set(COUNTRIES)
            # Maximum printed statutory line in each jurisdiction and channel.
            q = x.groupby('iso')[['recip', 'fent', 's232', 's122']].max()
            for key, country, hs, field in [
                ('steel', 'CA', '7208', 's232'), ('aircraft', 'CA', '8802', 's232'),
                ('wine', 'FR', '2204', 'recip'), ('autos', 'DE', '8703', 's232')]:
                a = x[(x.iso == country) & x.hts10.str.startswith(hs)]
                q.loc[country, key] = a[field].max()
            q = q.mul(100).round(4)
            q['date'] = date
            stats.append(q.reset_index())
    result = pd.concat(stats).set_index(['iso', 'date']).sort_index()
    assert not result.index.has_duplicates
    data = result.to_csv(float_format='%.6g', lineterminator='\n').encode()
    assert sha256(data).hexdigest() == pin
    derived.write_bytes(data)
    return result
