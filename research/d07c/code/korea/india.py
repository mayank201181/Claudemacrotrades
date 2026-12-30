"""NSDL daily history. Read a single public Git LFS object and verify its Git pointer."""
from __future__ import annotations

from hashlib import sha256
from urllib.parse import urlsplit

import numpy as np
import pandas as pd
import requests

from kgrid import write
from panels import RAW, raw_json

OWNER = 'minalGoel/alternative_data_pipeline'
COMMIT = '7bb515bd9ce68f5508c08113fb394150019318df'
URL = f'https://raw.githubusercontent.com/{OWNER}/{COMMIT}/nsdl_fpi/nsdl_fpi_investments.parquet'
BATCH = f'https://github.com/{OWNER}.git/info/lfs/objects/batch'
OID = '1474bec781c6223ad1be21df9d5d1edfb90323d69ccba4ec8bd09fd49f686266'
SIZE = 585025
PATH = RAW / 'nsdl.parquet'


def acquire():
    if not PATH.exists():
        RAW.mkdir(parents=True, exist_ok=True)
        p = requests.get(URL, timeout=45, allow_redirects=False)
        assert p.status_code == 200, p.status_code
        assert p.text.splitlines() == ['version https://git-lfs.github.com/spec/v1',
                                       'oid sha256:' + OID, 'size ' + str(SIZE)]
        # Git LFS basic download, no authentication or redirects. Never persist a signed URL.
        typ = 'application/vnd.git-lfs+json'
        body = {'operation': 'download', 'transfers': ['basic'], 'objects': [{'oid': OID, 'size': SIZE}]}
        b = requests.post(BATCH, headers={'Accept': typ, 'Content-Type': typ},
                          json=body, timeout=45, allow_redirects=False)
        assert b.status_code == 200, b.status_code
        obj = b.json()['objects'][0]
        assert obj['oid'] == OID and obj['size'] == SIZE
        url = obj['actions']['download']['href']
        link = urlsplit(url)
        assert link.scheme == 'https' and link.hostname in {
            'github-cloud.githubusercontent.com', 'github-cloud.s3.amazonaws.com', 'lfs.github.com'}
        r = requests.get(url, timeout=90, allow_redirects=False)
        assert r.status_code == 200, r.status_code
        assert len(r.content) == SIZE and sha256(r.content).hexdigest() == OID
        PATH.write_bytes(r.content)
    assert PATH.stat().st_size == SIZE and sha256(PATH.read_bytes()).hexdigest() == OID


def _route_data():
    acquire()
    x = pd.read_parquet(PATH)
    assert len(x) == 41702
    d = x.loc[x.asset_type.eq('Equity')].copy()
    d['date'] = pd.to_datetime(d.reporting_date)
    d['route'] = d.investment_route.astype('string').fillna('total')
    assert not d.duplicated(['date', 'route']).any()
    assert d.net_investment_cr.notna().all()
    assert (d.gross_purchases_cr - d.gross_sales_cr - d.net_investment_cr).abs().max() < .100001
    routes = d.pivot(index='date', columns='route', values='net_investment_cr').sort_index()
    assert len(routes) == 5628
    assert routes.total.notna().equals(pd.Series(routes.index < '2009-12-01', index=routes.index))
    split = routes.loc['2009-12-01':, ['Stock Exchange', 'Primary market & others', 'Sub-total']]
    assert len(split) == 3914 and split.notna().all().all()
    assert (split['Sub-total'] - split['Stock Exchange'] - split['Primary market & others']).abs().max() < .100001
    return routes


def nsdl_history():
    t = _route_data()
    equity = t.total.combine_first(t['Sub-total']).rename('equity_inr')
    assert equity.index.is_unique and equity.notna().all()
    p = pd.DataFrame.from_dict(raw_json('asiaflows_state.json')['raw']['nsdl'], orient='index')
    p.index = pd.to_datetime(p.index)
    recent = p.equity_inr.sort_index()
    common = equity.index.intersection(recent.index)
    assert len(common) == 520
    assert recent.loc[:equity.index.max()].index.equals(common)
    assert equity.loc[recent.index.min():].index.equals(common)
    np.testing.assert_array_equal(equity.loc[common], recent.loc[common])
    s = t.rename(columns={'Stock Exchange': 'secondary', 'Primary market & others': 'primary_other',
                          'Sub-total': 'subtotal', 'total': 'unsplit'})
    s = s.join(recent.rename('existing_total'), how='outer')
    s['older_total'] = equity
    s['difference'] = s.existing_total - s.older_total
    s['equity_inr'] = s.existing_total.combine_first(equity)
    s.index.name = 'date'
    write(s.reset_index(), 'india_reports.csv.gz')
    print('NSDL total equity 2003–2026. All 520 overlapping report dates agree.')
    return equity


def equity_secondary():
    return _route_data()['Stock Exchange'].dropna().rename('equity_inr')


if __name__ == '__main__':
    nsdl_history()
    equity_secondary()
