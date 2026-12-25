"""Rebuild only the public D07 panels needed for D07b, outside this checkout.

Run from research/d07b in a full clone. See README for D07_WORK.
No scan output or cached observation is used as a price input.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import importlib
from io import BytesIO
import os
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlsplit

import numpy as np
import pandas as pd

BASE = '59425d4720aa91c9181aea97653483c23a5b48f5'
BRIEF = 'astra_tasks/D07b_confirm_2026-12-21.md'
TASK_HASH = '9d07e79f286265c5e8ed5ea7f9fad69a53d8efe74d276f3210156e74a666f665'
FREEZE = 'f89fbb95081369caed3101b9466c378390c80861'
D07 = 'f580dbf56997dcdec98ad019a99623f5df4f688e'
C12 = 'ba4d863e9534369c48c5da76053eee7df9c95d18'
HISTORY = '129a27a53f0e26708a1ac8dec02e5ee4936073f6'
ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent.parent
PATH = 'research/d07/code/'
PROGRAMS = ('common', 'curves', 'markets', 'news', 'sources', 't02', 't02_sources',
            't03', 't05', 't05_inputs', 't06', 't11', 't12')
FX = ('EURUSD', 'GBPUSD', 'USDJPY')
CASH = ('DXY', 'WTI', 'Gold', 'KOSPI')
USE = {
    'h10.zip', 'h15.zip', 'tsy2026.csv', 'ukglc.zip', 'uknew.zip', 'ca2latest.csv',
    'eu2.csv', 'wt3401.csv', 'jgb.csv', 'jgbcur.csv', 'tips.csv', 'tips2026.csv',
    'kospi_long.csv', 'financial_lf121626.htm', 'back.zip', 'mmback.zip',
    *(k + '.json' for k in (*CASH, *FX, 'USDKRW')),
}
PREFIXES = ('tff20', 'mm20', 'other_lf', 'EURUSD_PS_', 'USDJPY_PS_',
            *(f'OANDA_{k}_' for k in FX))


def git(*argv):
    return subprocess.check_output(['git', *argv], cwd=REPO)


def blob(rev, path):
    return git('cat-file', 'blob', f'{rev}:{path}')


def d07(name):
    return blob(D07, PATH + name)


def verify():
    if sys.flags.optimize:
        raise RuntimeError('Enable Python assertions for the data and timing checks')
    if Path.cwd().resolve() != ROOT:
        raise RuntimeError('Run from research/d07b')
    for raw in (blob(BASE, BRIEF), (REPO / BRIEF).read_bytes()):
        if sha256(raw).hexdigest() != TASK_HASH:
            raise RuntimeError('Brief mismatch. Stop.')
    for name in ['rules.md', *(f'i{n:02}/rules.md' for n in range(1, 7))]:
        if blob(FREEZE, 'research/d07b/' + name) != (ROOT / name).read_bytes():
            raise RuntimeError(f'Rule changed since freeze: {name}')


def prepare():
    verify()
    work = Path(os.environ['D07_WORK']).resolve()
    if work.is_relative_to(REPO):
        raise ValueError('D07_WORK must be outside the repository')
    for rev in (D07, C12, HISTORY):
        if subprocess.run(['git', 'cat-file', '-e', rev + '^{commit}'],
                          stderr=subprocess.DEVNULL).returncode:
            subprocess.run(['git', 'fetch', '--no-tags', 'origin', rev], check=True)
    code = work / 'd07code'
    code.mkdir(parents=True, exist_ok=True)
    for prog in PROGRAMS:
        filename = prog + '.py'
        (code / filename).write_bytes(d07(filename))
    sys.path.insert(0, str(code))
    importlib.invalidate_caches()  # d07code may not exist at interpreter launch
    import sources
    assert sources.PINS['c12'] == C12 and sources.PINS['inputs'] == HISTORY
    assert sources.WORK == work
    sources.snapshots()
    return sources


def fetch(src):
    manifest = pd.read_csv(BytesIO(d07('market_sources.csv'))).set_index('file', verify_integrity=True)
    jobs = defaultdict(list)
    for k, row in manifest.iterrows():
        if k in USE or k.startswith(PREFIXES):
            host = urlsplit(row.url).hostname
            jobs[host].append((k, row.url, row.sha256 if host == 'raw.githubusercontent.com' else None))
    assert USE <= set(manifest.index)
    # D07 checks the public host and rejects redirects. Serialize each host's queue.
    with ThreadPoolExecutor(max_workers=6) as pool:
        receipts = [r for group in pool.map(src.group, jobs.values()) for r in group]
    actual = pd.DataFrame(receipts).set_index('file', verify_integrity=True).sort_index()
    actual['same_payload_as_d07'] = actual.sha256 == manifest.sha256.reindex(actual.index)
    actual.to_csv(src.WORK / 'market_sources.csv')
    return actual


def build(src):
    import curves
    import markets
    ref = pd.concat([pd.read_csv(BytesIO(d07(file))) for file in
                     ('reference_coverage.csv', 'market_coverage.csv')]).set_index('asset', verify_integrity=True)
    built = []

    def save(k, x):
        assert x.index.is_unique and x.index.is_monotonic_increasing
        assert x.index.max() <= src.END and x.index.equals(x.index.normalize()) and np.isfinite(x).all()
        raw = x.rename_axis('date').rename('value').to_csv(float_format='%.12g').encode()
        digest = sha256(raw).hexdigest()
        if digest != ref.at[k, 'sha256']:
            raise ValueError(f'{k} diverges from the normalized D07 archive: {digest}')
        (src.OUTPUT / f'{k}.csv').write_bytes(raw)
        built.append(k)
        print(f'{k:<8} {len(x):5d} prices, through {x.index[-1].date()}, D07 hash OK', flush=True)

    for k, x in markets.cmt():
        save(k, x)
    for k in CASH:
        x = markets.yahoo(k)
        if k == 'KOSPI':
            data = pd.read_csv(src.CACHE / 'kospi_long.csv', index_col='date', parse_dates=['date'])
            ref_px = data.kospi.sort_index().loc['1999':src.END]
            gap = ((ref_px / x - 1) * 10000).abs().dropna()
            assert len(gap) > 6800 and (gap < .1).mean() > .998 and gap.loc['2022':].max() < .01
            x = ref_px
        save(k, x)
    save('USDKRW', pd.concat([markets.h10('KO').loc[:'2026-11-30'],
                              markets.yahoo('USDKRW').loc['2026-12-01':]]))
    clocks = []
    for k in FX:
        save(k, markets.fx_price(k, clocks)[0])
    c12 = curves.c12
    save('UK2Y', c12.cleaned(c12.uk_curve('GLC Nominal', ['ukglc.zip', 'uknew.zip'], {4: 2})[4]))
    # The MoF posted Friday after D07. Keep it as a separate state update.
    jp = curves.jp()
    save('JP2Y', jp.loc[:ref.at['JP2Y', 'end']])
    updated = jp[jp.index > pd.Timestamp(ref.at['JP2Y', 'end'])]
    updated.rename_axis('date').rename('JP2Y_pct').to_csv(src.OUTPUT / 'jp_update.csv')
    eu = pd.read_csv(src.CACHE / 'eu2.csv', index_col='TIME_PERIOD', parse_dates=['TIME_PERIOD'])
    de = pd.read_csv(src.CACHE / 'wt3401.csv', skiprows=5, header=None, na_values='.',
                     index_col=0, parse_dates=[0])
    save('EU2Y', pd.concat([c12.cleaned(de[1]).loc[:'2004'], c12.cleaned(eu.OBS_VALUE).loc['2005':]]))
    ca = pd.read_csv(src.CACHE / 'ca2latest.csv', parse_dates=['Date'], index_col='Date')
    assert ca.Source.tail(10).str.contains('BD.CDN.2YR', regex=False).all()
    save('CA2Y', c12.cleaned(ca.Value))
    save('US10R', curves.real_yield()[0])
    markets.positions()
    key = sha256((src.OUTPUT / 'positions.csv').read_bytes()).hexdigest()
    assert key == d07('positions.sha256').decode().split()[0]
    print('Publication-gated CFTC panel, D07 hash OK')
    report = ref.loc[built, ['source', 'start', 'end', 'n', 'last', 'stale_days', 'sha256']]
    report.to_csv(src.WORK / 'reconstructed.csv', float_format='%.12g')
    return report


if __name__ == '__main__':
    sources = prepare()
    receipts = fetch(sources)
    panels = build(sources)
    log = ROOT / 'code' / 'market_sources.csv'
    normalized = ROOT / 'code' / 'panels.csv'
    if log.exists():
        # Preserve original retrieval times. A moving endpoint can change metadata.
        prior = pd.read_csv(log).set_index('file', verify_integrity=True)
        assert prior.url.equals(receipts.url)
        changed = list(prior.index[prior.sha256.ne(receipts.sha256)])
        if changed:
            print('New payloads with identical normalized panels:', ', '.join(changed))
    else:
        receipts.to_csv(log)
    comparison = panels.to_csv(float_format='%.12g')
    if normalized.exists():
        assert comparison == normalized.read_text()
    else:
        normalized.write_text(comparison)
