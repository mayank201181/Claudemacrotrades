import pytest

from hybrid.ny_fx import Bar
from scripts.ny17_parity import check_symbol


def test_midweek_replay_and_native_parity(tmp_path):
    native = tmp_path / 'EURUSD.csv'
    native.write_text('date,open,high,low,close\n2026-12-01,1,3,1,2\n')
    bars = {'2026-12-01': Bar(1., 3., 1., 2., 'ny17-dukascopy'),
            '2026-12-02': Bar(None, None, None, 4., 'h10-noon')}
    row = check_symbol('EURUSD', bars, native, '2026-12-02')
    assert (row['replay_last'], row['native_rows_matched']) == ('2026-12-01', 1)
    bars['2026-12-01'] = Bar(1., 3., 1., 2.1, 'ny17-dukascopy')
    with pytest.raises(ValueError, match='differs from Technicals'):
        check_symbol('EURUSD', bars, native, '2026-12-02')


def test_unreleased_noon_fix_excluded_from_midweek_replay():
    noon = Bar(None, None, None, 1., 'h10-noon')
    row = check_symbol('EURUSD', dict.fromkeys(('2026-11-27', '2026-12-01'), noon), None, '2026-12-01')
    assert row['replay_last'] == '2026-11-27'
    with pytest.raises(ValueError, match='invalid session date'):
        check_symbol('EURUSD', {'2026-12-05': noon}, None, '2026-12-05')


def test_ledger_listed_session_exempt_only_when_ledger_names_it(tmp_path):
    import json
    from scripts.ny17_parity import ledger_days
    native = tmp_path / 'USDCNH.csv'
    # A plausible-looking daily aggregate that the reader nonetheless replaced.
    native.write_text('date,open,high,low,close\n2026-12-01,7.1,7.2,7.0,7.15\n')
    bars = {'2026-12-01': Bar(7.1, 7.2, 7.0, 7.12, 'ny17-dukascopy')}
    with pytest.raises(ValueError, match='differs from Technicals'):
        check_symbol('USDCNH', bars, native, '2026-12-01')
    book = tmp_path / 'duka_quarantine'
    book.mkdir()
    (book / 'USDCNH.json').write_text(json.dumps([dict(id='USDCNH', date='2026-12-01', reason='level',
                                                       source='chart', action='verified_bi5')]))
    listed = ledger_days('USDCNH', tmp_path, tmp_path / 'absent')
    assert listed == {'2026-12-01'}
    row = check_symbol('USDCNH', bars, native, '2026-12-01', listed)
    assert (row['native_quarantined'], row['native_rows_matched']) == (1, 0)
    (book / 'USDCNH.json').write_text(json.dumps([dict(id='EURUSD', date='2026-12-01', reason='level',
                                                       source='chart', action='verified_bi5')]))
    with pytest.raises(ValueError, match='invalid private quarantine ledger'):
        ledger_days('USDCNH', tmp_path)
