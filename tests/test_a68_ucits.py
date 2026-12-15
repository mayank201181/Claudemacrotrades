"""Synthetic snapshots. No source values in fixtures."""
import csv
from pathlib import Path

import pytest

from flows import ucits


def test_polling_only_for_verified_pilots():
    with Path(ucits.__file__).with_name('prospective.csv').open() as fp:
        funds = list(csv.DictReader(fp))
    assert {r['code'] for r in funds if ucits.eligible(r)} == {'SPY5', 'SPYL'}
    for r in funds:
        for bad in (dict(r, enabled='no'), dict(r, url='https://example.org')):
            with pytest.raises(PermissionError):
                ucits.capture(bad, lambda _: pytest.fail('attempted blocked download'))
        if r['issuer'] != 'ssga':
            assert not ucits.eligible(dict(r, enabled='yes'))


def test_offline_pair_requires_common_date_class_and_denomination():
    fund = dict(issuer='ishares', id='EXAMPLE', currency='USD')
    example = b"""
    <span data-id="keyFundFacts-isin-data">EXAMPLE</span>
    <span data-id="fundHeader-navAmount-asOf">NAV as of 03/Jun/2025</span>
    <span data-id="fundHeader-navAmount-data">USD 10.25</span>
    <div data-id="keyFundFacts-sharesOutstanding-asOf">as of 03/Jun/2025</div>
    <span data-id="keyFundFacts-sharesOutstanding-data">1,000</span>
    """
    q = ucits.parse(example, fund)
    assert q.iloc[0].tolist() == [10.25, 1000, 10250]
    for a, b in [(b'03/Jun', b'02/Jun'), (b'EXAMPLE', b'OTHER'),
                 (b'USD', b'GBP'), (b'1,000', b'1,00')]:
        with pytest.raises(ValueError):
            ucits.parse(example.replace(a, b, 1), fund)
