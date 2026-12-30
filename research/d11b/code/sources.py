"""Public input acquisition. Only .cache/ is populated, no tests are run here."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import datetime, timezone
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import time
from lxml import html
import re
from urllib.error import HTTPError
from urllib.parse import urlsplit, quote
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / '.cache'
D11 = 'e714cc712f58c83e74cc903ca9c9576e9a43185d'
C12 = 'ba4d863e9534369c48c5da76053eee7df9c95d18'
CARVER = '4420802541a561b8de1b95ef3b43ccc708b2e987'
TASK = 'astra_tasks/D11b_treasury_short_confirm_2026-12-25.md'
CHECKSUM = 'b092c90d7c7e8de64b3b0aafa7dca4c16232c4b3dc7c7da7861666d189370cc9'
END = '2026-12-24'
CODES = {'ZN':'043602', 'ZT':'042601', 'ZF':'044601', 'TN':'043607', 'ZB':'020601', 'UB':'020604'}
ALLOWED = {'www.cftc.gov', 'www.federalreserve.gov', 'home.treasury.gov',
           'raw.githubusercontent.com', 'query1.finance.yahoo.com'}


def git_file(rev, name):
    path = 'research/' + ('d11' if rev == D11 else 'c12') + '/code/' + name
    return subprocess.check_output(['git', 'cat-file', 'blob', f'{rev}:{path}'], cwd=ROOT)


def verify():
    if sha256((ROOT.parents[1]/TASK).read_bytes()).hexdigest() != CHECKSUM:
        raise RuntimeError('D11b task digest mismatch')


def jobs():
    # D11 sources.py / market_sources.csv receipts. Only the Treasury inputs.
    for ledger in ['market_sources.csv', 't05_sources.csv']:
        for row in csv.DictReader(io.StringIO(git_file(D11, ledger).decode())):
            name = row['file']
            if name.startswith(('tff20','financial_lf')) or name in {
                'back.zip', 'h15.zip', 'tsy2026.csv', 'TY.csv','ZN.json','ff.csv'
            }:
                yield name, row['url'], row['sha256'] if name in ['TY.csv','ff.csv'] else ''
    # A direction-only check on one otherwise unscored own-future window.
    yield 'TN.csv', ('https://raw.githubusercontent.com/pst-group/pysystemtrade/'
                     f'{CARVER}/data/futures/multiple_prices_csv/US10U.csv'), ''
    for sym in CODES:
        if sym != 'ZN':
            yield sym+'.json', ('https://query1.finance.yahoo.com/v8/finance/chart/' +
                               quote(sym+'=F')+'?period1=883612800&period2=1798156800&interval=1d'), ''

    yield 'stooq.csv', ('https://raw.githubusercontent.com/pranavrevuri/margin-event-study/'
                        '4bd45a35d08d91cd49c9a84b808c7644dbf67001/data/prices/stooq_ZN_continuous.csv'), ''
    for root in ['FV', 'TU']:
        yield root+'.csv', ('https://raw.githubusercontent.com/chenxu0602/TSMomentum/'
                            f'91145a77be50f85209f0c07e7493746cc921c4dd/SRF_Continuous/{root}.csv'), ''
    yield 'TYadj.csv', ('https://raw.githubusercontent.com/dzhusjr/continuous-futures/'
                        '1277040eb4d748afa2ad9547fbe8d278793a16ea/outputs/tables/continuous_series_TY.csv'), ''
    for sym in CODES:
        yield sym+'H27.json', ('https://query1.finance.yahoo.com/v8/finance/chart/'+sym+
                              'H27.CBT?period1=1777593600&period2=1798156800&interval=1d'), ''
    # Independent active contracts cover dates when the expiry-rolled quote
    # is on a different delivery. Daily bar timestamps are Globex opens.
    for name, path in [
        ('ZB_early', 'ZB1!/P1D/19981103_230000-20110125_230000'),
        ('ZB_active','ZB1!/P1D/20110126_230000-20240418_220000'),
        ('ZN_active','ZN1!/P1D/20110126_230000-20240418_220000'),
    ]:
        yield name+'.csv', ('https://raw.githubusercontent.com/No-Trade-No-Life/Yuan-Public-Data/'
                            'b7ff758fb8ad928fe9fa3b7ebc154df53ba9aa5a/OHLC/CBOT:'+path+'.csv'), ''
    yield 'UL.txt', ('https://raw.githubusercontent.com/sidohin-felix/MOEXRM/'
                     'f5eb7af9dd1bb095dca9153e75abbc98b7c88010/data/daily/world/commodities/ul.f.txt'), ''
    yield 'bls_calendar.csv', ('https://raw.githubusercontent.com/ReinCheng/ust-alpha/'
                              'cf22e493ded51c9f315c4082270bfbe776bbbcfb/configs/events/'
                              'us_bls_0830_2009_2026.csv'), ''
    yield from historic_jobs()


def historic_jobs():
    # A pre-TFF date is the actual public legacy CBOT report, never an early TFF release.
    rows = csv.DictReader(io.StringIO(git_file(D11, 't02_positions.csv').decode()))
    for row in rows:
        date = row['holdings']
        if '2009-06-01' <= date < '2010-07-20':
            code = datetime.fromisoformat(date).strftime('%m%d%y')
            yield f'cbt{code}.htm', ('https://www.cftc.gov/sites/default/files/files/dea/cotarchives/'
                                     f'{date[:4]}/futures/deacbtlf{code}.htm'), ''
    url = ('https://home.treasury.gov/policy-issues/financing-the-government/quarterly-refunding/'
           'quarterly-refunding-archives/official-remarks-on-quarterly-refunding-by-calendar-year')
    fetch(('qra.html', url, ''))
    page = html.fromstring((CACHE/'qra.html').read_bytes())
    paths = [a.get('href') for a in page.xpath('//main//a[@href]')
             if re.search('[1-4](st|nd|rd|th) Quarter', a.text_content())]
    for path in paths[paths.index('/news/press-releases/sb0678'):paths.index('/news/press-releases/tg09')+1]:
        assert path.startswith('/news/press-releases/')
        yield 'qra_'+path.split('/')[-1]+'.html','https://home.treasury.gov'+path,''


def fetch(job):
    name, url, pin = job
    assert Path(name).name == name and url.startswith('https://') and urlsplit(url).hostname in ALLOWED
    dest, meta = CACHE/name, CACHE/(name+'.meta')
    if not dest.exists():
        for retry in range(3):
            try:
                with urlopen(Request(url, headers={'User-Agent':'Mozilla/5.0 D11b-public-research'}), timeout=75) as r:
                    assert urlsplit(r.url).hostname in ALLOWED
                    data = r.read()
                break
            except HTTPError as e:
                if retry == 2 or e.code not in (429,502,503,504):
                    raise
                time.sleep(int(e.headers.get('Retry-After', 4+retry*6)))
        receipt = dict(file=name,url=url,sha256=sha256(data).hexdigest(),
                       fetched_utc=datetime.now(timezone.utc).isoformat(timespec='seconds'))
        meta.write_text(json.dumps(receipt))
        dest.write_bytes(data)
    receipt = json.loads(meta.read_text())
    assert url == receipt['url'] and receipt['sha256'] == sha256(dest.read_bytes()).hexdigest()
    assert not pin or pin == receipt['sha256'], name
    return receipt


def group(batch):
    for job in batch:
        cached = (CACHE/job[0]).exists()
        try:
            fetch(job)
        except Exception:
            print('Failed to read', job[0], flush=True)
            raise
        if not cached:
            time.sleep(2 if 'yahoo.com' in job[1] else .55)


def main():
    verify()
    CACHE.mkdir(exist_ok=True)
    groups = defaultdict(list)
    for j in jobs():
        groups[urlsplit(j[1]).hostname].append(j)
    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(group,groups.values()))
    print('Verified', sum(map(len,groups.values())), 'public inputs')


if __name__ == '__main__':
    main()
