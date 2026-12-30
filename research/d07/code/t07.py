"""D07 · Indonesia. Run from research/d07 after the shared input and price steps.

A hike is in the primary group if USDIDR was up over the prior 21 ECB marks.
All reaction clocks start on the previous observed date. Each +h ends h
observations after the dated announcement. No window changes yield source.
"""
from datetime import datetime, timezone
from hashlib import file_digest, sha256
from io import BytesIO
import json
from pathlib import Path
import re
import shutil
import subprocess
from urllib.parse import urlsplit
from zipfile import ZipFile

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from openpyxl import load_workbook
import requests

from common import (BRICK, GREY, NAVY, TEAL, finish, fmt, price, publish,
                    record, states, table)
from news import headlines
from sources import CACHE, CODE, END, WORK, verify

RAW = WORK / 't07'
LATEST = pd.Timestamp('2026-12-16')
H = [5, 20, 60]
FIELDS = [f'+{h}' for h in H]
BOND = 'ID10Y'
SPOT = 'USDIDR'
TENOR = {'DJPPR': 'AsiaDecoded_Asia-vitals_id_yield_daily.csv',
         'IBPA': 'arifpras_perisai-bot_20251207_db01.xlsx'}
MONTHS = 'Januari Februari Maret April Mei Juni Juli Agustus September Oktober November Desember'.split()
RULE = 'Prior mark to D0+5 / +20 / +60, counting observed sessions after the announcement date D0.'


def acquire():
    """Read the frozen manifest. Fail closed on a new payload for a topic-specific input."""
    verify()
    RAW.mkdir(parents=True, exist_ok=True)
    manifest = pd.read_csv(CODE / 't07_sources.csv')
    for row in manifest.query("scope == 'topic'").itertuples():
        origin = urlsplit(row.url)
        assert origin.scheme == 'https' and origin.hostname in {
            'raw.githubusercontent.com', 'codeload.github.com', 'stats.bis.org', 'api.github.com'}
        assert Path(row.file).name == row.file
        dest = RAW / row.file
        if not dest.exists():
            tmp = RAW / (row.file + '.part')
            with requests.get(row.url, timeout=300, allow_redirects=False, stream=True,
                              headers={'User-Agent': 'D07-public-research/1.0'}) as r:
                if r.status_code != 200:
                    raise ValueError(f'{row.file} HTTP {r.status_code}')
                with tmp.open('wb') as h:
                    for block in r.iter_content(1024**2):
                        h.write(block)
            with tmp.open('rb') as h:
                assert file_digest(h, 'sha256').hexdigest() == row.sha256, row.file
            tmp.replace(dest)
            (RAW / (row.file + '.meta')).write_text(json.dumps(dict(
                file=row.file, url=row.url, sha256=row.sha256,
                fetched_utc=datetime.now(timezone.utc).isoformat(timespec='seconds'))))
        with dest.open('rb') as h:
            assert file_digest(h, 'sha256').hexdigest() == row.sha256, row.file


def save(frame, suffix):
    frame.to_csv(CODE / f't07_{suffix}.csv', date_format='%Y-%m-%d', index=False, float_format='%.11g')


def marks(path, key, value):
    return pd.read_csv(path, parse_dates=[key]).set_index(key, verify_integrity=True)[value].dropna().sort_index()


def dated_calendar():
    """Decision dates come from the announcement record. Check positive changes against BIS."""
    m = pd.read_csv(RAW / 'EthanC100_em-macro_rate_decisions_tr_id.csv', parse_dates=['announce_date'])
    d = m[m.iso3.eq('IDN')].set_index('announce_date', verify_integrity=True)[
        ['rate_before_pct', 'rate_after_pct', 'change_bp', 'decision', 'scheduled']].copy()
    d.index.name = 'event'
    d['source_id'] = 'em-macro IDN'
    assert d.index.is_monotonic_increasing and d.index[0] == pd.Timestamp('2005-07-05')
    assert d.index[-1] == pd.Timestamp('2026-10-21')
    # The initial level is not a decision against a prior rate. Skip the August 2016
    # redefinition in the unchanged-rate comparator, despite the explicit hold flag.
    assert pd.isna(d.change_bp.iloc[0])
    broken = d.rate_after_pct.diff().mul(100).ne(d.change_bp) & d.change_bp.notna()
    assert d.index[broken].tolist() == [pd.Timestamp('2016-08-19')]
    d = d.loc[d.change_bp.notna() & ~broken].copy()
    def calendar(name):
        data = json.loads((RAW / name).read_text())
        row, = [r for r in data['items'] if r['id'] == 'capital:1179641']
        assert row['date'] == str(LATEST.date()) and row['country'] == '印尼'
        return row

    before = calendar('finnews--intraday0.json')
    assert before['forecast'] == before['actual'] == '-- %'
    last = calendar('finnews-cal.json')
    nov = last['history'][0]
    assert nov['date'] == '11/18' and last['actual_released']
    for day, item in [(pd.Timestamp('2026-11-18'), nov), (LATEST, last)]:
        pre, post = (float(item[k].replace('%', '').strip()) for k in ('previous', 'actual'))
        assert pre == d.rate_after_pct.iloc[-1] and post == pre + .25
        d.loc[day] = [pre, post, (post - pre) * 100, 'hike', 'Y', 'Capital 1179641']
    # FXStreet pre-event snapshots had empty actual fields. Verify their dates
    # against the pinned commit and the corresponding same-day releases.
    for day, key in [('2026-11-18', '39836b86-0ffc-486b-9dfa-d83ae0ffb9e2'),
                     ('2026-12-16', '69736a30-14c5-44ea-ba51-da03883c5795')]:
        date = pd.Timestamp(day)
        for stage in ['before', 'after']:
            stem = f'fxstreet-{stage}-{day}'
            stamp = json.loads((RAW / (stem+'-time.json')).read_text())
            link = json.loads((RAW / (stem+'.json.meta')).read_text())['url']
            assert f"/{stamp['sha']}/" in link
            captured = pd.Timestamp(stamp['committer']['date'])
            assert captured.date() == date.date()
            item, = [r for r in json.loads((RAW / (stem+'.json')).read_text()) if r['id'] == key]
            announced = pd.Timestamp(item['date_utc'])
            assert item['name'] == 'Bank Indonesia Rate' and announced.date() == date.date()
            assert float(item['previous']) == d.at[date, 'rate_before_pct']
            if stage == 'before':
                assert not item['actual'] and captured < announced
                assert float(item['consensus']) == d.at[date, 'rate_before_pct']
                d.loc[date, 'forecast_pct'] = float(item['consensus'])
                d.loc[date, 'forecast_sgt'] = captured.tz_convert('Asia/Singapore').strftime('%Y-%m-%d %H:%M')
            else:
                assert captured > announced and float(item['actual']) == d.at[date, 'rate_after_pct']
                assert pd.Timestamp(d.loc[date, 'forecast_sgt'], tz='Asia/Singapore') < announced
    bis = pd.read_csv(CACHE / 'asian_policy.csv', parse_dates=['TIME_PERIOD'])
    p = bis.loc[bis.REF_AREA.eq('ID')].set_index('TIME_PERIOD').OBS_VALUE.dropna().sort_index()
    # Restrict subsequent downloads to the last ID observation in the frozen
    # 21 December retrieval. Only the calendar supplies the last hike.
    p = p.loc[:'2026-12-15']
    assert p.index[-1] == pd.Timestamp('2026-12-15') and p.iloc[-1] == d.at[LATEST, 'rate_before_pct']
    d['bis_bp'] = p.diff().mul(100).reindex(d.index)
    hikes = d.index[d.change_bp > 0]
    changes = p.index[p.diff() > 0]
    assert hikes.difference(changes).tolist() == [pd.Timestamp('2005-08-30'), LATEST]
    assert changes.difference(hikes).tolist() == [pd.Timestamp('2014-12-01')]
    assert p.loc['2014-11-18'] == p.loc['2014-12-01'] == 7.75 and p.loc['2014-11-25'] == 7.50
    assert d.at[pd.Timestamp('2005-09-06'), 'bis_bp'] == 125
    eligible = hikes.intersection(changes).difference(pd.to_datetime(['2005-09-06']))
    np.testing.assert_array_equal(d.loc[eligible, 'change_bp'], d.loc[eligible, 'bis_bp'])
    d['calendar_time'] = ''
    # A separate economic calendar confirms the date and size. Do not use
    # historical forecast entries as real-time surprises.
    for year in [2014, 2018, 2022, 2023, 2024, 2026]:
        ec = pd.read_csv(RAW / f'xau{year}.csv', parse_dates=['Date'], low_memory=False)
        ec = ec[(ec['Cur.'] == 'IDR') & ec.Event.str.startswith('Interest Rate Decision', na=False)].copy()
        ec = ec.set_index('Date', verify_integrity=True)
        change = (ec.Actual.str.rstrip('%').astype(float) - ec.Previous.str.rstrip('%').astype(float)) * 100
        cal = change[change > 0]
        assert cal.index.equals(hikes[(hikes.year == year) & (hikes <= ec.index.max())])
        np.testing.assert_allclose(cal, d.loc[cal.index, 'change_bp'])
        d.loc[cal.index, 'calendar_time'] = ec.loc[cal.index, 'Time']
    assert d.calendar_time.ne('').sum() == 18
    assert len(hikes) == 38 and (d.index <= END).all()
    return d


def check_reports():
    """Only dated public archival material. Do not fetch embedded article links."""
    # The financial futures files are part of the shared market receipts.
    for archive in [CACHE / 'back.zip', *sorted(CACHE.glob('tff*.zip'))]:
        with ZipFile(archive) as z:
            for name in z.namelist():
                with z.open(name) as src:
                    assert not any(re.search(rb'INDONES|RUPIAH|\bIDR\b', b.split(b',', 1)[0], re.I)
                                   for b in src)
    wire = [json.loads(r) for r in (RAW / 'w16.jsonl').read_text().splitlines()]
    assert any(r['source'].startswith('Reuters') and r.get('pub', '').startswith('2026-12-16')
               and 'hikes rates again to defend rupiah' in r['title'] for r in wire)
    old = (RAW / 'indo-15.md').read_text()
    new = (RAW / 'indo-17.md').read_text()
    assert 'Danamon 전망: 25bp' in old and 'BSI 전망: 6% 동결' in old
    assert 'BIG Consensus' in new and '57.14%(4명)' in new and '42.86%(3명)' in new
    reports = {a['id']: a for a in json.loads((RAW / 'cn2026-12-16.json').read_text())['items']}
    assert '意外加息' in reports['b5j67u']['title'] and '符合预期' in reports['2luf6h']['summary']
    match = headlines('(?i)rupiah.*holiday lull', start='2021-12-24', end='2021-12-24')
    assert ((match.provider == 'reuters') & match.article_id.str.startswith('33674ac6f84348f8')
            & match.headline_semantics.eq('exact_string_from_attributed_metadata')).any()


def ibpa():
    """Two public copies of the PHEI government curve, compared at every shared date."""
    wb = load_workbook(RAW / TENOR['IBPA'], read_only=True, data_only=True)
    rows = list(wb['update10june2025'].iter_rows(min_col=11, max_col=12, values_only=True))
    wb.close()
    assert rows[0][1] == 'Govt Bond Yield: IBPA: Tenor: 10 Yr'
    assert rows[5][1] == 'PT Penilai Harga Efek Indonesia'
    early = pd.Series({t: y for t, y in rows if isinstance(t, datetime)}, dtype=float).sort_index()
    assert len(early) == rows[28][1] == sum(isinstance(t, datetime) for t, _ in rows)
    assert early.index[0] == pd.Timestamp('2008-10-06') and early.index[-1] == pd.Timestamp('2025-06-05')
    data = []
    with ZipFile(RAW / 'ibpa.zip') as z:
        for name in sorted(z.namelist()):
            path = Path(name)
            if not path.name.startswith('Yield-Curve-') or path.suffix != '.xlsx':
                continue
            tag = path.stem.removeprefix('Yield-Curve-')
            dd, mm, yyyy = tag.split('-')
            t = pd.Timestamp(int(yyyy), MONTHS.index(mm)+1, int(dd))
            assert path.parent.name == t.strftime('%Y-%m-') + mm
            book = load_workbook(BytesIO(z.read(name)), read_only=True, data_only=True)
            assert book.sheetnames == [tag]
            lines = list(book[tag].iter_rows(max_col=2, values_only=True))
            book.close()
            assert lines[0] == ('Tenor Year', 'IBPA Yield')
            grid = dict(lines[1:])
            assert len(grid) == len(lines) - 1
            data.append((t, round(grid[2] * 100, 4), round(grid[10] * 100, 4)))
        # There is no standalone 2 Dec file. The dated 3 Dec 'Yesterday'
        # column gives the prior mark at both tenors. DJPPR confirms 2 Dec
        # was a trading day. The transcribed cells are tied to the PDF hash.
        doc, = [i for i in z.namelist() if i.endswith('/pdf/03-Desember-2026.pdf')]
        pdf = z.read(doc)
        assert sha256(pdf).hexdigest() == 'df962610c05f4b3428bef7e77c91a8e7aa46d1d5e8a59a26e1c68e8ad9d0f3e2'
        if shutil.which('pdftotext'):
            raw = subprocess.run(['pdftotext', '-layout', '-', '-'], input=pdf,
                                 capture_output=True, check=True).stdout.decode()
            for regex in (r'2,0\s+7,1673\s+7,1012', r'10,0\s+7,8219\s+7,7817'):
                assert re.search(regex, raw)
    daily = pd.DataFrame(data, columns=['date', 'id2', 'id10']).drop_duplicates().set_index('date').sort_index()
    assert len(data) == len(daily)+1 and daily.index.is_unique
    assert pd.Timestamp('2026-12-02') not in daily.index
    daily.loc[pd.Timestamp('2026-12-02')] = [7.1012, 7.7817]
    daily.sort_index(inplace=True)
    assert daily.index[0] == pd.Timestamp('2023-10-23') and daily.index[-1] == END
    assert daily.ge(2).all().all() and daily.lt(15).all().all()
    assert (daily.index.weekday < 5).all() and not daily.diff().eq(0).all(axis=1).any()
    compare = (daily.id10 - early).dropna().abs() * 100
    assert len(compare) == 375 and compare.max() <= .005001
    y = pd.concat([early.loc[early.index < daily.index[0]], daily.id10])
    assert not y.isna().any() and y.index.is_unique and (y.index.weekday < 5).all()
    return y, daily.id2, compare


def other_inputs():
    definitions = (RAW / 'AsiaDecoded_Asia-vitals___init__.py').read_text()
    assert 'primary dealers' in definitions and 'in Rp trillion' in definitions
    dealer = marks(RAW / TENOR['DJPPR'], 'date', 'y10')
    assert pd.Timestamp('2026-12-02') in dealer.index
    assert dealer.index[[0, -1]].tolist() == list(pd.to_datetime(['2007-03-20', '2026-12-11']))
    assert (dealer.index.weekday < 5).all() and dealer.between(3, 25).all()
    positions = pd.read_csv(RAW / 'AsiaDecoded_Asia-vitals_id_sbn_ownership.csv',
                            parse_dates=['date']).query("freq == 'D'").set_index('date').sort_index()
    assert positions.index.is_unique and positions.index.max() == LATEST
    np.testing.assert_allclose(positions.foreign / positions.total * 100, positions.foreign_share, atol=.0001)
    data = json.loads((RAW / 'budhi-halim_jisdor_jisdor.json').read_text())
    j = pd.DataFrame(data['rows'], columns=['date', 'rate'])
    fix = pd.Series(j.rate.to_numpy(), index=pd.to_datetime(j.date))
    assert fix.index.is_unique and fix.index.is_monotonic_increasing and fix.index[-1] == END
    assert fix.index[0] == pd.Timestamp('2013-05-20') and (fix.index.weekday < 5).all()
    spot = price(SPOT)
    cross = (marks(CACHE / 'USDIDR', 'TIME_PERIOD', 'OBS_VALUE')
             / marks(CACHE / 'ECB_USD.csv', 'TIME_PERIOD', 'OBS_VALUE')).dropna().loc[:END]
    np.testing.assert_allclose(cross.iloc[:-1], spot.iloc[:-1], atol=1e-6, rtol=0)
    # Comparable final observation, with the shared Yahoo close kept separately.
    bx = marks(RAW / 'usd-ID-bis-15.csv', 'TIME_PERIOD', 'OBS_VALUE')
    check = (bx - cross).dropna().abs()
    assert check.index[-1] == pd.Timestamp('2026-12-15') and check.max() < 1e-5
    return dealer, positions, fix, cross, check


def response(x, when, bond=False, offset=0):
    """Use only dated observations. Blank an unavailable window rather than shorten it."""
    i = x.index.searchsorted(when)
    if not 0 < i < len(x) or x.index[i] != when:
        return {}
    i += offset
    ref = i - 1
    level = float(x.iloc[ref])
    def move(a, b):
        return round((a-b)*100 if bond else (a/b-1)*100, 10)
    z = dict(pre=x.index[ref], level=level, day0=x.index[i])
    for h in [0, 2] + H:
        if i+h >= len(x):
            z[f'end{h}'], z[f'level{h}'], z[f'+{h}'] = pd.NaT, np.nan, np.nan
            continue
        p = x.iloc[i+h]
        z[f'end{h}'], z[f'level{h}'], z[f'+{h}'] = x.index[i+h], p, move(p, level)
        if h in H:
            z[f'from2_to{h}'] = move(p, x.iloc[i+2])
    return z


def rupiah_context(s, state, date):
    ref = s.index.searchsorted(date) - 1
    year = s.index.searchsorted(pd.Timestamp(date.year, 1, 1)) - 1
    row = state.iloc[ref]
    assert row.pre < date and s.index[year].year == date.year-1
    return dict(fx_pre=row.pre, fx_level=row.level, fx_21_start=row.m_start,
                fx_21_pct=row.m, ytd_start=s.index[year], ytd_level=s.iloc[year],
                fx_ytd_pct=100*(s.iloc[ref]/s.iloc[year]-1))


def local_control(y2, bound):
    i = y2.index.searchsorted(bound, side='right')-1
    if i < 0 or (bound-y2.index[i]).days > 5:
        return {}
    out = dict(id2_date=y2.index[i], id2_pct=y2.iloc[i])
    for h in [5, 21]:
        if i >= h:
            out[f'id2_start{h}'] = y2.index[i-h]
            out[f'id2_bp{h}'] = round(100*(y2.iloc[i]-y2.iloc[i-h]), 8)
    return out


def build_events(meetings, spot, dealer, curve, y2):
    series = {'ECB': spot, 'DJPPR': dealer, 'IBPA': curve}
    features = {name: states(SPOT if name == 'ECB' else BOND, px=x, local=True,
                             kind='price' if name == 'ECB' else 'yield') for name, x in series.items()}
    ledger, comparisons = [], []
    for day, decision in meetings.loc[meetings.change_bp >= 0].iterrows():
        settings = rupiah_context(spot, features['ECB'], day)
        weaker = settings['fx_21_pct'] > 0
        if decision.change_bp == 0 and not weaker:
            continue
        sample = 'Hold' if decision.change_bp == 0 else 'Defence' if weaker else 'Other hike'
        settings.update(event=day, cohort=sample, policy_bp=int(decision.change_bp),
                        rate_before=decision.rate_before_pct, rate_after=decision.rate_after_pct,
                        source_id=decision.source_id, scheduled=decision.scheduled,
                        forecast_pct=decision.forecast_pct, forecast_sgt=decision.forecast_sgt,
                        calendar_time=decision.calendar_time, bis_bp=decision.bis_bp,
                        context=f"BI {int(decision.change_bp):+} bp" if decision.change_bp else 'BI hold')
        for typ in ['ECB', 'DJPPR' if day.year < 2010 else 'IBPA']:
            bond = typ != 'ECB'
            result = response(series[typ], day, bond)
            if not result:
                assert bond and (day < dealer.index.min() or sample == 'Hold')
                continue
            row = features[typ].loc[result['pre']].to_dict()
            assert row['pre'] < day and row['level'] == result['level']
            row.update(settings, **result, instrument=BOND if bond else SPOT, market=typ)
            row.update(local_control(y2, row['pre']))
            ledger.append(row)
            if bond and sample == 'Defence':
                # The independent dealer quote dates stop before the November +20.
                # For two late calendar entries, move the local close back to the
                # event-date mark and D0 forward to the following session.
                for source, quotes, lag in [('DJPPR', dealer, 0), ('IBPA', curve, 0),
                                            ('IBPA clock sensitivity', curve, int(decision.calendar_time >= '18:00'))]:
                    obs = response(quotes, day, True, lag)
                    if obs and not (lag and day < pd.Timestamp('2010-01-01')):
                        comparisons.append(dict(event=day, source=source, shifted_sessions=lag, **obs))
    d = pd.DataFrame(ledger).sort_values(['event', 'instrument']).reset_index(drop=True)
    assert not d.duplicated(['event', 'instrument']).any()
    assert (d.pre < d.event).all() and (d.fx_pre < d.event).all()
    assert d.fx_pre.eq(d.pre).all() or d[d.fx_pre.ne(d.pre)].instrument.eq(BOND).all()
    assert d.id2_date.isna().eq(d.id2_pct.isna()).all()
    assert (d.id2_date.isna() | (d.id2_date <= d.pre)).all()
    assert (d.end60.isna() | d.end60.le(END)).all()
    for h in H:
        assert d[f'end{h}'].isna().equals(d[f'+{h}'].isna())
        assert (d[f'end{h}'].isna() | (d[f'end{h}'] > d.day0)).all()
    save(pd.DataFrame(comparisons), 'curve_checks')
    return d, pd.DataFrame(comparisons)


def calendar_windows(spot, jisdor, php):
    """Entry is the last observed mark strictly before the 22nd, never the 22nd itself."""
    st = states(SPOT, px=spot, local=True)
    result, controls = [], []
    for month in pd.period_range('2005-01', '2025-12', freq='M'):
        day = month.start_time + pd.Timedelta(days=21)
        def outcome(x):
            a = x.index.searchsorted(day)-1
            b = x.index.searchsorted(month.end_time)-1
            assert 0 < a < b and x.index[a] < day <= x.index[b]
            window = 100*(x.iloc[a:b+1]/x.iloc[a]-1)
            return dict(pre=x.index[a], end=x.index[b], sessions=b-a, level=x.iloc[a],
                        final=x.iloc[b], ret=window.iloc[-1], high=window.max(), low=window.min(),
                        high_date=window.idxmax(), low_date=window.idxmin())
        ends = outcome(spot)
        if month.month != 12:
            controls.append(ends)
            continue
        f = ends.pop('ret')
        row = st.loc[ends['pre']].to_dict()
        row.update(ends, event=day, Dec=f, **rupiah_context(spot, st, day))
        x = outcome(php)
        assert x['pre'] == row['pre'] and x['end'] == row['end']
        row.update(php_pct=x['ret'], idr_per_php_pct=100*((1+f/100)/(1+x['ret']/100)-1))
        if jisdor.index.min() < day:
            row.update({'jis_'+k: v for k, v in outcome(jisdor).items()})
        result.append(row)
    assert len(result) == 21 and len(controls) == 231
    save(pd.DataFrame(controls), 'other_months')
    return pd.DataFrame(result), pd.DataFrame(controls)


def choose(d, group='Defence'):
    return d.loc[d.cohort == group].copy()


def subset(d, asset):
    return d.loc[d.instrument == asset].copy()


def first_only(g, h):
    """Greedy comparison with distinct windows. Keep the first, then require a later start."""
    keep, through = [], pd.Timestamp.min
    for i, r in g.sort_values('event').iterrows():
        if r.pre > through and pd.notna(r[f'end{h}']):
            keep.append(i)
            through = r[f'end{h}']
    return g.loc[keep]


def cuts(d):
    """Calendar signs and illustrative round sizes, including empty cells."""
    k = choose(d)
    weak = k.fx_21_pct
    ytd = k.fx_ytd_pct
    groups = {
        'All defensive hikes': k, '21d (0,2]%': k[weak <= 2], '21d >2%': k[weak > 2],
        'YTD >0': k[ytd > 0], 'YTD ≤0': k[ytd <= 0],
        '21d (0,1]%': k[weak <= 1], '21d (1,2]%': k[(weak > 1) & (weak <= 2)],
        'YTD (0,5]%': k[(ytd > 0) & (ytd <= 5)], 'YTD >5%': k[ytd > 5],
        'Hold after weakness': choose(d, 'Hold'), 'Other hikes': choose(d, 'Other hike'),
    }
    for a, mask in [('21d (0,2]%', weak <= 2), ('21d >2%', weak > 2)]:
        for b, condition in [('YTD >0', ytd > 0), ('YTD ≤0', ytd <= 0)]:
            groups[f'{a} and {b}'] = k[mask & condition]
    for h in (5, 21):
        ctrl = k[f'id2_bp{h}']
        groups[f'ID2Y + over {h}'] = k[ctrl > 0]
        groups[f'ID2Y ≤0 over {h}'] = k[ctrl <= 0]
    hold = groups['Hold after weakness']
    for cap in [1, 2]:
        groups[f'Hold 21d (0,{cap}]% and YTD >0'] = hold[(hold.fx_21_pct <= cap) & (hold.fx_ytd_pct > 0)]
    groups['Hike 21d (0,1]% and YTD >0'] = k[(weak <= 1) & (ytd > 0)]
    groups['No 2008'] = k[k.event.dt.year != 2008]
    groups['First non-overlapping'] = k
    return groups


def breakdown(groups):
    data = []
    for label, frame in groups.items():
        for asset in [SPOT, BOND]:
            for h in H:
                part = subset(frame, asset)
                if label == 'First non-overlapping':
                    part = first_only(part, h)
                for origin, field in [('pre', f'+{h}'), ('D0+2', f'from2_to{h}')]:
                    x = part[field].dropna()
                    data.append(dict(group=label, instrument=asset, unit='%' if asset == SPOT else 'bp',
                                     start=origin, through=f'D0+{h}', n=len(x), up=(x>0).sum(),
                                     down=(x<0).sum(), flat=(x==0).sum(), median=x.median(), mean=x.mean(),
                                     q25=x.quantile(.25), q75=x.quantile(.75)))
    save(pd.DataFrame(data), 'breakdown')


def register(d, dec):
    target = choose(d).loc[lambda g: g.event == LATEST].set_index('instrument')
    # The current reference carries only pre-announcement information.
    target = target.drop(columns=['rate_after', 'policy_bp', 'bis_bp', 'context', 'cohort',
                                  'calendar_time', 'source_id', 'day0', 'forecast_sgt', 'forecast_pct'] +
                         [k for k in target if re.fullmatch(r'(?:end|level|from2_to|\+)\d+', k)])
    nearest = {}
    for label, text in [('Defence', 'BI hike after USDIDR rose over the last 21 ECB marks'),
                        ('Other hike', 'BI hike after USDIDR was flat or lower over 21 ECB marks'),
                        ('Hold', 'BI hold after USDIDR rose over 21 ECB marks')]:
        for asset in [SPOT, BOND]:
            panel = subset(choose(d, label), asset).drop(columns='instrument')
            measure = ('USDIDR % at ECB references' if asset == SPOT else
                       '10y yield in bp at local quotes, DJPPR for 2007–09 meetings and IBPA thereafter')
            rule = (f'{text}. {measure}. {RULE} State through the prior mark. '
                    '2y means US Treasury through the preceding US date. '
                    'Reference for all meeting comparisons is the last mark before the 16 Dec 2026 hike.')
            near = record(7, asset, panel, target.loc[asset], FIELDS, rule, label=f'{text} · {asset}')
            if label == 'Defence':
                nearest[asset] = near

    friday = states(SPOT).iloc[-1].copy()
    record(7, SPOT, dec, friday, ['Dec'],
           'USDIDR % from the last ECB mark strictly before 22 Dec through the final ECB mark of December, '
           '2005–25. Each setup includes the entry mark. US 2y control uses the prior US date. '
           'The reference is provisional at Friday 18 Dec 2026, 17:00 NY, including Friday’s US 2y.',
           label='USDIDR · late December')
    return nearest


def plot(d, dec):
    """Keep the meeting and calendar clocks separate."""
    fig = plt.figure(figsize=(9.6, 5.9))
    fig.text(.038, .966, 'Rupiah weakness often persisted after BI tightened',
             ha='left', va='top', size=14, weight='bold')
    fig.text(.038, .91, 'USDIDR up over 21 marks before the decision, 2005–18 Dec 2026. '
             'Medians from the prior mark to each session after D0.', size=9.2, color=GREY)
    alt = '#849aa9'
    labels = ['USDIDR   ·   %', 'Indonesia 10y yield   ·   bp']
    for col, asset in enumerate([SPOT, BOND]):
        ax = fig.add_axes([.067 + col*.485, .546, .409, .26])
        ax.set_title(labels[col], size=10, pad=8)
        offsets = np.arange(len(H))
        ax.axhline(0, color='#b7c6ce', lw=1)
        ax.set_xticks(offsets, [f'+{h}' for h in H])
        ax.set_yticks([])
        ax.spines['bottom'].set_visible(False)
        ax.set_xlim(-.5, 2.5)
        ax.set_ylim((-.13, .90) if col == 0 else (-17, 30))
        for cohort, label, offset, color in [('Defence', 'Hike', -.174, TEAL),
                                             ('Hold', 'Hold', .174, alt)]:
            sample = subset(choose(d, cohort), asset)[FIELDS]
            vals = sample.median().to_numpy()
            ns = sample.count().to_numpy()
            ax.bar(offsets + offset, vals, width=.288, color=color, label=label, zorder=3)
            for j, val in enumerate(vals):
                ax.annotate(fmt(val, 2-col), (offsets[j]+offset, val), xytext=(0, 4 if val >= 0 else -4),
                            textcoords='offset points', va='bottom' if val >= 0 else 'top',
                            ha='center', fontsize=9, weight='bold', color=TEAL if color == TEAL else GREY)
                ax.annotate(f'n={ns[j]}', (offsets[j]+offset, 0), xycoords=('data', 'axes fraction'),
                            xytext=(0, -1), textcoords='offset points', va='top',
                            ha='center', fontsize=7.5, color=GREY)
        ax.tick_params(axis='x', pad=12, labelsize=9)
        if col == 1:
            ax.legend(ncols=2, bbox_to_anchor=(1.015, 1.22), loc='upper right',
                      columnspacing=1, handlelength=1.2, handletextpad=.45, fontsize=9)

    down = int((dec.Dec < 0).sum())
    fig.text(.038, .414, f'Late December   ·   USDIDR fell in {down} of {len(dec)} years',
             weight='bold', fontsize=11.2)
    fig.text(.038, .374, 'Last ECB reference before 22 December to final December reference. '
             'Dots show the highest change from entry, including entry.', fontsize=9, color=GREY)
    ax = fig.add_axes([.076, .13, .892, .215])
    years = dec.event.dt.year.to_numpy()
    ax.bar(years, dec.Dec, color=[TEAL if v < 0 else BRICK for v in dec.Dec], width=.60, zorder=2)
    ax.axhline(0, color=GREY, lw=.9)
    ax.vlines(years, 0, dec.high, lw=1, color=NAVY)
    ax.scatter(years, dec.high, color=NAVY, marker='o', s=11, zorder=3)
    ax.set_xticks(years, [f'’{y%100:02d}' for y in years], fontsize=8.5)
    ax.set_xlim(years[0]-.6, years[-1]+.6)
    ax.set_ylim(-1.68, 2.3)
    ax.set_yticks([-1, 0, 1, 2], ['−1%', '0', '+1%', '+2%'], fontsize=8.5)
    ax.grid(axis='y')
    ax.spines['bottom'].set_visible(False)
    ax.text(2025.35, 1.85, f'Median finish   {fmt(dec.Dec.median())}%', color=TEAL,
            ha='right', va='center', weight='bold', fontsize=9.5, backgroundcolor='white')
    finish(fig, 7, 'D0 is the announcement date. Windows overlap. The 10y uses DJPPR for 2007–09, then IBPA. '
           'No earlier December hike met the FX condition.')


def cell(g, asset, fields=FIELDS, distinct=False):
    panel = subset(g, asset)
    if distinct:
        x = pd.DataFrame({f'+{h}': first_only(panel, h)[f'+{h}'] for h in H})
    else:
        x = panel[list(fields)]
    ns = x.count().to_list()
    medians = [fmt(value, 2 if asset == SPOT else 1) for value in x.median()]
    if len(set(ns)) == 1:
        return ' / '.join(medians) + f' ({ns[0]})'
    return ' / '.join(f'{m} ({n})' for m, n in zip(medians, ns))


def outcomes(groups, labels, fields=FIELDS):
    heads = ['USDIDR into the meeting', 'USDIDR %', '10y bp']
    return table(heads, [[label, cell(groups[key], SPOT, fields), cell(groups[key], BOND, fields)]
                         for key, label in labels])


def count_move(g, asset, field, digits=2):
    v = subset(g, asset)[field].dropna()
    return f'{fmt(v.median(), digits)} ({int(v.gt(0).sum())}/{len(v)} up)'


def both(g, field):
    return [count_move(g, SPOT, field), count_move(g, BOND, field, 1)]


def iso(d):
    return str(d.date())


def evidence(d, groups, nearest, dec, controls, comp, overlap, bis_test, positions, fix, cross):
    """Show the dates, coverage and adverse paths behind the short PM section."""
    k = groups['All defensive hikes']
    fx, bond = (subset(k, a).set_index('event') for a in [SPOT, BOND])
    last, long_end = fx.loc[LATEST], bond.loc[LATEST]
    friday = price(SPOT).iloc[-1]
    high = cross.loc['2026-12'].idxmax()
    spot_gap = 100*(friday/cross.loc[END]-1)
    f21, st, close = positions.iloc[-22], positions.iloc[-1], cross.loc[END]
    def cohort_cell(key, asset):
        return cell(groups[key], asset, distinct=(key == 'First non-overlapping'))
    assert st.name == LATEST and cross.index[-21] == pd.Timestamp('2026-11-20')
    same_ytd = dec[(dec.fx_ytd_pct > 0) & (dec.m > 0)]
    local = dec.dropna(subset=['jis_ret'])
    diff = local.loc[local.Dec.lt(0) != local.jis_ret.lt(0)]
    paired = comp.pivot(index='event', columns='source', values='+20').dropna()
    agree = int((np.sign(paired.IBPA) == np.sign(paired.DJPPR)).sum())
    scen = ['All defensive hikes', '21d (0,2]% and YTD >0', 'Hold 21d (0,2]% and YTD >0',
            'Hike 21d (0,1]% and YTD >0', 'Hold 21d (0,1]% and YTD >0', '21d >2%']
    labels = ['All hikes after weakness', 'Hike · USDIDR up ≤2% and up YTD',
              'Hold · USDIDR up ≤2% and up YTD', 'Hike · USDIDR up ≤1% and up YTD',
              'Hold · USDIDR up ≤1% and up YTD', 'Hike · USDIDR up >2%']
    prior = ['USDIDR 21 marks to prior close', 'FX %', '10y bp', 'FX % from +2', '10y bp from +2']
    cases = [[label, *both(groups[key], '+20'), *both(groups[key], 'from2_to20')]
             for label, key in zip(labels, scen)]
    lines = [
        '# Indonesia · what the 16 December decision leaves open',
        '[Scan](../stands_out.md) · [Pre-event states and nearest cases](t07_states.md) · '
        '[Event and seasonal dates](t07_events.csv) · [Subgroups](t07_breakdown.csv) · '
        '[Curve comparisons](t07_curve_checks.csv) · [Receipts](t07_sources.csv)',
        '## The live decision',
        f'- **Expectations were split.** BI raised {int(last.policy_bp)} bp from {last.rate_before:.2f}% '
        f'to {last.rate_after:.2f}% on 16 Dec 2026 to support the rupiah, per Reuters. '
        f'FXStreet showed {last.forecast_pct:.2f}% at {last.forecast_sgt} SGT, before the decision. '
        'The 15 Dec briefing citing Kontan had Danamon at +25 bp and BSI at unchanged. '
        'A 17 Dec summary of the Bisnis Indonesia Group poll put 4 of 7 at unchanged and 3 at +25 bp. '
        'Both are secondary accounts. The 07:31 SGT Capital Futures snapshot had no forecast. '
        'Sina and WallstreetCN disagreed on whether the hike surprised. The calendar gives no measure of what was priced in swaps.\n'
        f'- **Foreign holdings.** Non-residents held Rp{st.foreign:,.2f}tn of tradable rupiah SBN '
        f'({st.foreign_share:.2f}%) on {iso(st.name)}, versus Rp{f21.foreign:,.2f}tn '
        f'({f21.foreign_share:.2f}%) on {iso(f21.name)}, 21 observations earlier. These DJPPR stock '
        'snapshots give no direct measure of hedges or leveraged FX positions. Neither asset has a '
        'corresponding CFTC series in the [financial futures archives](market_sources.csv).\n'
        f'- **Before the decision.** From {iso(last.m_start)} to {iso(last.pre)}, 21 marks, USDIDR '
        f'{fmt(last.m)}%, IBPA 2y {fmt(long_end.id2_bp21, 1)} bp and 10y {fmt(long_end.m, 1)} bp. '
        f'USDIDR was {fmt(last.fx_ytd_pct)}% from {iso(last.ytd_start)}. Both the currency pair and yield '
        'were above their 50- and 200-session means. Both realised volatilities were below their trailing medians.',
        'Marks through Friday 18 Dec 2026. D0 was 16 Dec. No +5 window had finished for this meeting.',
        table(['Series', '15 Dec', '16 Dec', '18 Dec', '15 to 18 Dec'],
              [['ECB USDIDR', f'{last.level:,.2f}', f'{last.level0:,.2f}', f'{close:,.2f}',
                fmt(last['+2'], 3)+'%'],
               ['BI JISDOR', *[f'{fix.at[t]:,.0f}' for t in [last.pre, LATEST, END]],
                fmt((fix.at[END]/fix.at[last.pre]-1)*100, 3)+'%'],
               ['IBPA 10y', f'{long_end.level:.4f}%', f'{long_end.level0:.4f}%',
                f'{long_end.level2:.4f}%', fmt(long_end['+2'])+' bp']]),
        f'The Yahoo USDIDR indication at 17:00 NY on 18 Dec was **{friday:,.0f}**, '
        f'{fmt(spot_gap)}% versus that day’s ECB cross. The gap across marks exceeds the median '
        'late-December move below. Compare like marks before attaching weight to the apparent rebound in IDR.',
        '## Timing the exposure',
        f'{len(fx)} of {len(subset(d[d.policy_bp > 0], SPOT))} hikes from July 2005 to 18 Dec 2026 '
        'followed a rise in USDIDR over 21 ECB marks. This observable condition is a proxy for '
        'pressure on IDR. BI may also have been responding to inflation or global policy.',
        'Each cell shows the median and the count higher over the number observed. The first two outcomes '
        'start on the last mark strictly before D0. The next two start on D0+2, where Friday sits. '
        'All four end on D0+20 on each instrument’s calendar. The groups use only prior FX moves '
        'and the policy decision.',
        table(prior, cases),
        'The 1% and 2% cuts are illustrative. For a 21-mark rise of up to 1% and a gain YTD, '
        'the two prior-mark FX medians converge. Those four hikes provide little support for '
        'extrapolating the wider group’s dollar gains. '
        'There was no other qualifying December hike. The November 2026 +20 endpoint is the December decision itself.',
        '### Pre-decision USDIDR and YTD together',
        'Medians (n) from the preceding mark to D0+5 / +20 / +60, using all hikes after a rise over '
        '21 ECB marks. YTD starts at the previous calendar year’s final ECB mark. Both cases with a '
        'negative YTD move occurred in 2008.',
        outcomes(groups, [(f'{a} and {b}', f'{l} · {b}') for a, l in [('21d (0,2]%', 'Up ≤2%'),
                         ('21d >2%', 'Up >2%')] for b in ('YTD >0', 'YTD ≤0')]),
        '### Concentration and rate controls',
        'Same prior mark to D0+5 / +20 / +60, medians (n). For distinct windows, keep the earliest '
        'hike and require the next prior mark to come strictly after its endpoint. Recompute by asset '
        'and horizon. US 2y history drives the standard splits. Local IBPA 2y comparisons use only '
        'available 5- or 21-session changes as of the asset’s prior mark.',
        table(['Defensive hikes', 'USDIDR %', '10y bp'],
              [[tag, cohort_cell(key, SPOT), cohort_cell(key, BOND)] for key, tag in
               [('First non-overlapping', 'Distinct windows'), ('No 2008', 'Excluding 2008'),
                ('ID2Y + over 5', 'ID 2y up over 5'), ('ID2Y ≤0 over 5', 'ID 2y flat/down over 5'),
                ('ID2Y + over 21', 'ID 2y up over 21'), ('ID2Y ≤0 over 21', 'ID 2y flat/down over 21')]]),
        'Seven nearest complete defensive hikes per asset, referenced to **15 Dec 2026**. '
        'The ranking uses that asset’s own prior state with US 2y changes and a dollar control. '
        'The sets can differ. [Dates and distances](t07_nearest.csv).',
        table(['Prior mark to D0+5 / +20 / +60', 'Median', 'Higher at +20', 'Distinct years'],
              [[name, ' / '.join(fmt(v, digits) for v in nearest[asset][FIELDS].median()),
                f"{(nearest[asset]['+20']>0).sum()}/{len(nearest[asset])}", nearest[asset].event.dt.year.nunique()]
               for name, asset, digits in [('USDIDR %', SPOT, 2), ('10y bp', BOND, 1)]]),
        '## The calendar and its risks',
        'Each year starts at the last reference **strictly before 22 December** and ends at the last '
        'reference in December on the named calendar. The 2005–25 ECB observations span '
        f'{int(dec.sessions.min())}–{int(dec.sessions.max())} sessions. The 2026 entry is still ahead '
        'as of the Friday cutoff.',
    ]
    stats = [('ECB · 2005–25', dec.Dec), ('ECB · up over 21 marks and YTD', same_ytd.Dec),
             ('ECB · 2013–25', local.Dec), ('JISDOR · 2013–25', local.jis_ret),
             ('IDR per PHP · same ECB dates 2005–25', dec.idr_per_php_pct)]
    lines += [
        table(['Reference and window', 'Median %', 'Lower / n', '25th to 75th %'],
              [[name, fmt(s.median()), f'{(s<0).sum()}/{len(s)}',
                f'{fmt(s.quantile(.25))} to {fmt(s.quantile(.75))}'] for name, s in stats]),
        f'- Over the same [pre-22nd to month-end rule](t07_other_months.csv) in January–November '
        f'2005–25, USDIDR fell in {int((controls.ret < 0).sum())}/{len(controls)} windows, median '
        f'{fmt(controls.ret.median())}%. The December result was less distinctive versus PHP. '
        f'JISDOR and ECB had opposite signs in {len(diff)}/{len(local)} matched Decembers '
        f'({", ".join(diff.event.dt.year.astype(str))}).\n'
        f'- **Path risk.** For the {len(dec)} ECB December windows, the 75th percentile of the '
        f'highest move above entry was {fmt(dec.high.quantile(.75))}% and the maximum was '
        f'{fmt(dec.high.max())}% ({dec.loc[dec.high.idxmax(), "high_date"].date()}). '
        f'{int(dec.high.ge(.5).sum())}/{len(dec)} rose at least 0.5% on the way. Daily marks '
        'cannot estimate intraday barrier touches.\n'
        '- **Mechanism.** Holiday liquidity can magnify conversions. Reuters described rupiah '
        'strength amid a holiday lull on 24 Dec 2021 (v7 attributed headline 33674ac6f84348f8). '
        'Recurring flow story unknown.\n'
        f'- **Expression.** Consider a year-end USDIDR put spread only on a rebound toward '
        f'{close:,.2f}, Friday’s ECB mark. For a spot-ATM strike against a strike 0.50% below, '
        f'the pre-22 Dec to month-end median fall implies {abs(dec.Dec.median())*100:.1f} bp gross '
        f'on spot notional. For net reward equal to premium at that outcome, the premium ceiling is '
        f'{abs(dec.Dec.median())*50:.1f} bp. This is illustrative payoff arithmetic before costs, '
        'settlement basis or carry. No premium was observed. '
        f'An ECB mark above the 1–18 Dec high of {cross.loc[high]:,.2f} on {iso(high)} would '
        'invalidate the tactical fade. I would keep duration light given the +20 repricing. '
        f'On 21 Dec the 21-mark comparison turns non-positive at or below {cross.iloc[-21]:,.2f} '
        f'(the {iso(cross.index[-21])} ECB cross).',
        '## Source and clock checks',
        '- The BI Rate record starts in July 2005. Use the public IDN announcement compilation '
        'through October 2026. Its 30 Aug 2005 unscheduled +75 bp and 6 Sep +50 bp appear together '
        'as +125 bp on 6 Sep in BIS. The 9 Aug 2005 date has uncertain timing and falls outside '
        'the weak-rupiah group. BIS reverted to 7.50% on 25 Nov 2014 and back to 7.75% on 1 Dec. '
        'The announcement and independent calendar histories support a single +25 bp hike on '
        '18 Nov in that interval. Exclude the 19 Aug 2016 benchmark transition from the holds. '
        'The separate economic calendar confirms the size and day of 18 hikes in 2014, 2018, '
        '2022, 2023, 2024 and through June 2026. Capital Futures supplies 18 Nov and 16 Dec '
        '2026. BIS ends 15 Dec.\n'
        f'- Returns use the 14:15 Central European ECB reference cross. BIS daily USDIDR agrees '
        f'to within 0.00001 rupiah over {len(bis_test):,} shared marks from {iso(bis_test.index.min())} '
        f'through {iso(bis_test.index.max())}. They may share an input. The BI JISDOR comparison '
        'uses its own local dates. Holds and hikes differ in stress, calendar and policy backdrop. '
        'Neither comparison identifies a causal effect.\n'
        '- The 10y uses daily DJPPR primary-dealer benchmark yields from 20 Mar 2007 for 2007–09 '
        'decisions. The two qualifying 2005 hikes have no yield outcome. For later meetings use the '
        'IBPA IDR government yield, available from 6 Oct 2008. No event window mixes sources. '
        'Long gaps between local marks are left unfilled. The IBPA series uses dated rows K:L in '
        'update10june2025, then daily PHEI workbooks from 23 Oct 2023. '
        f'The {len(overlap)} shared dates match within {overlap.max():.3f} bp. One identical duplicate '
        'is removed. The 3 Dec 2026 PHEI PDF’s previous column gives 2 Dec 2y and 10y yields of '
        '7.1012% and 7.7817%, and DJPPR confirms a trading day.\n'
        f'- On {len(paired)} common defensive hikes, prior mark to D0+20, median 10y changes '
        f'were {fmt(paired.IBPA.median(), 1)} bp on IBPA and {fmt(paired.DJPPR.median(), 1)} bp '
        f'on DJPPR, with the same direction {agree}/{len(paired)} times. Intraday publication '
        'and quote cutoffs are uncertain. Treating the two late calendar observations on '
        '18 Nov 2014 and 17 May 2018 as post-close, with the same date as the prior local mark '
        'and the next session as D0, gives an IBPA median of '
        f'{fmt(paired["IBPA clock sensitivity"].median(), 1)} bp over that same set (n={len(paired)}).',
    ]
    (CODE / 't07_bi.md').write_text('\n\n'.join(lines) + '\n')


def writeup(d, groups, dec, cross):
    k = choose(d)
    fx = subset(k, SPOT)
    bond = subset(k, BOND)
    live, rates = fx.iloc[-1], bond.iloc[-1]
    assert live.event == rates.event == LATEST
    assert len(fx) == 27 and len(bond) == 25
    assert not (fx.event.lt(LATEST) & fx.event.dt.month.eq(12)).any()
    assert fx.end20.iloc[-2] == bond.end20.iloc[-2] == LATEST
    assert fx[FIELDS].count().to_list() == [26, 26, 25]
    assert bond[FIELDS].count().to_list() == [24, 24, 23]
    assert int(fx['+20'].gt(0).sum()) == 17
    assert len(dec) == 21 and (dec.Dec < 0).sum() == 18
    assert (dec.idr_per_php_pct < 0).sum() == 11
    now = price(SPOT).iloc[-1]
    summary = outcomes(groups, [
        ('All defensive hikes', 'Hike · up over 21'),
        ('21d (0,2]%', '↳ Up ≤2%'),
        ('21d >2%', '↳ Up >2%'),
        ('YTD >0', '↳ Also up YTD'),
        ('YTD ≤0', '↳ Flat/down YTD · 2008 only'),
        ('Other hikes', 'Hike · flat/down over 21'),
        ('Hold after weakness', 'Hold · up over 21'),
    ])
    headline = (f'USDIDR fell {int((dec.Dec < 0).sum())}/{len(dec)} from the last ECB mark before '
                f'22 Dec to the final December mark in 2005–25, median {fmt(dec.Dec.median())}%.')
    caveat = (f'No earlier December hike qualified. After 21-mark IDR weakness, USDIDR rose '
              f'{int(fx["+20"].gt(0).sum())}/{fx["+20"].count()} from the pre-hike mark to D0+20. '
              'Windows overlap.')
    body = (
        f'**Keep any long IDR trade short-dated.** {headline} '
        f'IDR beat PHP in only {int((dec.idr_per_php_pct < 0).sum())}/{len(dec)}. '
        'Holiday liquidity may amplify flows. Reuters described a lull on 24 Dec 2021. '
        'Directional story unknown.\n\n'
        f'**BI raised {int(live.policy_bp)} bp to {live.rate_after:.2f}% on 16 Dec** '
        f'against {live.forecast_pct:.2f}% FXStreet consensus at {live.forecast_sgt[-5:]} SGT. '
        f'USDIDR was {fmt(live.m)}% over 21 marks to 15 Dec and {fmt(live.fx_ytd_pct)}% YTD. '
        f'From 15 to 18 Dec the ECB cross moved {fmt(live["+2"])}% and the 10y '
        f'{fmt(rates["+2"], 1)} bp. Friday’s NY indication of {now:,.0f} was '
        f'{abs((now/cross.at[END]-1)*100):.2f}% below the ECB mark, exceeding the median seasonal move.\n\n'
        'Medians (n), July 2005–18 Dec 2026. Last mark before BI to +5 / +20 / +60 sessions '
        'after the announcement date, using ECB FX and local 10y calendars. YTD starts at the '
        'previous December’s final mark.\n\n'
        f'{summary}\n\n{caveat} '
        '[Positioning, poll, local fixes and path risk](code/t07_bi.md) · [Sources](code/t07_sources.csv)')
    wanted = [
        'Daily 10y yields for the two qualifying 2005 hikes, older local 2y history and precise '
        'release clocks. Stooq 10yidy.b returned 404. Direct BI, PHEI and DJPPR history and '
        'the original BIG poll are outside the allowlist. Public mirrors used.'
    ]
    publish(7, 'Bank Indonesia hikes during rupiah weakness', body, headline, len(dec),
            caveat, [SPOT, BOND], wanted=wanted)


def main():
    acquire()
    calendar = dated_calendar()
    check_reports()
    dealer, positions, fix, cross, bis_test = other_inputs()
    curve, y2, overlap = ibpa()
    d, comp = build_events(calendar, cross, dealer, curve, y2)
    dec, controls = calendar_windows(cross, fix, price('USDPHP'))
    groups = cuts(d)
    breakdown(groups)
    near = register(d, dec)
    evidence(d, groups, near, dec, controls, comp, overlap, bis_test, positions, fix, cross)
    plot(d, dec)
    writeup(d, groups, dec, cross)


if __name__ == '__main__':
    main()
