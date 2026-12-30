"""Build pre-event states, then join observed responses on immutable event IDs."""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from fx import BANKS, END, H10, WINDOWS, Window, check_prices, noon_history, prices, previous, response, roll, state

EXTRA = {'CN': 'CNYUSD', 'ID': 'IDRUSD', 'IN': 'INRUSD', 'KR': 'KRWUSD', 'PH': 'PHPUSD', 'TH': 'THBUSD'}
WORK = Path('work')
DATE = '%Y-%m-%d'
CUT = END.strftime(DATE)


def save(table, dest):
    table.to_csv(dest, index=False, float_format='%.12g', date_format=DATE, lineterminator='\n')


def inventory():
    pending = pd.read_csv('code/upcoming.csv')
    pending['kind'] = 'setup'
    pending['id'] = 'setup_' + pending.bank + '_' + pending.date
    decisions = pd.concat([pd.read_csv(WORK / f'{name}.csv') for name in ('asia', 'west')], ignore_index=True)
    assert decisions.bank.isin(BANKS).all() and decisions.date.between('2000-01-01', CUT).all()
    assert not decisions.duplicated(['bank', 'date']).any()
    decisions['kind'] = 'decision'
    decisions['event'] = decisions.bank.map(pending.drop_duplicates('bank').set_index('bank').event)
    decisions['id'] = 'mp_' + decisions.bank + '_' + decisions.date
    releases = pd.read_csv(WORK / 'releases.csv')
    assert releases.kind.eq('release').all()
    x = pd.concat([decisions, releases, pending], ignore_index=True)
    assert x.id.is_unique and x.loc[x.kind != 'setup', 'release_utc'].notna().all()
    return x.sort_values(['date', 'release_utc', 'event']).reset_index(drop=True)


def load_panels():
    px = prices()
    original = {k: v.index.min() for k, v in px.items()}
    # Verified early quotes only. Never overwrite a D03 close.
    early = WORK / 'early.csv'
    for k, g in pd.read_csv(early, parse_dates=['date']).groupby('bank'):
        s = g.set_index('date').home_value.sort_index()
        assert not len(s.index.intersection(px[k].index)) and (s.index.weekday < 5).all()
        px[k] = pd.concat([s, px[k]]).sort_index()
        check_prices(px[k])
    native = pd.read_csv(WORK / 'releases/native.csv')
    for k in EXTRA:
        df = native[native.bank == k]
        s = pd.Series(df.value.to_numpy(), index=pd.to_datetime(df.obs_utc.str[:10]))
        check_prices(s)
        px[k] = s
    return px, original


def fx_features(events, px, first):
    """Join only to the backward-looking panel, without looking up any day-0 value."""
    curves = {bank: state(x) for bank, x in px.items()}
    early = pd.read_csv(WORK / 'early.csv').set_index(['bank', 'date']).mark_note.to_dict()
    outputs = []
    for r in events.itertuples(index=False):
        k = r.bank
        is_setup = r.kind == 'setup'
        window = Window(END, pd.NaT, False) if is_setup else roll(r.release_utc)
        cutoff = window.pre
        if k in EXTRA:
            # Native C03 clock is distinct from the common NY cutoff.
            obs = previous(px[k], pd.Timestamp(r.c03_pre_utc[:10])) if pd.notna(r.c03_pre_utc) else None
            mark = 'ECB 14:15 Frankfurt' if k in ('ID', 'PH') else 'H.10 noon NY'
            if obs is not None:
                assert obs <= cutoff
        else:
            obs = previous(px[k], cutoff)
            if obs is None:
                mark = 'NY close unavailable'
            else:
                cutoff = obs
                if k == 'Fed':
                    mark = 'DXY daily proxy'
                elif obs < first[k] or (k, obs.strftime(DATE)) in early:
                    mark = 'Early minute 17 NY'
                elif obs.year < 2005:
                    mark = 'D03 single print 17 NY proxy'
                elif obs >= pd.Timestamp('2026-12-02'):
                    mark = 'Hourly 17 NY'
                else:
                    mark = 'D03 daily 17 NY'
        rec = dict(id=r.id, pre_date=cutoff.strftime(DATE), fx_mark=mark,
                   fx_asset=EXTRA.get(k, {'BoJ': 'JPYUSD', 'BoC': 'CADUSD'}.get(k, BANKS.get(k))),
                   roll_tie=int(window.tie), ny_day0=window.day0.strftime(DATE) if not is_setup else None)
        if obs is not None:
            rec.update(curves[k].loc[obs].to_dict())
            rec['fx_pre_date'] = obs.strftime(DATE)
            rec['fx_early_note'] = early.get((k, rec['fx_pre_date']))
            if pd.notna(rec['fx_5d_start']):
                rec['fx_5d_elapsed'] = (obs - pd.Timestamp(rec['fx_5d_start'])).days
        usd = previous(px['Fed'], cutoff)
        if usd is not None:
            dxy = curves['Fed'].loc[usd]
            rec.update(dxy_date=usd.strftime(DATE), dxy_start=dxy.fx_5d_start,
                       dxy_5d_pct=dxy.fx_5d_pct, dxy_pre=dxy.fx_pre)
        outputs.append(rec)
    return pd.DataFrame(outputs)


def prepare():
    events = inventory()
    px, first = load_panels()
    features = fx_features(events, px, first)
    requests = events[['id', 'bank', 'date', 'kind']].merge(
        features[['id', 'pre_date']], on='id', validate='1:1')
    save(requests[['id', 'bank', 'date', 'pre_date', 'kind']], WORK / 'requests.csv')
    save(features, WORK / 'features.csv')
    print(requests.groupby(['kind', 'bank']).size().unstack(fill_value=0))


def outcomes(events, px):
    noon = {k: noon_history(k) for k in H10}
    early = pd.read_csv(WORK / 'early.csv').set_index(['bank', 'date']).mark_note.to_dict()
    rows = []
    for r in events.itertuples(index=False):
        if r.kind == 'setup':
            continue
        rec = dict(id=r.id)
        if r.bank in EXTRA:
            for h in WINDOWS:
                log_move = getattr(r, f'c03_fx_{h}_log_pct')
                if pd.notna(log_move):
                    rec[f'fx_{h}_pct'] = 100 * np.expm1(log_move / 100)
                    rec[f'fx_{h}_date'] = getattr(r, f'c03_fx_{h}_utc')[:10]
        else:
            result = response(px[r.bank], roll(r.release_utc))
            if result:
                assert result.pop('fx_pre_date') == r.fx_pre_date
                rec.update(result)
                for h in WINDOWS:
                    endpoint = result.get(f'fx_{h}_date')
                    if (r.bank, endpoint) in early:
                        rec[f'fx_{h}_early_note'] = early[r.bank, endpoint]
                if 'fx_1_date' in result:
                    rec['fx_next_elapsed'] = (pd.Timestamp(result['fx_1_date']) -
                                              pd.Timestamp(result['fx_0_date'])).days
            elif r.bank in noon and r.kind == 'decision' and r.date < '2003-01-01':
                check = response(noon[r.bank], roll(r.release_utc, hour=12))
                rec.update({'noon_' + key: value for key, value in check.items()})
        rows.append(rec)
    return pd.DataFrame(rows)


def reconcile(events):
    """Keep the exact D03 population alongside the expanded, consistently measured one."""
    d = pd.read_csv(WORK / 'd03.csv').rename(columns={'decision': 'date'})
    cols = ['bank', 'date', 'hike_bp', 'method', 'price_date', 'priced_bp', 'priced_pct',
            'passes', 'fx_pre_date', 'gbpeur_1_pct'] + [f'fx_{h}_{suffix}' for h in WINDOWS for suffix in ('date', 'pct')]
    d = d[cols].rename(columns={c: 'd03_' + c for c in cols[2:]})
    # D03 had no pre-2002 intraday archive. Keep its within-source week intact.
    original = prices()
    weeks = {k: 100 * s.pct_change(5) for k, s in original.items()}
    d['d03_fx_5d_pct'] = [weeks[r.bank].get(pd.Timestamp(r.d03_fx_pre_date), np.nan) for r in d.itertuples()]
    d['d03_passes'] = d.d03_passes.astype(int)
    mp = events[events.kind == 'decision']
    compare = d.merge(mp, on=['bank', 'date'], how='left', validate='1:1')
    compare['match'] = np.where(compare.id.isna(), 'outside scheduled set', 'scheduled')
    for h in WINDOWS:
        compare[f'delta_{h}_pct'] = compare[f'fx_{h}_pct'] - compare[f'd03_fx_{h}_pct']
    fields = ['id', 'bank', 'date', 'match', 'd03_hike_bp', 'delivered_bp', 'd03_method',
              'd03_priced_pct', 'd03_passes', 'd03_price_date', 'price_date', 'pre_date',
              'd03_fx_pre_date', 'fx_pre_date', 'd03_fx_5d_pct', 'fx_5d_pct', 'd03_gbpeur_1_pct']
    fields += [c for h in WINDOWS for c in (f'd03_fx_{h}_pct', f'fx_{h}_pct', f'delta_{h}_pct')]
    save(compare[fields], 'code/d03_audit.csv')
    # Do not attach a hike to a simultaneous macro release or a pending date.
    keys = ['id'] + [c for c in d if c.startswith('d03_') and
                     (not c.startswith('d03_fx_') or c.endswith('_pct'))]
    return events.merge(compare.loc[compare.id.notna(), keys], on='id', how='left', validate='1:1')


def merge_lookup(events, path):
    lookup = pd.read_csv(WORK / path, dtype={'tff_code': str})
    assert lookup.id.is_unique and set(lookup.id) == set(events.id), path
    assert set(lookup) & set(events) == {'id'}, set(lookup) & set(events)
    return events.merge(lookup, on='id', validate='1:1')


def join():
    events = inventory()
    for f in ('features.csv', 'rates.csv', 'positioning.csv'):
        events = merge_lookup(events, f)
    for col in list(events):
        if col.startswith('external_y2_'):
            key = col.removeprefix('external_')
            if key not in events:
                events[key] = events[col]
            else:
                assert not (events[key].notna() & events[col].notna()).any(), key
                events[key] = events[key].combine_first(events[col])
            events.drop(columns=col, inplace=True)
    # A changed FX archive can move a pre close. Fail on a stale rates or TFF extract.
    for key in ('fx_pre_date', 'dxy_date', 'y2_date', 'price_date', 'price_base_date', 'tff_release'):
        bad = pd.to_datetime(events[key]).gt(pd.to_datetime(events.pre_date))
        if bad.any():
            raise ValueError(f'Re-run pre-state inputs. {key} later than cutoff: {events.loc[bad, "id"].tolist()}')
    events['action'] = np.select(
        [events.delivered_bp.gt(0), events.delivered_bp.lt(0), events.delivered_bp.eq(0)],
        ['hike', 'cut', 'hold'], default='')
    events['surprise_bp'] = (events.delivered_bp - events.priced_bp).round(8)
    events['surprise_sign'] = np.sign(events.surprise_bp)
    events['priced_share_pct'] = 100 * events.priced_bp / events.delivered_bp.replace(0, np.nan)
    px, _ = load_panels()
    events = events.merge(outcomes(events, px), on='id', how='left', validate='1:1')
    events = reconcile(events)
    front = ['id', 'kind', 'bank', 'event', 'date', 'release_utc', 'pre_date', 'action',
             'delivered_bp', 'priced_bp', 'surprise_bp', 'surprise_sign', 'priced_share_pct',
             'price_date', 'price_method', 'fx_asset', 'fx_mark', 'fx_pre_date',
             'fx_0_pct', 'fx_1_pct', 'fx_5_pct', 'fx_0_date', 'fx_1_date', 'fx_5_date']
    ordered = events[front + [c for c in events if c not in front]]
    for kind, group in ordered.groupby('kind'):
        print(kind, group.groupby('bank')[['fx_5d_pct', 'priced_bp', 'repricing_bp', 'y2_5_bp',
                                            'tff_pctile', 'fx_0_pct', 'fx_1_pct', 'fx_5_pct']].count())
    setups = ordered[ordered.kind == 'setup'].drop(columns=['action', 'roll_tie']).dropna(axis=1, how='all')
    save(setups, 'code/setup_states.csv')
    save(ordered[ordered.kind != 'setup'], 'events.csv')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('step', choices=['prepare', 'join'])
    (prepare if parser.parse_args().step == 'prepare' else join)()
