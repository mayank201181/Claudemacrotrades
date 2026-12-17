"""Check event inventory, information cutoffs, annual coverage, clocks and published claims.

The versioned panels suffice by default. --cache also checks rolling statistics and
each return against its buffered input series. No external requests in either mode.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
from itertools import groupby
from pathlib import Path
import re

import numpy as np
import pandas as pd

from fx import AS_OF, BANKS, END, NY, WINDOWS
from panel import EXTRA
from scan import read


def equal(actual, expected, tolerance=2e-8):
    np.testing.assert_allclose(actual, expected, atol=tolerance, rtol=1e-10, equal_nan=True)


def calendars(e, targets):
    assert sha256(Path('definitions.md').read_bytes()).hexdigest() == (
        'ac7b0255d1d61a426ba7054d47edda5f0775a08c5efa5eb57c37ced1f70ed5d8')
    assert len(e) == 5629 and e.id.is_unique and e.kind.isin(['decision', 'release']).all()
    assert len(targets) == 9 and targets.pre_date.eq('2026-12-16').all()
    assert set(targets.bank) == set(BANKS) and targets.priced_bp.notna().all()
    for c in ('fx_0_pct', 'fx_1_pct', 'fx_5_pct', 'delivered_bp', 'surprise_bp', 'surprise_sign'):
        assert c not in targets
    schedule = read('code/upcoming.csv')
    assert schedule[['bank', 'date']].equals(targets[['bank', 'date']])
    assert pd.to_datetime(targets.release_utc.dropna(), utc=True).gt(pd.Timestamp(AS_OF)).all()
    assert targets[targets.release_utc.isna()].bank.tolist() == ['BoJ']
    d = e[e.kind.eq('decision')]
    assert not d.duplicated(['bank', 'date']).any()
    assert set(d.date.str[:4]) == set(map(str, range(2000, 2027)))
    assert d.groupby('bank').size().to_dict() == dict(BoE=281, ECB=298, Fed=215, BoJ=321,
                                                   RBA=288, BoC=209, RBNZ=204)
    assert d.action.value_counts().to_dict() == dict(hold=1287, hike=227, cut=185)
    assert d.loc[d.delivered_bp.isna(), 'bank'].eq('BoJ').sum() == 117
    assert d.surprise_sign.count() == 1699 and d.priced_bp.count() == len(d)
    assert d.loc[d.repricing_bp.notna(), 'price_week_date'].count() == 1776
    assert [d[c].count() for c in ('y2_5_bp', 'y2_21_bp', 'tff_net', 'tff_pctile')] == [1799, 1800, 1018, 992]
    for h in WINDOWS:
        assert d[f'fx_{h}_pct'].notna().all()
    equal(d.surprise_bp, d.delivered_bp - d.priced_bp)
    equal(d.surprise_sign, np.sign(d.surprise_bp))
    equal(d.priced_share_pct, 100 * d.priced_bp / d.delivered_bp.replace(0, np.nan))
    equal(d.action.map(dict(hike=1, hold=0, cut=-1)), np.sign(d.delivered_bp))
    r = e[e.kind.eq('release')]
    assert len(r) == 3813 and r.event.nunique() == 24 and not r.duplicated(['event', 'release_utc']).any()
    assert len(r.drop_duplicates(['bank', 'release_utc'])) == 3009
    assert r[['delivered_bp', 'priced_bp', 'surprise_bp', 'repricing_bp']].isna().all().all()
    assert r.release_surprise.count() == 3652
    equal(r.release_surprise, r.actual - r.consensus)
    assert [r[f'fx_{h}_pct'].count() for h in WINDOWS] == [3801, 3801, 3797]
    assert [r[f'c03_fx_{h}_log_pct'].count() for h in WINDOWS] == [3811, 3811, 3808]
    for h in WINDOWS:
        native = r[r.bank.isin(EXTRA)]
        equal(native[f'fx_{h}_pct'], 100 * np.expm1(native[f'c03_fx_{h}_log_pct'] / 100))
    common = r[r.bank.isin(BANKS)].dropna(subset=['fx_1_pct', 'c03_fx_1_log_pct'])
    for g, n, k in ((common, 2725, 279), (common.drop_duplicates(['bank','release_utc']), 1924, 203)):
        assert len(g) == n and (g.fx_1_pct.lt(0) != g.c03_fx_1_log_pct.lt(0)).sum() == k
    print('Calendar, coverage, action, delivery and native C03 checks passed.')


def clocks(e, targets):
    # This uses actual localized cut instants, independently of fx.roll.
    release = pd.to_datetime(e.release_utc, utc=True)
    assert release.lt(pd.Timestamp(AS_OF)).all()
    market = e.bank.isin(BANKS)
    pre = pd.to_datetime(e.pre_date + ' 17:00').dt.tz_localize(NY)
    day0 = pd.to_datetime(e.ny_day0 + ' 17:00').dt.tz_localize(NY)
    assert pre.lt(release).all() and day0.gt(release).all()
    assert pre.dt.weekday.lt(5).all() and day0.dt.weekday.lt(5).all()
    prior_slot = (day0.dt.tz_localize(None) - pd.offsets.BDay(1)).dt.tz_localize(NY)
    assert prior_slot.le(release).all() and (prior_slot.eq(release) == e.roll_tie.eq(1)).all()
    assert e.roll_tie.sum() == 77 and e.loc[e.roll_tie.eq(1),'bank'].eq('RBNZ').all()
    assert e.loc[market, 'fx_pre_date'].eq(e.loc[market, 'pre_date']).all()
    assert e.fx_0_date.eq(e.ny_day0)[market & e.fx_0_pct.notna()].all()
    assert (pd.to_datetime(e.ny_day0) - pd.to_datetime(e.pre_date)).dt.days.between(1, 8).all()
    native = e[e.kind.eq('release')]
    assert pd.to_datetime(native.c03_pre_utc, utc=True).lt(release.loc[native.index]).all()
    for h in WINDOWS:
        date = pd.to_datetime(e[f'fx_{h}_date'])
        assert date.notna().equals(e[f'fx_{h}_pct'].notna())
        assert date.dropna().le(END).all()
        days = (date - pd.to_datetime(e.ny_day0)).dt.days[market].dropna()
        assert days.between(h, 13).all()
        post = pd.to_datetime(native[f'c03_fx_{h}_utc'], utc=True).dropna()
        assert post.gt(release.loc[post.index]).all()
    assert not (e.fx_5_pct.notna() & e.fx_1_pct.isna()).any()
    x = pd.concat([e, targets], ignore_index=True)
    at = pd.to_datetime(x.pre_date)
    for col in ('fx_pre_date', 'dxy_date', 'price_date', 'price_base_date', 'price_week_date',
                'y2_date', 'y2_5_date', 'y2_21_date', 'tff_release', 'tff_date', 'tff_change_from'):
        assert not pd.to_datetime(x[col]).gt(at).any(), col
    for col, lo, hi in (('price_date', 0, 4), ('price_week_date', 7, 11), ('y2_date', 0, 5)):
        assert (at - pd.to_datetime(x[col])).dt.days.dropna().between(lo, hi).all(), col
    for span, cap in [(5, 12), (21, 40)]:
        dates = pd.to_datetime(x[f'y2_{span}_date'])
        assert dates.notna().equals(x[f'y2_{span}_bp'].notna())
        assert (pd.to_datetime(x.y2_date) - dates).dt.days.dropna().between(span, cap).all()
    assert x.price_basis_n.dropna().ge(20).all()
    assert x.repricing_bp.notna().equals(x.price_week_date.notna())
    equal(x.repricing_bp, x.priced_bp - x.priced_week_bp)
    assert x[x.id.isin(['mp_BoJ_2008-10-07','mp_BoJ_2010-09-07'])].repricing_bp.isna().all()
    for span in (50, 200):
        ma = x[f'ma_{span}']
        equal(x[f'above_{span}'], x.fx_pre.gt(ma).where(ma.notna()).astype(float))
    equal(x.rv_ratio, x.rv_20_pct / x.rv_median_pct)
    assert x.from_high_pct.dropna().le(0).all() and x.from_low_pct.dropna().ge(0).all()
    equal(x.loc[x.bank.eq('Fed'), 'fx_5d_pct'], x.loc[x.bank.eq('Fed'), 'dxy_5d_pct'])
    print('NY ties, quote ages, horizons, DXY, yields and date ordering passed.')


def publication(e, targets):
    t = pd.concat([e, targets], ignore_index=True)
    cal = read('code/tff_calendar.csv')
    assert cal.position_date.is_unique and len(cal) == 857
    assert t[t.bank.isin(EXTRA)].tff_net.isna().all()
    for usd, release in [(True, 'usable_dxy_ny'), (False, 'usable_ny')]:
        mask = t.bank.isin(BANKS) & t.bank.eq('Fed').eq(usd)
        available = cal[release].to_numpy(dtype=str)
        for day, rows in t[mask].groupby('pre_date'):
            eligible = np.flatnonzero(available <= day)
            if not len(eligible):
                assert rows.tff_net.isna().all()
                continue
            latest = cal.iloc[eligible[-1]]
            assert rows.tff_date.eq(latest.position_date).all() and rows.tff_release.eq(latest[release]).all()
    dates = pd.to_datetime(t.tff_date)
    equal(t.tff_age_days, (pd.to_datetime(t.pre_date) - dates).dt.days)
    assert t.loc[t.tff_pctile.notna(), 'tff_n'].ge(52).all()
    observed = t.tff_change.notna()
    assert (dates - pd.to_datetime(t.tff_change_from)).dt.days[observed].between(4, 10).all()
    assert targets.tff_date.eq('2026-12-14').all() and targets.tff_release.eq('2026-12-16').all()
    assert len(t[t.tff_net.notna()]) == 3764
    print('Latest eligible CFTC report verified for all 5,638 rows.')


def ledger(e):
    d = read('code/d03_audit.csv')
    assert len(d) == 230 and d.id.notna().sum() == 227
    assert d.loc[d.id.isna(), 'bank'].eq('BoC').all()
    equal(d.dropna(subset=['id']).d03_hike_bp, d.dropna(subset=['id']).delivered_bp)
    for h in WINDOWS:
        diff = d[f'delta_{h}_pct'].dropna()
        assert len(diff) == 163 and diff.abs().max() < 5.1e-9
    late = d[d.d03_price_date.fillna('').gt(d.pre_date.fillna('9999'))]
    assert len(late) == 19 and late.bank.eq('RBNZ').all() and late.d03_passes.sum() == 11
    assert d.d03_passes.sum() == 173 and d.d03_fx_5d_pct.count() == 162
    audit = read('code/clock_audit.csv')
    assert len(audit) == 173 and audit.changed_1.sum() == 4
    assert audit[audit.d03_passes.eq(1)].changed_1.sum() == 0
    v = e[(e.bank == 'BoE') & e.d03_passes.eq(1) & e.d03_method.eq('1m OIS / ZQ')]
    assert len(v) == 15 and v.fx_1_pct.lt(0).sum() == 12
    for up, n, down, cross, band in ((True, 6, 6, 5, 4), (False, 9, 6, 8, 5)):
        g = v[v.d03_fx_5d_pct.gt(0) == up]
        assert (len(g), g.fx_1_pct.lt(0).sum(), g.d03_gbpeur_1_pct.lt(0).sum()) == (n, down, cross)
        assert g.d03_priced_pct.le(100).sum() == band and g[g.d03_priced_pct.le(100)].fx_1_pct.lt(0).all()
    print('D03 ledger, early clock diagnostic and UK replication passed.')


def report_checks(e, targets):
    """Check the small samples, rounding and denominators cited in the note."""
    uk = e[e.kind.eq('decision') & e.bank.eq('BoE')]
    today = targets[targets.bank.eq('BoE') & targets.date.eq('2026-12-17')].iloc[0]
    assert uk.z_5d.le(today.z_5d).sum() == 2 and uk.z_5d.count() == 281
    assert not uk.loc[uk.z_5d.le(today.z_5d), 'action'].eq('hike').any()
    assert uk.tff_pctile.le(today.tff_pctile).sum() == 3 and uk.tff_pctile.count() == 151
    assert today.tff_net == -6549 and today.tff_change == -13693 and today.tff_n == 157
    euro = targets[targets.bank.eq('ECB') & targets.date.eq('2026-12-17')].iloc[0]
    cross = 100 * ((100 + today.fx_5d_pct) / (100 + euro.fx_5d_pct) - 1)
    assert round(cross, 2) == -.22
    assert round(today.priced_bp, 1) == 17.7 and round(today.repricing_bp, 1) == 2.8
    same = uk[uk.price_method.eq(today.price_method) & uk.priced_bp.ge(17.5)]
    assert len(same) == 16 and same.action.eq('hike').all()
    table = read('splits.csv')
    for h in WINDOWS:
        a = table[table['sample'].eq('scheduled') & table.horizon.eq(h) & table.feature.eq('rv_ratio')]
        assert a.loc[a.group.eq('All'), ['hit_rank', 'median_rank']].eq(1).all().all()
        if h == 1:
            assert len(a) == 8 and a.hit_gap_pp.lt(0).all()
    n = read('nearest.csv')
    dec = n[n.scenario.eq('unknown') & n.date.str.startswith('2026-12')]
    for bank, high in [('BoE', 8.0), ('ECB', 7.0)]:
        g = dec[dec.event.eq(bank)]
        assert len(g) == 10 and g.action.eq('hold').all() and round(g.priced_bp.max(), 1) == high
    assert dec[dec.event.eq('BoE')].tff_pctile.isna().sum() == 6
    jpy = dec[dec.event.eq('BoJ') & dec.action.eq('hike')]
    assert len(jpy) == 3 and jpy.fx_1_pct.lt(0).all()
    print('Report denominators and rare-state claims checked.')


def printed_tables():
    """Verify the three compact tables directly against their unrounded ledgers."""
    note = Path('study.md').read_text()
    def numbers(cell):
        return [float(x) for x in re.findall(r'[+-]?\d+(?:\.\d+)?', cell.replace('−', '-'))]

    def parse(lines):
        return [[s.strip() for s in row.strip('|').split('|')] for row in list(lines)[2:]]

    week, rank, similar = [parse(lines) for table, lines in
                           groupby(note.splitlines(), lambda s: s.startswith('|')) if table]
    s = read('splits.csv')
    base = s[s.feature.eq('fx_5d_pct')].set_index(['group', 'sample', 'horizon'])
    cases = [('All', 'scheduled'), ('All', 'hike'), ('All', 'd03_70'), ('BoE', 'd03_ois_zq_70')]
    for i, (line, key) in enumerate(zip(week, cases, strict=True)):
        for cell, h in zip(line[1:4], WINDOWS, strict=True):
            r = base.loc[(*key, h)]
            assert numbers(cell) == [r.yes_down, r.yes_n, r.no_down, r.no_n]
        r = base.loc[(*key, 1)]
        assert numbers(line[-1]) == [round(x, 3 if i == 0 else 2) for x in (r.yes_median_pct, r.no_median_pct)]
    assert [row[0] for row in rank] == ['All', *BANKS]
    for line in rank:
        r, = s[s['sample'].eq('scheduled') & s.group.eq(line[0]) & s.horizon.eq(1) & s.hit_rank.eq(1)].itertuples()
        for idx, side in [(2, 'yes'), (3, 'no')]:
            assert numbers(line[idx]) == [round(getattr(r, side+'_'+k), 2)
                                          for k in ('down', 'n', 'median_pct', 'min_pct')]
        assert numbers(line[-1]) == [round(r.hit_gap_pp, 1)]
    n = read('nearest.csv')
    ten = n[n.scenario.eq('unknown')].groupby(['event', 'date'], sort=False)
    for line, ((event, date), g) in zip(similar, ten, strict=True):
        assert f'#{event.lower()}-{date}' in line[0]
        assert numbers(line[1]) == [round(g.target_priced_bp.iloc[0], 1)]
        assert numbers(line[2]) == [g.action.eq('hike').sum()]
        assert numbers(line[3]) == [g[f'fx_{h}_pct'].lt(0).sum() for h in WINDOWS]
        assert numbers(line[4]) == [round(g.fx_1_pct.median(), 2)]
        assert numbers(line[5]) == [round(x, 2) for x in (g.fx_1_pct.min(), g.fx_1_pct.max())]
    fit = read('code/fit.csv')
    r = fit[fit.group.eq('All') & fit.horizon.eq(1)].iloc[0]
    for name in ('price', 'price_run', 'other_states', 'all_states'):
        assert f'{r[name]:.5f}' in note
    assert f'{100 * r.run_gain / r.price:.2f}%' in note
    print('Printed tables, model scores and relative gain match the full-precision ledgers.')


def check_history(e, targets):
    """Use index positions and NumPy slices instead of the rolling pandas estimator."""
    from panel import load_panels
    panel, _ = load_panels()
    all_rows = pd.concat([e, targets], ignore_index=True)
    for bank, rows in all_rows.groupby('bank'):
        history = panel[bank]
        dates = history.index
        values = history.to_numpy()
        logret = np.diff(np.log(values))
        rv = np.std(np.lib.stride_tricks.sliding_window_view(logret, 20), axis=1, ddof=1)
        rv *= 100 * np.sqrt(252)
        dates_text = dates.strftime('%Y-%m-%d')
        observed, expected = [], []
        for row in rows.itertuples(index=False):
            i = dates.get_loc(row.fx_pre_date)
            u = values[i]
            observed.append(row.fx_pre)
            expected.append(u)
            for k in (5, 21, 63):
                value = 100 * (u / values[i-k] - 1) if i >= k else np.nan
                if i >= k:
                    assert dates_text[i-k] == getattr(row, f'fx_{k}d_start')
                z = np.nan
                if i >= 252+k:
                    raw = 100 * (values[i-252:i] / values[i-252-k:i-k] - 1)
                    z = (value - raw.mean()) / raw.std(ddof=1)
                observed.extend([getattr(row, f'fx_{k}d_pct'), getattr(row, f'z_{k}d')])
                expected.extend([value, z])
            observed.extend([row.ma_50, row.ma_200, row.mom_20_sign, row.from_high_pct, row.from_low_pct,
                             row.rv_20_pct, row.rv_median_pct])
            year = values[max(i-251, 0):i+1]
            expected.extend([values[i-49:i+1].mean() if i >= 49 else np.nan,
                             values[i-199:i+1].mean() if i >= 199 else np.nan,
                             np.sign(u - values[i-20]) if i >= 20 else np.nan,
                             100 * (u / year.max() - 1) if i >= 251 else np.nan,
                             100 * (u / year.min() - 1) if i >= 251 else np.nan,
                             rv[i-20] if i >= 20 else np.nan,
                             np.median(rv[i-272:i-20]) if i >= 272 else np.nan])
            usd = panel['Fed']
            j = usd.index.searchsorted(pd.Timestamp(row.pre_date), side='right') - 1
            assert usd.index[j].date().isoformat() == row.dxy_date
            assert usd.index[j-5].date().isoformat() == row.dxy_start
            observed.extend([row.dxy_pre, row.dxy_5d_pct])
            expected.extend([usd.iloc[j], 100 * (usd.iloc[j] / usd.iloc[j-5] - 1)])
            if row.kind == 'setup':
                assert dates[i] == END
                continue
            if bank in BANKS:
                timestamp = pd.Timestamp(row.release_utc).tz_convert(NY).tz_localize(None)
                slot = timestamp - pd.Timedelta(hours=17)
                assert dates.searchsorted(slot, side='left') - 1 == i
                start = dates.get_indexer([pd.Timestamp(row.ny_day0)])[0]
            else:
                start = dates.get_loc(row.fx_0_date) if pd.notna(row.fx_0_date) else -1
            for h in WINDOWS:
                ret = getattr(row, f'fx_{h}_pct')
                if start < 0 or start+h >= len(dates) or (dates[start+h]-dates[start]).days > 13:
                    assert pd.isna(ret)
                    continue
                assert dates_text[start+h] == getattr(row, f'fx_{h}_date')
                observed.append(ret)
                expected.append(100 * (values[start+h] / u - 1))
        equal(observed, expected)
    print('All available pre-state FX statistics and return windows match dated source levels.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', action='store_true')
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError('Run without -O to retain all assertions.')
    e, targets = read('events.csv'), read('code/setup_states.csv')
    calendars(e, targets)
    clocks(e, targets)
    publication(e, targets)
    ledger(e)
    report_checks(e, targets)
    printed_tables()
    if args.cache:
        check_history(e, targets)


if __name__ == '__main__':
    main()
