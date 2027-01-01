"""India's last rate change, confirmed by the Reserve Bank, must not read as a failed line. Generated values, no network."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'countries'), str(ROOT / 'countries' / 'mod')]
import fetch_all as feeds


def change(held, splice_date='2026-12-04'):
    out = {'India/policy_rate': dict(state='ok', splice_date=splice_date, source_url='u', last_success_utc='t',
                                     publisher={'used': True}),
           'India/last_rate_change': dict(state='retained', value=held, observation_date=held, error='went backwards')}
    pts = {('India', 'policy_rate'): [('2026-10-19', 5.0), ('2026-12-04', 6.0), ('2027-01-01', 6.0)]}
    feeds.follow_rate_changes(out, pts, '2027-01-01')
    return out['India/last_rate_change']


def test_confirmed_change_clears_the_error():
    line = change('2026-12-04')
    assert (line['state'], line['value'], line['last_success_utc']) == ('ok', '2026-12-04', 't')
    assert 'error' not in line


def test_newer_or_unconfirmed_change_is_left_alone():
    assert change('2026-12-20')['state'] == 'retained'
    assert change('2026-12-04', splice_date='2026-12-20')['state'] == 'retained'
