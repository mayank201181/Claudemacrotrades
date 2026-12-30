"""D12 Japan. All results in bp. See t2_method.md for event eligibility."""
import json
from zipfile import ZipFile

import holidays
import numpy as np
import pandas as pd

from common import states, splits, nearest
from news import headlines, URL
from sources import CACHE, TABLES, verify, previous
from t2_plot import chart
from t2_inputs import budgets, rates, fy27, boj


def sessions():
    jp = holidays.Japan(years=range(2003, 2028))
    return pd.DatetimeIndex([d for d in pd.bdate_range('2003-01-01', '2027-01-31')
                             if d not in jp and d.strftime('%m-%d') not in ('12-31', '01-02', '01-03')])


def jgb_position_check():
    # The exchange-traded JPY FX contract is not a duration position.
    for name in ['back.zip'] + [f'tff{y}.zip' for y in range(2010, 2027)]:
        with ZipFile(previous(name)) as z:
            for member in z.namelist():
                if member.endswith(('.txt', '.csv')):
                    names = {line.split(b',', 1)[0].upper() for line in z.read(member).splitlines()}
                    assert not any(b'JGB' in n or b'JAPAN' in n and b'YEN' not in n for n in names)


def boj_dates():
    """Evidence audit. Never infer publication dates from the ends of quarters."""
    audit = {
        '565b0ccb': ('2019-09-30', 'Several buckets reduced. Quarterly frequency and aggregate not established.'),
        '35387e27': ('2021-06-29', 'Trim reported. Quarterly frequency and aggregate not established.'),
        'f61c7239': ('2023-03-31', 'Quarterly minimum cut. Larger maximum too. No aggregate conclusion.'),
        'd1c2425e': ('2023-03-31', 'Quarterly maximum raised. See same-date minimum.'),
        'e7326f17': ('2024-07-31', 'BoJ reduction plan announced with a hike.'),
        '65ee7054': ('2025-06-17', 'BoJ extends the path with slower reductions. Rate held.'),
        '15ee8a5d': ('2026-06-16', 'BoJ reaffirms through Q1 2027, adds April step. Rate hiked.'),
    }
    tape = headlines('(?i)(BOJ|Bank of Japan).*(buying|taper|purchases|withdrawal|raises interest rates)',
                     '2016-01-01')
    found = tape[tape.article_id.str[:8].isin(audit)].copy().sort_values('publication_day')
    assert len(found) == len(audit)
    found['note'] = [audit[x[:8]][1] for x in found.article_id]
    assert [str(d) for d in found.publication_day] == [audit[x[:8]][0] for x in found.article_id]
    found['source'] = URL
    found.drop(columns=['headline', 'headline_semantics']).to_csv(TABLES / 't2_boj_audit.csv', index=False)
    return pd.DatetimeIndex(pd.to_datetime(found.publication_day.iloc[-3:]))


def report_clocks(grid, curves):
    """Current reports were on opposite sides of the Tokyo fixing.

    These are publication times of public dispatches, not official release stamps.
    """
    from t1_inputs import read, LEDGER
    q={e['id']:e for e in json.loads(read('q4'))}
    now=[]
    for event,key,stamp,phrase in [
            ('FY2027 Cabinet','fc23b4d1f036a592bcd2','09:18:35','日本内阁批准2027财年'),
            ('BoJ Q1 2027 cut','297cb0e0111ed62493ca','17:01:11','日本央行按计划削减第一季度债券购买规模')]:
        doc=q[key]
        at=pd.Timestamp(doc['time']).tz_convert('Asia/Tokyo')
        assert at.strftime('%Y-%m-%d %H:%M:%S')=='2026-12-25 '+stamp
        assert doc['source']=='sina' and phrase in doc['content']
        pos=grid.searchsorted(at.tz_localize(None).normalize())+int(at.hour>=15)
        pre,d0,d1,d2=grid[pos-1:pos+3]
        for asset in ['10Y','30Y','10s30s']:
            px=curves[asset]
            now.append(dict(report=event,report_time_JST=at,asset=asset,pre=pre,D0=d0,D1=d1,D2=d2,
                pre_level_pct=px.get(pre),
                pre_to_D0_bp=None,pre_to_D1_bp=None,pre_to_D2_bp=None,
                status='MoF curve ends 24 Dec 2026',vendor=doc['source'],id=key,source=LEDGER.at['q4','url']))
    assert pre==pd.Timestamp('2026-12-25') and d0==pd.Timestamp('2026-12-28')
    pd.DataFrame(now).to_csv(TABLES/'t2_current.csv',index=False,na_rep='unknown')


def schedule(events, grid, budget):
    results = []
    for date in events:
        i = grid.searchsorted(date)
        row = dict(event=date, w_start=grid[i-6], m_start=grid[i-22], pre=grid[i-1],
                   d0=grid[i], d1=grid[i+1], d2=grid[i+2])
        if budget:
            y = date.year
            row['ye'] = grid.asof(pd.Timestamp(y, 12, 31))
            row['jan15'] = grid.asof(pd.Timestamp(y+1, 1, 15))
            row['jan31'] = grid.asof(pd.Timestamp(y+1, 1, 31))
        results.append(row)
    return pd.DataFrame(results).set_index('event')


def window_plan(budget):
    segments = {'pre_to_D0': ('pre', 'd0'), 'pre_to_D1': ('pre', 'd1'), 'pre_to_D2': ('pre', 'd2')}
    if budget:
        segments.update(pre_to_YE=('pre', 'ye'), YE_to_Jan15=('ye', 'jan15'),
                        YE_to_Jan31=('ye', 'jan31'), YE_to_D2=('ye', 'd2'))
    return segments


def outcome(p, a, b):
    return (p.reindex(b).to_numpy() - p.reindex(a).to_numpy()).round(6)


def windows(clock, p, budget):
    out = pd.DataFrame(index=clock.index)
    for key, (a, b) in window_plan(budget).items():
        sign = clock[b] > clock[a]
        # One December +2 lands in January. First leg is already pre_to_YE.
        if key.startswith('pre_to_'):
            sign &= clock[a].dt.year == clock[b].dt.year
        out[key] = pd.Series(outcome(p, clock[a], clock[b]), index=clock.index).where(sign)
    return out


def stats(x):
    y = x[x.notna()]
    return (len(y), (y > 0).mean()*100 if len(y) else np.nan, y.median() if len(y) else np.nan)


def pool(p, grid, family, h, clock):
    """Unconditional horizon controls. Clock years are 2005–25 for December."""
    if family == 'December':
        if h in ('YE_to_Jan15', 'YE_to_Jan31', 'YE_to_D2'):
            endpoints = []
            for y in range(2005, 2026):
                ye = grid.asof(pd.Timestamp(y, 12, 31))
                b = grid[grid.get_loc(ye)+1] if h == 'YE_to_D2' else grid.asof(pd.Timestamp(y+1, 1, int(h[-2:])))
                endpoints.append((ye, b))
            a, b = zip(*endpoints)
            return pd.Series(outcome(p, a, b)), 'all 21 turns, same January cutoff' if h != 'YE_to_D2' else 'all 21 turns to first Jan close'
        if h == 'pre_to_YE':
            lengths = set(grid.get_indexer(clock.ye[:-1]) - grid.get_indexer(clock.pre[:-1]))
            paths = []
            for y in range(2005, 2026):
                ye = grid.asof(pd.Timestamp(y, 12, 31))
                for length in sorted(lengths):
                    paths.append((grid[grid.get_loc(ye)-length], ye))
            a, b = zip(*paths)
            return pd.Series(outcome(p, a, b)), 'all 21 turns, pre-YE lengths ' + ','.join(map(str, sorted(lengths)))
    lo, hi, month, label = {
        'December': (2005, 2025, 12, 'all Dec D0 sessions 2005–25'),
        'Deferred': (2005, 2026, 1, 'all Jan D0 sessions 2005–26'),
        'BoJ plan': (2016, 2026, None, 'all D0 sessions 2016–24 Dec 2026'),
    }[family]
    dates = grid[(grid.year>=lo) & (grid.year<=hi) & (grid<=p.index.max())]
    if month:
        dates = dates[dates.month == month]
    j = grid.get_indexer(dates)
    a, b = grid[j-1], grid[j+int(h[-1])]
    same = a.year == b.year
    return pd.Series(outcome(p, a[same], b[same])), label + ', same-year spans'


def turn_lookbacks(curves, grid, clk):
    rows = []
    for event, row in clk.iterrows():
        for asset in curves:
            for feature in ('w_start', 'm_start'):
                a, b = row[feature], row.pre
                if a.year == b.year:
                    continue
                t = grid.asof(pd.Timestamp(a.year, 12, 31))
                x = curves[asset]
                rows.append((event, asset, feature, a, t, b, (x[t]-x[a])*100, (x[b]-x[t])*100))
    pd.DataFrame(rows, columns=['deferred_plan', 'asset', 'lookback', 'from_date', 'year_end',
        'last_pre_close', 'to_year_end_bp', 'after_year_end_bp']).round(5).to_csv(
            TABLES / 't2_turn.csv', index=False)


def receipts():
    files = list(CACHE.glob('t2_*.meta')) + [CACHE/'wires.zip.meta', CACHE/'back.zip.meta']
    files.extend(CACHE.glob('tff20*.zip.meta'))
    rows = [json.loads(p.read_text()) for p in sorted(files)]
    pd.DataFrame(rows).to_csv(TABLES / 't2_sources.csv', index=False)


def study():
    verify()
    curves, grid = rates(), sessions()
    assert curves.index.equals(grid[grid <= curves.index.max()])
    report_clocks(grid,curves)
    cal = budgets().set_index('date')
    fy27()
    boj()
    jgb_position_check()
    events = {'December': cal.index[cal.include_december],
              'Deferred': cal.index[~cal.include_december], 'BoJ plan': boj_dates()}
    ledgers, details, summary, near = [], [], [], []
    for family, dates in events.items():
        budget = family == 'December'
        clock = schedule(dates, grid, budget)
        if family == 'Deferred':
            turn_lookbacks(curves, grid, clock)
        for name in ['10Y', '30Y', '10s30s']:
            p = (curves[name]*100).round(5)
            st = states(p if name == '10s30s' else curves[name], clock.pre, y2=curves['2Y'],
                        kind='spread' if name == '10s30s' else 'yield')
            out = windows(clock, p, budget)
            attr = cal[['direction', 'change_tn', 'date_evidence']].reindex(clock.index)
            if family == 'BoJ plan':
                attr['date_evidence'] = 'MPM plan date, not operations calendar'
            ledger = clock.join(attr).join(st).join(out)
            ledger.insert(0, 'asset', name)
            ledger.insert(0, 'family', family)
            ledgers.append(ledger.reset_index())
            if budget:
                assert ledger['pre_to_D0'].count() == 19 and ledger['pre_to_D1'].count() == 19
                assert ledger['pre_to_D2'].count() == 18 and ledger['YE_to_D2'].count() == 1
                assert ledger['YE_to_D2'].dropna().index.item() == pd.Timestamp('2024-12-27')
                assert out.iloc[-1].isna().all()
                # Rank on pre-state with the D0 and +1 availability filter.
                # Preserve the two separate legs of the only January +2.
                rows = nearest(st.iloc[:-1], st.iloc[-1], out.iloc[:-1, :2])
                pick = ledger.loc[rows.index].join(rows[['distance', 'blocks']])
                pick.insert(2, 'rank', range(1, len(pick)+1))
                assert len(pick) == 5
                near.append(pick.reset_index())
            ss = splits(st, out)
            ss = ss.loc[~ss.feature.str.startswith('lev')]
            ss.insert(0, 'asset', name)
            ss.insert(0, 'family', family)
            details.append(ss)
            groups = {'all': pd.Series(True, index=clock.index)}
            if budget:
                for sign in ('up', 'down', 'flat'):
                    groups['issuance_' + sign] = attr.direction.eq(sign)
                for sign, mask in [('up', st.m > 0), ('down', st.m < 0), ('flat', st.m == 0)]:
                    groups['prior_21_' + sign] = mask
            for h in out:
                base, label = pool(p, grid, family, h, clock)
                for tag, mask in groups.items():
                    summary.append((family, name, h, tag, *stats(out.loc[mask, h]),
                                    *stats(out[h]), *stats(base), label))
    for fname, data in [('events', ledgers), ('splits', details), ('nearest', near)]:
        pd.concat(data, ignore_index=True).round(6).to_csv(TABLES / f't2_{fname}.csv', index=False)
    ss = pd.DataFrame(summary, columns=['family', 'asset', 'horizon', 'split',
        'n', 'up_pct', 'median_bp', 'all_event_n', 'all_event_up_pct', 'all_event_median_bp',
        'base_n', 'base_up_pct', 'base_median_bp', 'base'])
    ss.round(5).to_csv(TABLES / 't2_summary.csv', index=False)
    receipts()
    chart()
    print("Japan verified. 22 budget years, 19 completed December plans, 15 nearest rows.")


if __name__ == '__main__':
    study()
