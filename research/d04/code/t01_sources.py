"""D04/1. Reuse the C12 NY clocks, raw price readers and publication calendar.

Run t01_holds.py after staging C12 at work/c12. All responses and receipts
are local cache files. A changed pinned source is a hard error.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZipFile
import csv
import json
import re
import subprocess
import sys

import numpy as np
import openpyxl
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'work' / 't01'
C12 = ROOT / 'work' / 'c12'
PIN = 'ba4d863e9534369c48c5da76053eee7df9c95d18'
CUT = pd.Timestamp('2026-12-17')
WORK.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(C12 / 'code'))
MODULES = {
    'fx': '6528a46a2afea1a60661f78cfc73de66be68a0ee703a82675f4290768a879e2a',
    'rates': '2769c553cd2e16b4035e3fd21032a8dc18c502ede35f32518de5894113357632',
    'tff': '71065699f4f7ef07a3b5ef97b60a37282f20cf075b04a27fc0991db99fbd1598',
    'early_fx': 'fdd69be6664c8e0ad661780a2858fc5e23686642b1607e44387074ced834761b',
    'metrics': 'b5d3c6ba7a8b25323498534794cc94cc97f5b1f73e30d9a44862155c9925d926',
    'neighbours': '555dd68b4ea4e2003ef384abc378ba737970ab2f17ccd327a547847ba1c4e32b',
}
for name, digest in MODULES.items():
    code = (C12 / 'code' / f'{name}.py').read_bytes()
    assert sha256(code).hexdigest() == digest, f'Stage C12 {PIN} for {name}.py'

import fx
import early_fx
import rates
import tff


fx.CACHE = WORK / 'fx'
early_fx.CACHE = WORK / 'fx'
rates.CACHE = WORK / 'rates'
tff.CACHE = WORK / 'tff'
HOSTS = {'www.bankofengland.co.uk', 'www.federalreserve.gov', 'raw.githubusercontent.com',
         'query1.finance.yahoo.com', 'data-api.ecb.europa.eu', 'www.rba.gov.au'}


def get(name, url, digest=None, folder=WORK / 'probe'):
    assert name == Path(name).name
    loc = urlsplit(url)
    assert loc.scheme == 'https' and loc.hostname in HOSTS
    folder.mkdir(exist_ok=True)
    path, meta = folder / name, folder / (name + '.meta')
    if not path.exists():
        r = requests.get(url, timeout=120, allow_redirects=False,
                         headers={'User-Agent': 'D04-public-markets-research/1.0'})
        if r.status_code != 200:
            raise RuntimeError(f'{name} HTTP {r.status_code}')
        rec = dict(url=url, date=datetime.now(UTC).isoformat(), sha256=sha256(r.content).hexdigest())
        path.write_bytes(r.content)
        meta.write_text(json.dumps(rec))
    saved = json.loads(meta.read_text())
    assert saved['url'] == url and saved['sha256'] == sha256(path.read_bytes()).hexdigest()
    assert digest is None or digest == saved['sha256'], name
    return path


def fx_acquire():
    requests_ = []
    for kind in ['fx', 'early']:
        with (C12 / 'code' / f'{kind}_sources.csv').open() as f:
            for row in csv.DictReader(f):
                name, url = row['input'], row['url']
                if kind == 'early':
                    if '2026H1' in name or any(str(year) + '.csv.gz' in name for year in (2005, 2006, 2018)):
                        continue
                elif not (name.endswith('.parquet') or name in {s + '.json' for s in [*fx.BAR_REFS, 'DXY', 'DXYwarm']}):
                    continue
                if name.endswith('.json'):
                    url = url.replace('period2=1797465600', 'period2=1797552000')
                digest = row['sha256'] if urlsplit(url).hostname == 'raw.githubusercontent.com' else None
                requests_.append((name, url, digest, fx.CACHE))
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(lambda args: get(*args), requests_))


# Latest sterling close and historical prices. Through 2004, prefer timed
# minute data because the early D03 daily bars can be an hour early in winter.
def fx_panels():
    fx_acquire()
    fx.END = CUT
    early_fx.TEST_YEARS = (2003, 2004)
    dxy, warm = fx.yahoo('DXY'), fx.yahoo('DXY', 'DXYwarm.json')
    common = warm.index.intersection(dxy.index)
    assert len(common) >= 60 and np.allclose(warm[common], dxy[common], atol=.0001)
    marks = {'Fed': pd.concat([warm.loc[warm.index < dxy.index[0]], dxy])}
    lags = {}
    with ZipFile(early_fx.CACHE / 'h10.zip') as z:
        xml = z.read('H10_data.xml').decode()
    for bank, sym in fx.BANKS.items():
        if bank == 'Fed':
            continue
        x = early_fx.minute_prices(bank, overlap=True)
        # Same NY-noon clock test as C12, extended to 2003–04.
        years = range(2000 if bank == 'RBNZ' else 1999, 2005)
        check = early_fx.summary(bank, early_fx.FEEDS[bank], x, early_fx.noon(bank, xml, years),
                                 (11, 12, 13), 45)
        assert len(check) == 2 * len(years)
        assert all(o['common_n'] >= 40 and o['closest_hour'] == '12' for o in check)
        early = early_fx.marks(bank, x, reference=True).set_index('date')
        lags[bank] = early.lag
        files = sorted(fx.CACHE.glob(f'OANDA_{sym}_*.parquet'))
        assert len(files) == 3
        bars = pd.concat([pd.read_parquet(p, columns=['time', 'close']) for p in files])
        ny = pd.to_datetime(bars.time, unit='s', utc=True).dt.tz_convert(fx.NY)
        assert ny.dt.hour.eq(17).all() and ny.dt.minute.eq(0).all()
        dates = ny.dt.tz_localize(None).dt.normalize() + fx.DAY
        daily = pd.Series(bars.close.to_numpy(), index=dates).dropna().sort_index()
        daily = daily[daily.index.weekday < 5].loc['2005-01-01':CUT]
        tail = fx.yahoo(sym)
        assert tail.index.equals(pd.bdate_range('2026-12-02', CUT))
        common = tail.index.intersection(daily.index)
        assert len(common) >= 4 and (daily[common] / tail[common] - 1).abs().max() < .005
        temp = pd.concat([daily.loc[:'2026-12-01'], tail])
        if sym.startswith('USD'):
            temp = 1 / temp
        seq = pd.concat([early.home_value, temp])
        fx.check_prices(seq)
        assert seq.index[-1] == CUT
        marks[bank] = seq
    return marks, lags


def public_positions():
    tff.CACHE.mkdir(exist_ok=True)
    # Reuse the common D04 cache when present. C12 verifies selected row hashes.
    for name in ['back.zip'] + [f'tff{year}.zip' for year in range(2010, 2027)]:
        original = ROOT / 'work' / 'public_us' / name
        if original.is_file() and not (tff.CACHE / name).exists():
            (tff.CACHE / name).write_bytes(original.read_bytes())
    panel = tff.archives(False)
    return tff.history(panel, tff.publication_dates(panel, False, False))


def survey():
    # The original RSS items put the BoE pricing headline four minutes after the vote.
    base = ('https://raw.githubusercontent.com/bruce851117/mh-archive-pipeline/'
            'a9054695563b509da7f9989c20b2b9d936f43d61/data/archive/2026/12/2026-12-')
    data = json.loads(get('poll10.json', base + '10.json',
                          '22af5e7e0e5cee83bd97c01ba254a44a7bddb027dc5e0cbb169d56af7068ac0e').read_bytes())
    tape = json.loads(get('tape17.json', base + '17.json',
                          'e41df8eae476bc46442996efa897595bc879eeccc6ff96acb98a754acf6f2fda').read_bytes())
    assert all(i['source'] == 'FinancialJuice' for i in (data[35], data[37], tape[220]))
    assert '30 of 56 economists' in data[35]['headline'] and 'hold Bank Rate' in data[35]['headline']
    assert '8 of 15, expect 25bps BoE rate rise' in data[37]['headline']
    assert all(data[i]['taipei_date'] == '2026-12-10' for i in (35, 37))
    assert 'hike in February, price 21bps' in tape[220]['headline']
    assert pd.Timestamp(tape[220]['published_at']) == pd.Timestamp('2026-12-17 12:04:54Z')


def pricing():
    survey()
    rates.acquire(False)
    data = rates.panels()  # C12 re-checks cleaned source hashes through 16 Dec.
    events = C12 / 'events.csv'
    states = C12 / 'code' / 'setup_states.csv'
    assert sha256(events.read_bytes()).hexdigest() == 'e4128f284ed649645a152efec37f0ef01a1785fff3c2627828471bebca8752cb'
    assert sha256(states.read_bytes()).hexdigest() == '7049551465d423a4f185c3b4d2043f74673c54345df36a6923f8f3f380a24082'
    names = ['id', 'kind', 'bank', 'date', 'release_utc', 'pre_date', 'priced_bp', 'price_method']
    old = pd.read_csv(events, usecols=names + ['delivered_bp'])
    old = old[old.kind == 'decision']
    new = pd.read_csv(states, usecols=names)
    new = new[new.date == CUT.date().isoformat()].copy()
    assert set(new.bank) == {'BoE', 'ECB'}
    new['kind'] = 'decision'
    # Distinguish the 17 Dec ECB decision from the later effective date.
    ecb = get('ecb_latest_b.csv', 'https://data-api.ecb.europa.eu/service/data/'
              'FM/B.U2.EUR.4F.KR.DFR.LEV?startPeriod=2026-09-01&format=csvdata')
    dfr = pd.read_csv(ecb, index_col='TIME_PERIOD').OBS_VALUE
    step = round(100 * (dfr['2026-12-23'] - dfr['2026-09-16']), 6)
    assert step == 25
    minutes = get('boe_dec.html', 'https://www.bankofengland.co.uk/'
                  'monetary-policy-summary-and-minutes/2026/december-2026').read_text()
    assert '5-4 to maintain Bank Rate at 4%' in minutes
    assert 'a further increase as soon as February is possible' in minutes
    assert 'median expectations had been for Bank Rate to be raised by 25 basis points' in minutes
    new['delivered_bp'] = new.bank.map({'ECB': step, 'BoE': 0})
    panel = pd.concat([old, new], ignore_index=True)
    panel[['date', 'pre_date']] = panel[['date', 'pre_date']].apply(pd.to_datetime)
    model = rates.build(data, panel[['id', 'kind', 'bank', 'date', 'pre_date']])
    assert np.allclose(model.priced_bp, panel.priced_bp, atol=1e-7, rtol=0)
    assert model.price_method.equals(panel.price_method)
    cols = ['id', 'bank', 'date', 'pre_date', 'release_utc', 'delivered_bp']
    inventory = panel[cols].merge(model, on='id', validate='1:1')
    return inventory, data


GILT_SNAPSHOT = ('https://raw.githubusercontent.com/AdityaGupta-08/bermuda-market-intel/'
                 '5b8ee9d4c27afce041b5c90c65a3a8301354f835/data/gilt.json')


def gilt_snapshot():
    """This 2y is an indicative cross-check, separate from the official fitted zero."""
    raw = get('gilt-snapshot.json', GILT_SNAPSHOT,
              'ab03337d979a33499e443b9eb2909fb671101fa91dfa5d11bd89aec14c1036fb')
    q = json.loads(raw.read_bytes())
    assert (q['prior_date'], q['date']) == ('2026-12-16', '2026-12-17')
    assert all('2Y' not in q[label] for label in ('held', 'cached', 'interpolated'))
    j = q['tenors'].index('2Y')
    pair = q['prior_yields'][j], q['yields'][j]
    assert pair == (4.66, 4.72)
    return round(100 * (pair[1] - pair[0]), 4)


def gilt_basket():
    """Provisional two-year cash check, never spliced into the BoE fitted-zero history."""
    url = ('https://raw.githubusercontent.com/jackroyd7/gilt-monitor/'
           'd4e9284224399a90b10b0fad9b7b4fbce4e9bfc4/data/')
    status = json.loads(get('gilt-status.json', url + 'status.json').read_bytes())['sources']
    assert '2026-12-17 17:00' in status['gilt_history']['message']
    hist = json.loads(get('gilt-history.json', url + 'gilt-history.json').read_bytes())
    dmo = json.loads(get('gilts.json', url + 'gilts.json').read_bytes())
    assert dmo['asOf'] == '2026-12-17'
    moves = {}
    for row in dmo['gilts']:
        if row['type'] != 'conventional' or not '2028-06-17' <= row['maturity'] <= '2029-06-17':
            continue
        isin = row['isin']
        details = hist['gilts'][isin]
        assert details['type'] == 'conventional' and row['maturity'] == details['maturity']
        # Check the close-to-close yield change against fixed semi-annual cashflows.
        errors = []
        for date in ('2026-12-16', '2026-12-17'):
            price, y = hist['rows'][date][isin]
            settle = pd.Timestamp(date) + pd.offsets.BDay()
            dates = [pd.Timestamp(row['maturity'])]
            while dates[-1] > settle:
                dates.append(dates[-1] - pd.DateOffset(months=6))
            dates.reverse()
            to_next = (dates[1] - settle) / (dates[1] - dates[0])
            coupon = row['coupon'] / 2
            cash = np.full(len(dates) - 1, coupon)
            cash[-1] += 100
            pv = (cash * (1 + y / 200) ** -(np.arange(len(cash)) + to_next)).sum()
            errors.append(pv - (1 - to_next) * coupon - price)
        assert abs(errors[1] - errors[0]) < .001
        moves[details['ticker']] = 100 * (hist['rows']['2026-12-17'][isin][1]
                                          - hist['rows']['2026-12-16'][isin][1])
    assert set(moves) == {'TR28', 'TG28', 'TG29', 'T29K'}
    return pd.Series(moves)


def public_votes(screen):
    """(hold, tighter, easier), including QE dissent in Japan. No imputed unanimity."""
    xlsx = get('boe_mpcvotes.xlsx', 'https://www.bankofengland.co.uk/-/media/boe/files/'
               'monetary-policy-summary-and-minutes/mpcvoting.xlsx')
    book = openpyxl.load_workbook(xlsx, read_only=True, data_only=True)
    sh = book['Bank Rate Decisions']
    selected = {r.date for r in screen.itertuples() if r.bank == 'BoE'}
    votes = {}
    for row in sh.iter_rows(min_row=12, max_col=80, values_only=True):
        if row[1] not in selected:
            continue
        levels = np.array([v for v in row[3:] if isinstance(v, (int, float))])
        bp = np.round(10000 * (levels - row[2]))
        votes['BoE', pd.Timestamp(row[1])] = (sum(bp == 0), sum(bp > 0), sum(bp < 0))
    book.close()
    assert len(selected) == len(votes) and votes['BoE', CUT] == (5, 4, 0)
    fed = get('fed_2601.html', 'https://www.federalreserve.gov/newsevents/pressreleases/'
              'monetary20260128a.htm').read_text()
    yes, no = re.search(r'Voting for the monetary policy action were (.*?)\. Voting against this '
                        r'action were (.*?), who preferred to lower', fed, re.S).groups()
    votes['Fed', pd.Timestamp('2026-01-28')] = (1 + yes.count(';'), 0, len(no.split(' and ')))
    assert votes['Fed', pd.Timestamp('2026-01-28')] == (10, 0, 2)
    base = ('https://raw.githubusercontent.com/gtfintechlab/WorldCentralBanks/'
            '70a90d3c004a8fdb6d74df9e88455a42c0654022/raw_data/bank_of_japan/')
    index = json.loads(get('boj.json', base + 'bank_of_japan_metadata.json').read_bytes())
    for date in screen.loc[screen.bank == 'BoJ', 'date']:
        year = str(date.year)
        entry, = [r for r in index[year] if r['end_date'] == date.strftime('%d-%m-%Y')]
        name = entry['original_document_name']
        ext = Path(name).suffix
        doc = get(str(date.date()) + ext, base + year + '/' + name)
        if ext == '.pdf':
            raw = subprocess.check_output(['pdftotext', '-layout', str(doc), '-']).decode()
            yes, no = re.findall(r'Voting for the action: (.*?)Voting against the action: ([^\n]*)',
                                 raw, re.S)[-1]
        else:
            raw = doc.read_text()
            yes, no = re.findall(r'Votes for the proposal: (.*?)\nVote against the proposal: ([^\n]*)',
                                 raw)[0]
        dissent = int('Mizuno' in no)
        ease = int('Nakahara' in no)
        assert dissent + ease == len(re.findall(r'M[rs]\.', no))
        assert not dissent or '0.75 percent' in raw
        assert not ease or 'quantitative easing' in raw
        votes['BoJ', date] = (len(re.findall(r'M[rs]\.', yes)), dissent, ease)
    nz = get('stmt-10.jsonl', 'https://raw.githubusercontent.com/alloutaaron/central-bank-monitor/'
             'b18b44476f91caef714e432f51b5531d09b5977b/data/statements/2026-10.jsonl')
    wire, = [rec for rec in map(json.loads, nz.read_text().splitlines())
             if rec['id'] == 'tg-firstsquaw-188053']
    assert wire['ts'] == '2026-10-28T09:12+08:00' and wire['source'] == 'First Squawk'
    assert 'FOUR POLICYMAKERS' in wire['raw'] and 'SUPPORTED LEAVING THE OCR UNCHANGED' in wire['raw']
    assert 'PAUL CONWAY, HAYLEY GOURLEY AND KAREN SILK BACKED A HIKE' in wire['raw']
    votes['RBNZ', pd.Timestamp('2026-10-28')] = (4, 3, 0)
    assert all(7 <= sum(v) <= 12 and v[0] > v[1] + v[2] for v in votes.values())
    return votes


def vote_reference(bank, day):
    if bank == 'BoE':
        key = 'boe_mpcvotes.xlsx'
    elif bank == 'Fed':
        key = 'fed_2601.html'
    elif bank == 'RBNZ' and day == pd.Timestamp('2026-10-28'):
        key = 'stmt-10.jsonl'
    elif bank == 'BoJ':
        key = str(day.date()) + ('.txt' if day.year == 2000 else '.pdf')
    else:
        return ''
    return json.loads((WORK / 'probe' / (key + '.meta')).read_text())['url']
