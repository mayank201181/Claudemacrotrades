"""The stand-alone desk pack and embedded section 2g agree on Singapore receipts."""
from datetime import date
from types import SimpleNamespace

import pytest

from scripts.bundle import bundle
from scripts.deskpack import deskpack


TODAY = date(2026, 12, 19)
ROW = dict(c='Singapore', i='government_operating_revenue_yoy', d='2026-10-31',
           v=-20., u='% y/y', chg=-30., st='ok', f='monthly', age=49, pct=1)


def test_one_dated_revenue_comparison_in_each_reader(monkeypatch):
    doc = dict(fetch_utc='2026-12-18T23:12:00Z', rows=[ROW, dict(ROW, i='monthly_fiscal', v=80., u='SGD millions')],
               cal=[dict(c='Singapore', k='data', d=str(TODAY), i=['monthly_fiscal'],
                         ev='Central government operations', per='Nov/26')])
    monkeypatch.setattr(deskpack, 'get', lambda *a, **kw: doc)
    lines = []
    deskpack.countries(TODAY, lines, [])
    expected = 'Singapore government operating revenue · 2026-10-31 · -20.00% y/y · -30.00 pp over 3m · 10y pct 1'
    assert lines.count(expected) == 1
    assert 'monthly_fiscal' not in str(lines) and '80.00' not in str(lines)
    assert 'Central government operations' in str(lines)
    module = SimpleNamespace(main=lambda: print('\n'.join(lines)))
    monkeypatch.setattr(bundle, '_deskpack_module', lambda: module)
    assert bundle.deskpack().count(expected) == 1


@pytest.mark.parametrize('changes,age', [
    (dict(st='retained'), 0), (dict(d='2026-09-30'), 1), (dict(lag='newer period due'), 0),
    ({}, 2), ({}, None), (dict(d='2027-01-31'), 0), (dict(u='SGD millions'), 0), (dict(v=None), 0)
])
def test_no_stale_or_mislabeled_growth(changes, age):
    line = deskpack.sg_revenue(TODAY, dict(ROW, **changes), age)
    assert 'STALE' in line or 'unavailable' in line
    assert '-20.00' not in line and '-30.00' not in line
