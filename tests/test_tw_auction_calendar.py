"""Taiwan's auction calendar: the ministry writes its quarterly title in the singular or in the plural."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'countries' / 'mod'))

import fd_auction  # noqa: E402

LIST = 'https://www.mof.gov.tw/eng/multiplehtml/x?categoryCode=NTA'


@pytest.mark.parametrize('title', [
    'The Announcement of Government Bond and Treasury Bill Issuance in the 4th Quarter of FY 2026',
    'The Announcement of Government Bonds and Treasury Bills Issuance in the 1st Quarter of FY 2027',
])
def test_the_quarterly_announcement_is_found(title):
    body = ('<a href="/eng/singlehtml/x?cntId=1">MOF Issues "T16001" Treasury Bills</a>'
            f'<a href="/eng/singlehtml/x?cntId=2">{title}</a>').encode()
    found = fd_auction.discover(body, {'params': {'mode': 'tw'}, 'url': LIST})
    assert found == 'https://www.mof.gov.tw/eng/singlehtml/x?cntId=2'


@pytest.mark.parametrize('year, first, second', [
    ('FY2027', 'January 6', 'March 17'), ('FY 2027', 'Jan 6 (Wed)', 'Mar 17 ( Wed )')])
def test_dates_are_read_in_both_layouts(year, first, second):
    body = (f'<h1>Issuance in the 1st Quarter of {year}</h1>'
            f'<table><tr><td>Auction Date</td><td>{first}</td><td>{second}</td></tr></table>').encode()
    assert fd_auction.events(body, 'tw') == ['2027-01-06', '2027-03-17']
