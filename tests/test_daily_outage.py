"""Two daily publications, with a total source outage and a lost private cache."""
import json

import numpy as np
import pandas as pd

from hybrid import collect, daily, scanner, fx_sources
from hybrid.audit_output import audit_output
from hybrid.cache import refresh_one


def read(path):
    return json.loads(path.read_text())


def refuse(*_):
    raise TimeoutError('fixture vendor temporarily unavailable')


def test_stale_publication_after_total_outage(tmp_path, monkeypatch):
    assets = { 'AUDUSD': {'name':'AUD/USD','asset_class':'fx'},
               'USDCNH': {'name':'USD/CNH','asset_class':'fx'},
               'SPX': {'name':'S&P 500','asset_class':'equities'} }
    monkeypatch.setattr(collect, 'inventory', lambda: assets)
    start_date, outage_date = '2026-11-30', '2026-12-01'
    dates = list(pd.bdate_range(end=start_date, periods=1000).strftime('%Y-%m-%d'))
    rng = np.random.default_rng(20261202)
    observations = {}
    for symbol in assets:
        levels = np.exp(np.cumsum(rng.normal(0, 0.009, len(dates))))
        # Mark the final pattern as unusual so its subsequent exclusion is observable.
        levels[-1] *= 2 if symbol == 'SPX' else 0.6
        observations[symbol] = dict(zip(dates, levels.tolist()))

    def feed(group):
        def collect_group(cache, as_of):
            for symbol in group:
                info = dict(provider='synthetic fixture', fixing='17:00', expected_lag_days=2, **assets[symbol])
                if info['asset_class'] == 'fx':
                    info['fx_history'] = fx_sources.FX_HISTORY
                    info['fx_coverage'] = dict(rows=len(dates), ny17_rows=len(dates), h10_rows=0,
                                               ny17_pct=100, source_counts={'ny17-dukascopy':len(dates)},
                                               latest_source='ny17-dukascopy', first_date=dates[0], last_date=dates[-1],
                                               h10_ranges=[])
                refresh_one(cache, symbol, as_of, lambda a,b: observations[symbol], info)
        return collect_group

    monkeypatch.setattr(collect.fx_sources, 'fetch_fx', feed(['AUDUSD','USDCNH']))
    monkeypatch.setattr(collect.market_sources, 'fetch_markets', feed(['SPX']))
    old, carried = tmp_path/'old', tmp_path/'carried'
    daily.run(tmp_path/'cache-first', None, old, start_date, workers=1, fetch_budget=30)
    old_index = read(old/'hybrid.json')
    assert old_index['unusual_now']
    assert len(old_index['universe']) == len(assets)
    assert all(r['last_date']==start_date and not r['stale'] for r in old_index['universe'])

    # Refuse both public adapter families at their actual orchestration boundary.
    monkeypatch.setattr(collect.market_sources, 'fetch_markets', refuse)
    monkeypatch.setattr(collect.fx_sources, 'fetch_fx', refuse)
    lost = tmp_path/'empty-cache'
    assert not lost.exists()
    daily.run(lost, old, carried, outage_date, workers=1, fetch_budget=30)
    assert audit_output(carried)['anchor_files']==2*len(assets)
    assert not list(lost.glob('series/*.csv'))
    carried_index = read(carried/'hybrid.json')
    assert carried_index['as_of']==outage_date and carried_index['build_id']!=old_index['build_id']
    assert carried_index['unusual_now']==[]
    assert all(r['stale'] and r['status']=='previous_stats' and r['last_date']==start_date for r in carried_index['universe'])
    assert all(r['error']=='timeout' for r in carried_index['universe'])
    for shard_path in sorted((old/'anchors').glob('*.json')):
        old_header,old_stats=scanner.load_shard(shard_path)
        new_header,new_stats=scanner.load_shard(carried/'anchors'/shard_path.name)
        assert old_stats and new_stats==old_stats
        assert new_header['as_of']==outage_date and new_header['observation_date']==old_header['observation_date']
        assert all(m['statistics_as_of']==start_date and m['stale'] and m['status']=='carried_prior'
                   for m in new_header['candidate_status'])
    for old_file in sorted((old/'pairs').glob('*.json')):
        old_pair=read(old_file)
        pair=read(carried/'pairs'/old_file.name)
        assert pair['status']=='carried'
        for m in ['1','3']:
            before=old_pair['windows'][m]
            after=pair['windows'][m]
            assert after['stale'] and after['age_days']==before['age_days']+1
            for key in ('counts','counts_3y','n','n_3y','end','start','rarity_pct'):
                assert after[key]==before[key]
    assert carried_index['best_partners']
    assert all(r['stale'] and r['age_days']==1 and r['pair_end']==start_date
               for r in carried_index['best_partners'])
    assert all(r['stale'] for r in carried_index['patterns'])

    # A first run with the same outage has no previous values to carry.
    cold=tmp_path/'cold'
    daily.run(tmp_path/'cold-cache',None,cold,outage_date,workers=1,fetch_budget=30)
    cold_index=read(cold/'hybrid.json')
    assert all(r['last_date'] is None and r['stale'] for r in cold_index['universe'])
    assert not cold_index['best_partners'] and not cold_index['unusual_now']
    assert not scanner.load_shard(cold/'anchors/AUDUSD_down.json')[1]
    assert not read(cold/'pairs/AUDUSD__USDCNH.json')['windows']


def test_historical_run_rejects_later_previous_snapshot(tmp_path):
    import pytest
    previous = tmp_path / 'previous'
    previous.mkdir()
    (previous / 'hybrid.json').write_text('{"as_of":"2026-12-01"}')
    with pytest.raises(ValueError, match='later than'):
        daily.run(tmp_path/'private', previous, tmp_path/'public', '2026-11-30', 1, 30)
    assert not (tmp_path/'public').exists()
