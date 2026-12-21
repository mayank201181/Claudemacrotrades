"""Tuesday 22 December releases. Rebuild after sources.py, markets.py and curves.py.

Inputs in t12_sources.csv. Read-only annual indices and policy text are verified
separately from changeable HTML menus. Dated manual annotations in t12_tilts.csv
are checked in the RBA's policy section, independently of FX outcomes.
"""
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from zipfile import ZipFile

from lxml import html
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import requests

from common import (BRICK, GREY, INK, NAVY, TEAL, finish, fmt, price, publish,
                    record, states, table)
from sources import CACHE, CODE, END, OUTPUT, WORK, verify

ROOT = WORK / 't12'
H = ['D0', '+5']
UK = ['EURGBP', 'GBPUSD', 'UK2Y']
ID = '12'
DAY = '2026-12-22'
HOSTS = {'www.rba.gov.au', 'www.bankofengland.co.uk', 'raw.githubusercontent.com',
         'api.github.com', 'sdmx.oecd.org'}


def save(name, data):
    data.to_csv(CODE / f't12_{name}.csv', index=False, date_format='%Y-%m-%d',
                float_format='%.10g', lineterminator='\n')


def load():
    verify()
    ROOT.mkdir(exist_ok=True, parents=True)
    receipt = pd.read_csv(CODE / 't12_sources.csv').set_index('file', verify_integrity=True)

    def download(pair):
        name, r = pair
        u = urlsplit(r.url)
        assert Path(name).name == name and u.scheme == 'https' and u.hostname in HOSTS
        dest = ROOT / name
        if not dest.exists():
            rep = requests.get(r.url, timeout=100, allow_redirects=False,
                               headers={'User-Agent': 'D07-public-research/1.0'})
            if rep.status_code != 200:
                raise ValueError(f'{name} HTTP {rep.status_code}. Restore the dated input.')
            dest.write_bytes(rep.content)
        if sha256(dest.read_bytes()).hexdigest() != r.sha256:
            # Mutable official pages are checked on selected fields and normalized
            # policy-section hashes below. GitHub data are pinned to exact revisions.
            if u.hostname == 'raw.githubusercontent.com':
                raise ValueError(f'Changed mirror payload {name}')
            print(f'Changed official payload {name}. Verifying selected data.')

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(download, receipt.iterrows()))
    return receipt


def doc(name):
    return html.fromstring((ROOT / name).read_bytes())


def text(node):
    return ' '.join(node.text_content().split())


def data(name):
    return json.loads((ROOT / name).read_bytes())


def calendar():
    # Unknown upstream vendor. Only accept named quarterly rows, plus the
    # older archive's monthly cadence before it included quarter labels.
    rows = []
    for y in range(2008, 2027):
        with (ROOT / f'xau{y}.csv').open(encoding='utf-8-sig') as f:
            for r in csv.DictReader(f):
                cur, name = r['Cur.'], r['Event']
                if ((cur == 'GBP' and name.startswith(('GDP (QoQ)', 'Current Account'))) or
                        (cur == 'AUD' and name == 'RBA Meeting Minutes')):
                    rows.append(r)
    x = pd.DataFrame(rows)
    x['date'] = pd.to_datetime(x.Date)
    return x.sort_values('date')


def capital(file, fid):
    c = data(file)
    assert c['timezone'] == 'Asia/Taipei'
    r, = [a for a in c['items'] if a['id'] == 'capital:' + str(fid)]
    assert r['title'].startswith('英國') and 'GDP季率' in r['title']
    return r


def num(t):
    return float(t.replace('%', '').strip())


def uk_revisions(cal):
    o = pd.read_csv(ROOT / 'uk_revisions.csv')
    assert o.REF_AREA.eq('GBR').all() and o.MEASURE.eq('B1GQ_Q').all()
    assert o.UNIT_MEASURE.eq('XDC').all() and o.UNIT_MULT.eq(0).all()
    # Within each vintage recompute BOTH levels before moving to the next
    # monthly edition. This is a check on printed rates, never a latest series.
    z = o.pivot(index='TIME_PERIOD', columns='EDITION', values='OBS_VALUE')
    z.index = pd.PeriodIndex(z.index, freq='Q')
    z.columns = pd.PeriodIndex(z.columns.astype(str), freq='M')
    g = z.pct_change(fill_method=None).mul(100)
    ca = cal[cal.Event.str.startswith('Current Account')]
    x = cal[cal.Event.str.startswith('GDP (QoQ)')].copy()
    x = x[x.date.lt('2014-07-01') | x.Event.str.contains(r'\(Q[1-4]\)')]

    def read_one(q, when):
        row, = x.loc[when].itertuples()
        if row.date >= pd.Timestamp('2014-07-01'):
            assert f'(Q{q.quarter})' in row.Event
        return row

    out = []
    late = {'2010Q1': '2010-07-12', '2011Q2': '2011-10-05'}
    for q in pd.period_range('2007Q4', '2026Q2', freq='Q'):
        m = q.asfreq('M', 'end') + 3
        old, new = float(g.at[q, m]), float(g.at[q, m+1])
        if str(q) == '2026Q2':
            # Two timestamped snapshots from the same calendar.
            v = capital('fin_08-14.json', 1174534)
            f = capital('fin_09-30.json', 1184885)
            assert '第二季度' in v['title'] and '初值' in v['title']
            assert '第二季度' in f['title'] and '終值' in f['title']
            prior, vintage = num(v['actual']), v['date']
            final, archived, t = num(f['actual']), num(f['forecast']), f['time']
            date = pd.Timestamp(f['date'])
            assert date == pd.Timestamp('2026-09-30') and prior == .4 and final == .5
            assert 'UK GDP had increased by 0.4% in 2026 Q2' in text(doc('boe-mpc-0926.html'))
            current = any(item['country'] == '英國' and '經常帳' in item['title']
                          and item['datetime'] == f['datetime']
                          for item in data('fin_09-30.json')['items'])
            source = 'Capital 1174534 / 1184885'
        else:
            target = (x.Date.eq(late[str(q)]) if str(q) in late else
                      (x.date.dt.to_period('M').eq(m) & x.date.dt.day.ge(20)))
            f = read_one(q, target)
            date, t, final, archived = f.date, f.Time, num(f.Actual), num(f.Forecast)
            source = f'xau{date.year}.csv'
            current = bool((ca.date.eq(date) & ca.Time.eq(t)).any())
            if str(q) == '2008Q1':
                # Missing May release day. The May OECD vintage for the same
                # quarter gives +0.4, as does the June edition before the final.
                prior, vintage = round(g.at[q, m-1], 1), str(m-1)
                assert prior == .4 and not x.date.dt.to_period('M').eq(m-1).any()
                source = 'OECD May 2008 / xau2008.csv'
            else:
                v = read_one(q, x.date.dt.to_period('M').eq(m-1))
                assert 0 < (date-v.date).days <= 65
                prior, vintage = num(v.Actual), v.Date
        assert pd.notna(old) and pd.notna(new)
        assert date <= END and date.dayofweek < 5
        out.append(dict(quarter=str(q), event=date, clock_sgt=t, vintage=vintage,
                        prior_qoq=prior, final_qoq=final, revision_pp=round(final-prior, 1),
                        archived_fc=archived, surprise_pp=round(final-archived, 1),
                        prior_check_edition=str(m), prior_check=old, prior_diff=round(old, 1) != prior,
                        next_edition=str(m+1),
                        next_check=new, next_diff=round(new, 1) != final,
                        current_account_row=current, source=source))
    panel = pd.DataFrame(out)
    assert panel.event.is_unique and panel.event.is_monotonic_increasing and len(panel) == 75
    assert panel.loc[panel.prior_diff, 'quarter'].tolist() == ['2012Q2']
    assert panel.loc[panel.next_diff, 'quarter'].tolist() == ['2014Q3', '2016Q1']
    assert round(g.at[pd.Period('2026Q3'), pd.Period('2026-12')], 1) == .7
    save('uk', panel)
    return panel


def sections(p):
    """Use only board deliberations and decisions, excluding market pricing sections."""
    block, items = None, {'policy': [], 'decision': []}
    for node in p.xpath('//*[self::h2 or self::h3 or self::p or self::li]'):
        t = text(node)
        if node.tag in ['h2', 'h3']:
            if 'consideration' in t.lower() and 'monetary' in t.lower():
                block = 'policy'
            elif t.lower() in ('the decision', 'decision'):
                block = 'decision'
            elif t.lower().startswith(('sign up', 'more on the', 'footnote', 'further information')):
                block = None
        elif block and t:
            items[block].append(t)
    assert items['policy'] and items['decision']
    return ' '.join(items['policy']), ' '.join(items['decision'])


def action(s):
    # Stop at the first sentence. A subsequent no-hike commitment in the
    # pandemic package must not be misread as an actual rate increase.
    s = s.split('. ')[0]
    if re.search(r'(?:increase|raise) the cash rate', s):
        return 'hike'
    if re.search(r'(?:lower|reduce) the cash rate|a reduction in the (?:target for the )?cash rate', s):
        return 'cut'
    assert re.search(r'cash rate(?: target)? unchanged|maintain the cash rate|reaffirmed', s)
    return 'hold'


def times_2026():
    schedule = {}
    for a in doc('rba-calendar.html').xpath('//article'):
        if re.search(r'Minutes of the \w+ 2026 Monetary Policy', text(a)):
            t = pd.Timestamp(str(a.xpath('.//time[@datetime]/@datetime')[0])).tz_convert('Asia/Singapore')
            schedule[t.strftime('%Y-%m-%d')] = t.strftime('%H:%M')
    assert schedule[DAY] == '08:30' and len(schedule) == 8
    return schedule


def rba_minutes(cal, receipts):
    schedule = times_2026()
    manual = pd.read_csv(CODE / 't12_tilts.csv').set_index('meeting', verify_integrity=True)
    archive = cal[cal.Event.eq('RBA Meeting Minutes')].set_index('Date', verify_integrity=True)
    result = []
    for year in range(2008, 2027):
        index = doc(f'rba-{year}.html')
        assert 'two weeks after each meeting' in text(index)
        for a in index.xpath('//a[contains(@href, "rba-board-minutes/")]'):
            path = a.get('href')
            if not path.endswith('.html'):
                continue
            m = pd.Timestamp(text(a))
            if m > pd.Timestamp('2026-11-03'):
                continue
            meeting = m.strftime('%Y-%m-%d')
            name = f'minutes-{meeting}.html'
            row = receipts.loc[name]
            assert row.url == 'https://www.rba.gov.au' + path and year == m.year
            p = doc(name)
            dc = p.xpath('//meta[@name="dc.date"]/@content')[0]
            # Exception for the 18 Mar 2020 extraordinary Wednesday meeting.
            # Release on Tuesday 31 Mar per official metadata.
            event = m + pd.Timedelta(days=13 if meeting == '2020-03-18' else 14)
            date = event.strftime('%Y-%m-%d')
            assert event.dayofweek == 1 and event <= END
            observed = archive.loc[date, 'Time'] if date in archive.index else None
            assert dc == date or (observed is not None and meeting != '2020-03-18')
            # Historical release-day clock is all we trade. Store any intraday
            # discrepancies instead of manufacturing missing historical times.
            standard = (event + pd.Timedelta(hours=11, minutes=30)).tz_localize(
                'Australia/Sydney').tz_convert('Asia/Singapore').strftime('%H:%M')
            if year == 2026:
                assert (schedule[date] != standard) == (date == '2026-03-31')
            policy, decision = sections(p)
            assert sha256((policy+' '+decision).encode()).hexdigest() == row.policy_sha256, name
            move = action(decision)
            if meeting in manual.index:
                assert move == 'hold'
                tag, basis, phrase = manual.loc[meeting].tolist()
                assert phrase in policy.lower(), meeting
            elif move == 'hold':
                tag, basis = 'neutral', 'no one-sided call'
            else:
                # Already-public move is never passed off as new information.
                tag, basis = {'hike':'hawk', 'cut':'dove'}[move], 'decision'
            result.append(dict(meeting=m, event=event, dc_date=dc, dc_agrees=dc == date,
                               archive_sgt=observed, standard_sgt=standard,
                               official_2026_sgt=schedule.get(date), action=move,
                               tag=tag, basis=basis, source=name))
    panel = pd.DataFrame(result).sort_values('event').reset_index(drop=True)
    assert len(panel) == 200 and panel.event.is_unique and panel.dc_agrees.sum() == 181
    assert panel.action.value_counts().to_dict() == dict(hold=146, hike=27, cut=27)
    assert panel.archive_sgt.notna().sum() == 186
    assert panel.loc[panel.archive_sgt.notna() & panel.archive_sgt.ne(panel.standard_sgt),
                     'event'].dt.strftime('%Y-%m-%d').tolist() == ['2017-04-18', '2021-10-19']
    assert set(archive.index) - set(panel.event.dt.strftime('%Y-%m-%d')) == {'2015-11-06'}
    assert set(manual.index).issubset(panel.meeting.dt.strftime('%Y-%m-%d'))
    save('rba', panel)
    return panel


def history(asset, panel):
    local = asset == 'UK2Y'
    name2 = 'AU2Y' if asset == 'AUDUSD' else 'UK2Y'
    x = (price('EURUSD') / price('GBPUSD')).dropna() if asset == 'EURGBP' else price(asset)
    s = states(asset, px=x, y2=price(name2), kind='yield' if local else 'price', local=local)
    event = pd.DatetimeIndex(panel.event)
    i = x.index.get_indexer(event)
    assert (i > 0).all() and (i + 5 < len(s)).all(), (asset, event[i <= 0])
    rows = s.iloc[i-1].reset_index(drop=True)
    rows['event'] = event
    rows['end5'] = x.index[i+5]
    rows['level0'], rows['level5'] = x.iloc[i].values, x.iloc[i+5].values
    assert rows.pre.lt(rows.event).all() and (rows.event-rows.pre).dt.days.le(5).all()
    assert (rows.end5-rows.event).dt.days.between(5, 14).all()
    for h, col in zip(H, ('level0', 'level5')):
        end = rows[col]
        rows[h] = (100 * (end-rows.level if local else end/rows.level - 1)).round(10)
    rows['curve'] = name2
    if asset in UK:
        fields = ['event','quarter','prior_qoq','final_qoq','revision_pp','surprise_pp']
        rows = rows.merge(panel[fields], on='event', validate='one_to_one')
        rows['context'] = rows.revision_pp.apply(lambda r: f'{fmt(r,1)} pp')
    else:
        fields = ['event','meeting','action','tag','basis']
        rows = rows.merge(panel[fields], on='event', validate='one_to_one')
        rows['context'] = rows.action + ' · ' + rows.tag
    return rows, s.iloc[-1].copy()


def prior_groups(z):
    return [('all', z), ('up', z[z.w > 0]), ('down', z[z.w < 0]), ('flat', z[z.w == 0])]


def slope(z, x, h):
    if z[x].nunique() < 2:
        return np.nan
    # OLS with an intercept. One signed unit is a positive 0.1pp revision.
    u = z[x].to_numpy()*10
    u -= u.mean()
    return float(u @ z[h].to_numpy() / (u @ u))


def revision_table(panels, ledger):
    out = []
    for name in UK:
        d = panels[name]
        clean = ledger[~(ledger.next_diff | ledger.prior_diff) &
                       ledger.vintage.str.len().eq(10)]
        subset = (('all finals', d),
                  ('OECD matches and daily prior', d[d.event.isin(clean.event)]),
                  ('nonzero', d[d.revision_pp != 0]),
                  ('within 0.1pp incl zero', d[d.revision_pp.abs() <= .1]),
                  ('exactly 0.1pp either way', d[d.revision_pp.abs() == .1]),
                  ('release years outside 2020-21', d[~d.event.dt.year.isin([2020, 2021])]),
                  ('calendar surprise', d))
        for sample, frame in subset:
            x = 'surprise_pp' if sample == 'calendar surprise' else 'revision_pp'
            for group, z in prior_groups(frame):
                v = z[x]
                weights = (v-v.mean())**2
                largest = float(weights.max()/weights.sum()) if weights.sum() else np.nan
                for h, end in zip(H, ['event','end5']):
                    vals = z[h]
                    out.append(dict(asset=name, sample=sample, prior5=group, horizon=h,
                                    first_pre=z.pre.min(), last_end=z[end].max(),
                                    n=len(z), n_upgrade=(v>0).sum(), n_flat=(v==0).sum(),
                                    n_downgrade=(v<0).sum(), per_01pp=slope(z,x,h),
                                    share_largest_x2=largest, median=vals.median(),
                                    median_abs=vals.abs().median()))
    result = pd.DataFrame(out)
    save('slopes', result)
    return result


def reactions(panels):
    out = []
    for name, d in panels.items():
        if name in UK:
            x = d.revision_pp
            cuts = [('all', d), ('upgraded', d[x > 0]), ('unchanged', d[x == 0]),
                    ('downgraded', d[x < 0]), ('+0.1pp', d[x == .1]), ('-0.1pp', d[x == -.1])]
        else:
            hold = d[d.action == 'hold']
            cuts = [('all', d), ('holds', hold), ('hike', d[d.action == 'hike']),
                    ('cut', d[d.action == 'cut'])]
            for tag in ['hawk', 'neutral', 'dove']:
                cuts.extend([(f'all {tag}', d[d.tag == tag]),
                             (f'hold {tag}', hold[hold.tag == tag])])
                if tag != 'neutral':
                    cuts += [(f'hold {tag} excluding conditional',
                              hold[(hold.tag == tag) & (hold.basis != 'conditional')]),
                             (f'hold {tag} debate',
                              hold[(hold.tag == tag) & (hold.basis == 'debate')])]
        for sample, frame in cuts:
            for group, z in prior_groups(frame):
                for h, end in zip(H, ['event','end5']):
                    vals = z[h]
                    out.append(dict(asset=name, sample=sample, prior5=group, horizon=h,
                                    first_pre=z.pre.min(), last_end=z[end].max(), n=len(z),
                                    up=(vals>0).sum(), down=(vals<0).sum(), flat=(vals==0).sum(),
                                    mean=vals.mean(), median=vals.median(),
                                    q25=vals.quantile(.25), q75=vals.quantile(.75)))
    result = pd.DataFrame(out)
    save('reactions', result)
    return result


def minute_marks(name, panel):
    """Specific M1 checks. Never select a calendar time by the size of a move."""
    daily = price(name)
    out = []
    for r in panel.itertuples():
        if name == 'AUDUSD':
            t = r.official_2026_sgt or r.archive_sgt
            if t != r.standard_sgt:
                continue
        else:
            t = r.clock_sgt
        event = r.event
        release = pd.Timestamp(f'{event:%Y-%m-%d} {t}', tz='Asia/Singapore')
        if name != 'AUDUSD':
            assert release.tz_convert('Europe/London').strftime('%H:%M') == (
                '07:00' if event >= pd.Timestamp('2020-03-31') else '09:30')
        close = pd.Timestamp(f'{event:%Y-%m-%d} 17:00', tz='America/New_York')
        assert release < close and release > close - pd.Timedelta(days=1)
        filename = f'{name}-{event:%Y-%m}.parquet'
        bars = pd.read_parquet(ROOT / filename, columns=['time', 'close'])
        m = bars.set_index('time').close
        assert m.index.is_unique and m.index.is_monotonic_increasing and (m.index % 60 == 0).all()
        # UTC stamps denote bar starts. End of pre-release minute and minute 30.
        b, end = int(release.timestamp()), int(close.timestamp())
        last = m.loc[end-3600:end-60]
        assert len(last) and abs(last.iloc[-1]-daily.at[event]) < 1e-9
        out.append(dict(event=event, sgt=t, before=m.get(b-60), after=m.get(b+29*60),
                        final_bar_lag=int((end-last.index[-1])/60)))
    z = pd.DataFrame(out).set_index('event')
    stale = z[z.final_bar_lag > 5]
    assert list(stale.index) == ([] if name == 'AUDUSD' else [pd.Timestamp('2010-07-12')])
    return z


def clock_check(uk, au, panels):
    m = {k: minute_marks(k, au if k == 'AUDUSD' else uk) for k in ('AUDUSD','GBPUSD','EURUSD')}
    cross = m['GBPUSD'].copy()
    for c in ['before', 'after']:
        cross[c] = m['EURUSD'][c]/m['GBPUSD'][c]
    cross['final_bar_lag'] = np.maximum(cross.final_bar_lag, m['EURUSD'].final_bar_lag)
    m['EURGBP'] = cross
    out = []
    for k in ['EURGBP','GBPUSD','AUDUSD']:
        cols = ['event','pre','w','level','level0','end5','level5']
        cols += ['tag','action'] if k == 'AUDUSD' else ['revision_pp','surprise_pp']
        z = panels[k][cols].join(m[k], on='event', how='inner')
        z['asset'] = k
        z['to_print'] = (z.before/z.level-1)*100
        z['first_30m'] = (z.after/z.before-1)*100
        z['print_to_ny'] = (z.level0/z.before-1)*100
        z['after30_to_ny'] = (z.level0/z.after-1)*100
        z['after30_to_5'] = (z.level5/z.after-1)*100
        out.append(z)
    result = pd.concat(out, ignore_index=True)
    result['complete'] = result[['before','after']].notna().all(axis=1)
    assert len(result) == 336 and result.complete.sum() == 330
    assert result.loc[~result.complete, 'asset'].eq('AUDUSD').all()
    save('intraday', result)
    return result[result.complete]


def current(receipts, target):
    """Verify the calendar and the distinction between prior quarter and prior print."""
    v = capital('fin_11-13.json', 1178946)
    assert '第三季度GDP季率初值' in v['title'] and v['date'] == '2026-11-12'
    assert num(v['actual']) == .7 and num(v['previous']) == .5
    boe = text(doc('boe-mpc-1226.html'))
    assert all(t in boe for t in ('17 December 2026', 'UK GDP had increased by 0.7% in 2026 Q3',
                                  '5-4 to maintain Bank Rate at 4%'))
    press = text(doc('rba_dec_press.html'))
    statement = text(doc('rba_dec_2026.html'))
    assert 'The Board only considered holding today.' in press
    assert 'cash rate target unchanged at 4.85 per cent' in statement and 'was unanimous' in statement
    pre = data('myfx_12-07.json')
    decision, = [e for e in pre['events'] if e['id'] == 'mfb_318101']
    assert pre['updated_at'].startswith('2026-12-07') and not decision['actual']
    assert decision['consensus'] == '4.85%' and decision['date'] == '2026-12-08'
    te, mf = data('te.json'), data('mfb.json')
    assert te['timezone'] == 'UTC' and te['generatedAt'].startswith('2026-12-18')
    assert mf['updated_at'].startswith('2026-12-18')
    e = {r['Event']: r for r in te['sheets']['Recent'] if r['Date'] == DAY and r['CountryCode'] in ('GB', 'AU')}
    assert e['RBA Meeting Minutes']['Time'] == '12:30 AM'
    # The 18 Dec calendars have no other rows at the RBA timestamp.
    minute = DAY + 'T00:30:00Z'
    assert [row['Event'] for row in te['sheets']['Recent'] if row['Date'] == DAY and
            row['Time'] == '12:30 AM'] == ['RBA Meeting Minutes']
    assert [row['title'] for row in mf['events'] if row['datetime'] == minute] == ['RBA Meeting Minutes']
    assert [row['name'] for row in data('fxstreet.json') if row['date_utc'] == minute] == ['RBA Meeting Minutes']
    for key, value in [('GDP Growth Rate QoQ Final', '0.7%'), ('Current Account','£-20.1B'),
                       ('Public Sector Net Borrowing Ex Banks','£-10.9B'),
                       ('Business Investment QoQ Final','0.4%')]:
        assert e[key]['Consensus'] == value and e[key]['Time'] == '07:00 AM'
        assert not e[key]['Actual']
    assert e['GDP Growth Rate QoQ Final']['Previous'] == '0.5%'
    a, = [r for r in mf['events'] if r['id'] == 'mfb_319152']
    b, = [r for r in data('fxstreet.json') if r['id'] == '6f813c00-f5fe-4c23-812a-73b829921cfb']
    assert a['datetime'] == b['date_utc'] == DAY + 'T07:00:00Z'
    assert num(a['consensus']) == num(b['consensus']) == num(b['previous']) == .7
    assert not a['actual'] and not b['actual']
    commit = data('fxstreet_commit.json')
    assert commit['sha'] in receipts.loc['fxstreet.json','url']
    assert commit['commit']['committer']['date'] == '2026-12-18T18:39:21Z'
    with ZipFile(CACHE / 'uknew.zip') as z:
        ois = pd.read_excel(BytesIO(z.read('OIS daily data current month.xlsx')),
                            sheet_name='1. fwds, short end', header=None)
        assert np.isclose(ois.iloc[2,6], 6) and 'instantaneous' in ois.iloc[0,1]
        rate = ois[ois.iloc[:,0].eq(pd.Timestamp('2026-12-17'))].iloc[0,6]
        assert round(rate,3) == 4.445
    # F1 cannot supply the equivalent current AU OIS mark.
    f1 = pd.read_excel(ROOT / 'rba_f1.xlsx', header=None)
    assert f1.iloc[10,14] == 'FIRMMOIS6D'
    dated = f1.iloc[11:].infer_objects().set_index(0).sort_index().loc[:END]
    assert dated[14].dropna().index[-1] == pd.Timestamp('2022-12-01')
    assert dated.loc[END,1] == 4.85
    # Cross-check the sparse direct EURGBP TFF rather than combining outright legs.
    positions = pd.read_csv(OUTPUT / 'positions.csv')
    old = positions[positions.asset.eq('EURGBP')].set_index('report')
    assert old.loc['2026-12-08','net'] == 1262 and old.loc['2026-12-14','net'] == 1254
    assert target['EURGBP'].net == old.loc['2026-12-16','net'] == -6715
    tff = (CACHE / 'financial_lf121626.htm').read_text(encoding='latin1')
    block = tff.split('CFTC Code #299741')[1].split('Percent of Open Interest')[0]
    assert all(s in block for s in ('41,782','-11,934','7,581','-9,174'))
    pivots = []
    for k in UK + ['AUDUSD']:
        s = target[k]
        obs = (price('EURUSD')/price('GBPUSD')).dropna() if k == 'EURGBP' else price(k)
        anchor = obs.loc['2026-12-14']
        assert s.pre == (pd.Timestamp('2026-12-17') if k == 'UK2Y' else END)
        pivots.append(dict(asset=k, date=s.pre, level=s.level, week_start=s.w_start,
                           prior_five=s.w, monday_14_dec=anchor,
                           sign_if_monday_21_unchanged='up' if s.level > anchor else 'down',
                           curve_date=s.ydate, curve_move5_bp=s.y5, tff_date=s.report,
                           leveraged_funds=s.net, three_year_rank=s.pctile))
    save('setup', pd.DataFrame(pivots))
    return pivots, rate


def register(panels, targets, clocks):
    """Keep the unconditioned nearest histories distinct from print scenarios."""
    labels = dict(EURGBP='EURGBP', GBPUSD='GBPUSD', UK2Y='2y gilt zero yield',
                  AUDUSD='AUDUSD')
    for k, z in panels.items():
        tag = labels[k]
        if k == 'AUDUSD':
            window = ('AUDUSD %, last 17:00 NY close before minutes to release-day 17:00 NY and '
                      'fifth subsequent NY close. AU 2y bp, AUD futures. Text is observed on D0.')
            samples = [('All minutes', z), ('Cash rate unchanged', z[z.action.eq('hold')])]
            for tilt, word in [('hawk','hawkish'),('dove','dovish')]:
                samples.append((f'Unchanged rate · {word} text',
                                z[z.action.eq('hold') & z.tag.eq(tilt)]))
        else:
            fx = ('%, last 17:00 NY close before release to D0 17:00 NY and fifth subsequent NY close. '
                  'UK 2y bp. Direct ' + k + ' futures.')
            if k == 'EURGBP':
                fx += ' Suppress positions over ten days old.'
            window = (fx if k != 'UK2Y' else
                      'Yield change in bp, prior BoE daily mark to release day and fifth later mark. '
                      'No matched CFTC gilt contract. The 2y block is redundant in the distance.')
            samples = [('All UK finals', z), ('UK finals with nonzero revisions',z[z.revision_pp.ne(0)])]
        for label, sample in samples:
            record(ID, k, sample, targets[k], H, window, label=f'{tag} · {label}')
    # Supplemental, explicitly conditional on the GDP print. Keep states and
    # distance at the previous close even though entry is after the release.
    x = clocks[clocks.asset.eq('EURGBP') & clocks.revision_pp.gt(0)]
    z = panels['EURGBP'].merge(x[['event','sgt','after','after30_to_ny','after30_to_5']],
                                on='event', validate='one_to_one')
    record(ID, 'EURGBP', z, targets['EURGBP'], ['after30_to_ny','after30_to_5'],
           'Upgrade scenario only. EURGBP % from 30 minutes after the release to 17:00 NY that day '
           'and the fifth later NY close. State through the prior NY close. UK 2y and direct TFF.',
           label='EURGBP · UK upgrade scenario with 30 minutes to enter')


def subset(df, k, sample, prior):
    return df[df.asset.eq(k) & df['sample'].eq(sample) & df.prior5.eq(prior)].set_index('horizon').loc[H]


def cell(df, k, sample, prior, key='median', digits=2):
    a = subset(df, k, sample, prior)
    assert a.n.nunique() == 1
    return ' / '.join(fmt(v, digits) for v in a[key]) + f' ({int(a.n.iloc[0])})'


def response_table(betas, reactions):
    rows = []
    for k in UK:
        name = k + ' %' if k != 'UK2Y' else 'Gilt 2y bp'
        rows.append([name + ' per +0.1pp', *[cell(betas, k, 'all finals', p, 'per_01pp')
                                            for p in ['up','down']]])
    for tag, label in [('hawk','hawkish'),('neutral','neutral'),('dove','dovish')]:
        rows.append([f'AUDUSD % · {label} hold', *[cell(reactions, 'AUDUSD','hold '+tag,p)
                                                 for p in ['up','down']]])
    return table(['D0 / +5 (n)', 'Prior 5 up', 'Prior 5 down'], rows)


def render_chart(intraday):
    x = intraday[intraday.asset.eq('EURGBP')]
    a = intraday[intraday.asset.eq('AUDUSD') & intraday.action.eq('hold')]
    r = x.revision_pp
    fig = plt.figure(figsize=(10.4, 5.8))
    fig.text(.025,.957, 'EURGBP fell after 18 of 23 UK upgrades. RBA tags barely split AUD.',
             fontsize=13.6,weight='bold')
    fig.text(.025,.909, 'Each dot is one event. The line spans the middle half of returns. '
             'The diamond marks the median.', fontsize=9.7, color=GREY)
    specs = [
        (.535,.272,'EURGBP    /    UK final GDP',
         '30 minutes after release → 17:00 New York that day',
         [('Above +0.1pp', x[r > .1]), ('+0.1pp',x[r == .1]),
          ('Unchanged',x[r == 0]), ('Downgraded',x[r < 0])],
         'after30_to_ny', [-1.3,1.59], np.arange(-1,1.51,.5), 'Fell'),
        (.163,.203,'AUDUSD    /    RBA cash rate held',
         'Last minute close before release → 30 minutes later',
         [(label,a[a.tag.eq(tag)]) for tag, label in [('hawk','Hawkish'),('neutral','Neutral'),
                                                       ('dove','Dovish')]],
         'first_30m', [-.47,.79], np.arange(-.4,.71,.2), 'Rose')]
    for bottom, height, title, caption, groups, key, xlim, ticks, direction in specs:
        ax = fig.add_axes([.188,bottom,.595,height])
        heading = bottom+height+.026
        fig.text(.025,heading,title,weight='bold',fontsize=10.1)
        fig.text(.332,heading,caption,fontsize=9,color=GREY)
        fig.text(.845,heading,direction,fontsize=9,color=GREY,ha='center',weight='bold')
        fig.text(.942,heading,'Median',fontsize=9,color=GREY,ha='center',weight='bold')
        n = len(groups)
        ax.set(xlim=xlim,ylim=(-.5,n-.5))
        ax.grid(axis='x')
        ax.axvline(0, color='#879baa', lw=1.1,zorder=1)
        for j,(name,z) in enumerate(groups):
            y = n-1-j
            # A reproducible vertical offset only to expose coincident observations.
            points = z[key].to_numpy()
            jitter = ((np.arange(len(z))*.61803399+.3) % 1 - .5)*.43
            colour = TEAL if j < 2 and key == 'after30_to_ny' else '#567b97'
            med = z[key].median()
            lo, hi = z[key].quantile([.25,.75])
            ax.plot([lo,hi],[y,y],c=colour,alpha=.29,lw=5.5,solid_capstyle='round')
            ax.scatter(points,y+jitter,s=17,color=colour,alpha=.66,edgecolor='white',lw=.4)
            ax.scatter(med,y,s=65,marker='D',facecolor=NAVY,edgecolor='white',lw=1.0,zorder=6)
            yfig = bottom+height*(y+.5)/n
            count = (points < 0).sum() if direction == 'Fell' else (points > 0).sum()
            fig.text(.025,yfig,name,fontsize=9.6,color=INK,va='center')
            fig.text(.845,yfig,f'{count}/{len(z)}',fontsize=9.6,ha='center',va='center',weight='bold')
            fig.text(.942,yfig,fmt(med,3)+'%',fontsize=9.1,ha='center',va='center')
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.set_yticks([])
        ax.set_xticks(ticks, [f'{v:.1f}%' if abs(v)>.001 else '0' for v in ticks],fontsize=8.1)
    finish(fig, ID, 'OANDA minute closes, 2008–26. UK current account coincided with 74/75 finals. '
           'RBA text tags describe policy direction. Only holds with matched clocks and complete minute bars enter.')


def gains(z, col, down=True):
    y = z[col].dropna()
    hits = (y < 0).sum() if down else (y > 0).sum()
    return f'{hits}/{len(y)} · {fmt(y.median(),3)}%'


def details(panels, clocks, betas, responses, pivots, rate, receipts):
    def link(title, key):
        return f'[{title}]({receipts.loc[key,"url"]})'

    setup = []
    for s in pivots:
        yield_ = s['asset'] == 'UK2Y'
        suffix = ' bp' if yield_ else '%'
        dp = 4 if yield_ else 5
        p = s['three_year_rank']
        tff = ('—' if pd.isna(p) else
               f"{s['leveraged_funds']:+,.0f} / {p:.1f}")
        setup.append([s['asset'], f"{s['level']:.{dp}f}",
                      fmt(s['prior_five'])+suffix, f"{s['monday_14_dec']:.{dp}f}",
                      s['sign_if_monday_21_unchanged'], tff])
    snapshot = table(['Asset','Latest','Prior 5','14 Dec','If unchanged 21 Dec','TFF net / rank %'], setup)
    x = clocks[clocks.asset.eq('EURGBP')]
    up = x[x.revision_pp.gt(0)]
    little = up[up.revision_pp.eq(.1)]
    assert (len(up), (up.after30_to_ny < 0).sum(), len(little)) == (23,18,17)
    assert (little.after30_to_ny < 0).sum() == 12 and (little.after30_to_5 < 0).sum() == 8
    assert (x.loc[x.revision_pp.le(0),'after30_to_ny'] < 0).sum() == 28
    same_time = little[little.event.ge('2020-01-01')]
    assert len(same_time) == 3 and same_time.sgt.eq('14:00').all()
    assert round(up.after30_to_ny.median(),3) == -.121
    assert round(little.after30_to_ny.median(),3) == -.078
    assert up.loc[up.revision_pp.gt(.1),'event'].between('2020-09-01','2022-09-30').all()
    clean = pd.read_csv(CODE / 't12_uk.csv')
    clean = clean[~(clean.next_diff | clean.prior_diff) & clean.vintage.str.len().eq(10)]
    restricted = up[up.event.isin(pd.to_datetime(clean.event))]
    assert (len(restricted),restricted.after30_to_ny.lt(0).sum()) == (22,18)
    assert round(restricted.after30_to_ny.median(),3) == -.124
    cuts = [('All upgrades',up), ('↳ EURGBP rose into release',up[up.w > 0]),
            ('↳ EURGBP fell into release',up[up.w < 0]), ('+0.1pp', little),
            ('↳ EURGBP rose into release',little[little.w > 0]),
            ('↳ EURGBP fell into release',little[little.w < 0]),
            ('↳ 07:00 London schedule',same_time),
            ('↳ Also above calendar estimate',little[little.surprise_pp.gt(0)]),
            ('Larger upgrade', up[up.revision_pp.gt(.1)]),
            ('Unchanged',x[x.revision_pp.eq(0)]), ('Downgrade',x[x.revision_pp.lt(0)])]
    reversal = table(['q/q revision or prior five closes','First 30m','30m → NY','30m → +5'],
                     [[label,*[gains(d,h) for h in ('first_30m','after30_to_ny','after30_to_5')]]
                      for label,d in cuts])
    crosscheck = []
    for label, name in [('All finals','all finals'),('Daily pair and both OECD checks agree',
                                                    'OECD matches and daily prior'),
                        ('Any revision','nonzero'),('Only ±0.1pp','exactly 0.1pp either way'),
                        ('Actual minus calendar estimate','calendar surprise')]:
        crosscheck.append([label,*[cell(betas,k,name,'all','per_01pp',3) for k in UK]])
    slopes = table(['Slope per +0.1pp','EURGBP %','GBPUSD %','2y bp'], crosscheck)
    ukcells = table(['Asset and revision','All','Prior 5 up','Prior 5 down'],
                    [[k+' · '+name, *[cell(responses,k,name,p) for p in ('all','up','down')]]
                      for k in UK for name in ('upgraded','unchanged','downgraded')])
    s = panels['GBPUSD']
    r = s[(s.w < 0) & (s.revision_pp > 0)]
    f = s[(s.w < 0) & (s.revision_pp < 0)]
    assert [len(r), (r.D0 > 0).sum(), (r['+5'] > 0).sum()] == [18,14,9]
    assert [len(f), (f.D0 > 0).sum(), (f['+5'] > 0).sum()] == [10,3,5]
    a = clocks[clocks.asset.eq('AUDUSD') & clocks.action.eq('hold')]
    aud = table(['Minutes sample','All','Prior 5 up','Prior 5 down'],
                [[label,*[cell(responses,'AUDUSD',name,p) for p in ('all','up','down')]]
                 for label, name in [('All minutes','all'),('Hawkish incl hikes','all hawk'),
                                     ('Dovish incl cuts','all dove'),('Hikes','hike'),('Cuts','cut'),
                                     ('Holds','holds'),('↳ Hawkish','hold hawk'),
                                     ('↳ Neutral','hold neutral'),('↳ Dovish','hold dove'),
                                     ('Hawkish holds excluding conditional','hold hawk excluding conditional'),
                                     ('Dovish holds excluding conditional','hold dove excluding conditional'),
                                     ('Holds with hike debate','hold hawk debate'),
                                     ('Holds with cut debate','hold dove debate')]])
    m30 = table(['Minutes after holds','All','Prior 5 up','Prior 5 down'],
                [[label, *[gains(y,'first_30m',False)
                            for p,y in prior_groups(a[a.tag.eq(tag)]) if p != 'flat']]
                 for tag,label in [('hawk','Hawkish'),('neutral','Neutral'),('dove','Dovish')]])
    assert len(a) == 134
    assert [(a.tag.eq(tag) & a.first_30m.gt(0)).sum() for tag in ['hawk','neutral','dove']] == [14,34,16]
    out = f"""# Tuesday 22 December 2026 · UK GDP and RBA minutes

[Scan](../stands_out.md) · [Receipts](t12_sources.csv) · [Market inputs](market_sources.csv) · [Pre-event states and nearest dates](t12_states.md) · [Event ledger](t12_events.csv)

## Before the releases

**08:30 SGT · RBA.** The {link('official calendar','rba-calendar.html')} gives 11:30 AEDT. The three 18 Dec calendars linked below show no other release at that instant. The {link('7 Dec Myfxbook snapshot','myfx_12-07.json')} had a 4.85% consensus for 8 Dec. The {link('Board held unanimously','rba_dec_2026.html')}. In the {link('press conference','rba_dec_press.html')} Bullock said “The Board only considered holding today.” A restrictive stance was already explicit. Fresh information would be a conditional tightening threshold or a change in the weight on labour weakness. I would skip a standalone AUD position on recycled inflation warnings.

**15:00 SGT · UK.** The {link('12 Nov first estimate','fin_11-13.json')} was +0.7% q/q, confirmed in paragraph 19 of the {link('17 Dec MPC minutes','boe-mpc-1226.html')}. Three 18 Dec calendar mirrors agree on +0.7% consensus — {link('Myfxbook','mfb.json')} at 15:32 UTC, {link('Trading Economics','te.json')} at 18:13 and {link('FXStreet','fxstreet.json')} at 18:39. They may share inputs. The +0.5% previous field in the first two is Q2. The Trading Economics consensus at the same time is a £20.1bn current account deficit, £10.9bn public borrowing excluding banks and +0.4% business investment q/q. A weak broader package would undermine a long-GBP read.

The MPC held at 4% by 5–4 on 16 Dec, with four preferring +25bp. The BoE’s **17 Dec** instantaneous six-month OIS forward was {rate:.3f}% (uknew.zip, OIS short-end forwards). That is {(rate-4)*100:.1f}bp above Bank Rate. An upgrade alone gives little reason to add UK front-end shorts.

{snapshot}

[Setup](t12_setup.csv) uses 11→18 Dec NY 17:00 for FX, 10→17 Dec BoE marks for the gilt, and 14 Dec as the comparison for the **21 Dec** close. The table shows spot rates and percent changes for FX, yield levels in % and changes in bp for gilts. If Monday closes at the last observations, EURGBP and AUDUSD both switch weekly buckets. Friday controls use UK 2y through 17 Dec and AU 2y through 16 Dec. Monday’s closes will determine Tuesday’s actual setup.

**Position risk.** In [CFTC futures-only data](market_sources.csv) the direct EURGBP cross (299741) went from +1,262 contracts on 8 Dec (95.2nd percentile) to +1,254 on 14 Dec and −6,715 on 16 Dec (18.2nd), published 18 Dec. Between the last two reports open interest fell 11,934 to 41,782. Leveraged spreads fell 9,174 while outright shorts rose 7,581. The shift can reflect position expiry or reclassification. A disappointing GDP package risks a squeeze up in EURGBP. The GBPUSD and AUDUSD ranks use separate contracts. The three-year rank counts one observation in the week of 14–16 Dec.

## What was left after the release

**EURGBP falls / n · median %** on UK final GDP days, 28 Mar 2008–30 Sep 2026. The first column starts at the end of the last minute before release. The next two start 30 minutes after release, ending at 17:00 NY on D0 or on the fifth later FX close. Prior direction is the five-session move to the preceding NY close.

{reversal}

At a +0.8% print the ordinary +0.1pp row is closest. On those 17 days the short’s average gain was {fmt(-little.loc[little.after30_to_ny.lt(0),'after30_to_ny'].mean())}% across 12 wins versus an average loss of {fmt(-little.loc[little.after30_to_ny.gt(0),'after30_to_ny'].mean())}% across five losses from 30 minutes after release to the same NY close, before costs. Worst loss {fmt(-little.after30_to_ny.max())}%. Only **three of 17** ordinary upgrades came on today’s 07:00 London schedule, all in British summer time. All six larger upgrades came in Sep 2020–Sep 2022. With only dated prior releases and agreement on both OECD checks, 18/22 upgrades still saw EURGBP fall on that clock (median −0.124%). A 15:30 SGT entry with a same-day NY exit is the candidate if the quarter is revised up and the other releases support GBP. Pass if those conditions fail.

## UK closes and revision size

**Prior close → release-day close / fifth subsequent close (n)**. For FX use 17:00 NY, with EURGBP calculated as EURUSD divided by GBPUSD on common marks. For the gilt use the BoE fitted nominal 2y zero yield, positive for rising yields. The prior five-session direction is specific to each asset. Medians in % for FX and bp for yields.

{ukcells}

After a down week, cable rose by D0 on 14/18 upgrades and 3/10 downgrades. By +5 that was 9/18 and 5/10. The [full distributions](t12_reactions.csv) include unchanged prints, quartiles and exact ±0.1pp revisions.

**OLS slope per +0.1pp with intercept**, same prior-close → D0 / +5 clocks (n). Flat revisions anchor the all-finals fit. The estimates describe association over a whole session and include other news. The 2y sign changes with revision size. [Every fit and prior-week split](t12_slopes.csv).

{slopes}

**[Vintage pairing](t12_uk.csv).** For each quarter from 2007 Q4 to 2026 Q2, take the final q/q actual less the preceding actual for that same quarter. The final is the late third-month release, with shifted dates 12 Jul 2010 and 5 Oct 2011. Before explicit quarter labels, use the release cadence. Exclude unlabelled rolling data once quarter labels begin. The XAU archive’s original provider and forecast timestamp are unverified. The estimate differs from the previous print on 4/75 finals. The estimates serve only as a sensitivity. A current-account row is at the same clock on 74/75 days, including all 23 upgrades.

The {link('OECD monthly GDP vintages','uk_revisions.csv')} permit a separate check using the ratio of consecutive real GDP levels **within each edition**. Compare the third monthly edition after quarter-end to the prior print and the fourth to the final. Matching to a tenth gives 74/75 prior and 73/75 final checks. The exceptions are 2012 Q2 prior and 2014 Q3 and 2016 Q1 finals, all near rounding boundaries. Retain the calendar actuals and show the restricted fit above. For 2008 Q1 the prior comes from the May OECD vintage, without an exact release day. The last pair uses separate {link('13 Aug','fin_08-14.json')} and {link('30 Sep','fin_09-30.json')} Capital Futures snapshots. The {link('September MPC minutes','boe-mpc-0926.html')} confirm +0.4% ahead of the +0.5% final.

## RBA minutes and AUDUSD

**Median % from prior 17:00 NY → release-day 17:00 NY / fifth later NY close (n)**. The prior move uses five AUDUSD sessions through the same entry. Coverage is 19 Feb 2008–17 Nov 2026. The 146 cash-rate holds are closest to this meeting.

{aud}

**AUDUSD rises / n · median % from the last pre-release minute close to 30 minutes later**, holds with aligned clocks and both marks, 15 Jul 2008–25 Aug 2026.

{m30}

**[Text classification](t12_tilts.csv).** The 200 official minutes are linked in [receipts](t12_sources.csv) by meeting date. Each receipt checks the HTML and also the combined text of the policy discussion and decision. Hikes and cuts are already public and enter only the broader stance totals. For holds, a one-sided case for a hike or cut in that meeting takes priority (14/9). Next comes an explicit direction or change in timing on the expected path (15/3). Last comes conditional scope or a one-sided risk scenario (3/26). The [annotation file](t12_tilts.csv) contains the matching policy phrase for all 70 directional holds. The other 76 are neutral, including balanced scenarios, unchanged guidance without an active direction and bond measures alone. The tags require judgment, especially conditional language, and describe stance. The incremental surprise is unobserved. Restricting to explicit debate leaves just two hawkish holds after an AUD decline.

**[Publication dates](t12_rba.csv).** Take the RBA annual lists and their two-week release rule. Use the official 31 Mar 2020 publication date for the extraordinary 18 Mar meeting. Page metadata agree on 181/200 days. On the other 19 the dated XAU minutes row confirms the two-week date. Omit an extra calendar-only entry on 6 Nov 2015. All 200 events have daily returns. The Board’s institutional transition in March 2025 is described in the {link('RBA archive','rba-2026.html')}.

**[Minute audit](t12_intraday.csv).** Use OANDA UTC minute-bar starts. The two closes are stamped one minute before and 29 minutes after scheduled time. UK archive times translate to 09:30 London through 2019 and 07:00 thereafter. For the RBA require the 11:30 Sydney convention to match the archived time or 2026 official calendar. Eleven days lack a matching dated clock and three conflict (18 Apr 2017, 19 Oct 2021, 31 Mar 2026). Of 186 eligible days, six lack an exact bar, leaving 180 including 134 holds. No infill. Each of the 336 instrument-days checked matches the daily D0 mark on its last minute bar before 17:00 NY. Both UK legs on 12 Jul 2010 ended at 16:03 NY, the other 334 bars started in the last five minutes. Indicative prices exclude spread and slippage.

The [event ledger](t12_events.csv) repeats the same 75 UK and 200 RBA dates across overlapping samples. Use [UK vintages](t12_uk.csv) and [RBA minutes](t12_rba.csv) for unique release counts.
"""
    (CODE / 't12_releases.md').write_text(out)


def main():
    receipts = load()
    cal = calendar()
    uk, au = uk_revisions(cal), rba_minutes(cal, receipts)
    assert uk.current_account_row.sum() == 74 and uk[uk.revision_pp.gt(0)].current_account_row.all()
    assert uk.archived_fc.ne(uk.prior_qoq).sum() == 4
    panels, targets = {}, {}
    for k in UK+['AUDUSD']:
        panels[k], targets[k] = history(k, au if k == 'AUDUSD' else uk)
    pivots, rate = current(receipts,targets)
    betas, responses = revision_table(panels,uk), reactions(panels)
    intraday = clock_check(uk,au,panels)
    register(panels, targets, intraday)
    details(panels,intraday,betas,responses,pivots,rate,receipts)
    render_chart(intraday)
    body = f"""**Tue 22 Dec · consider selling EURGBP at 15:30 SGT only if UK Q3 prints ≥+0.8% q/q at 15:00 and the wider package supports sterling.** Consensus and the prior print are +0.7%. From 30 minutes after release to 17:00 NY, EURGBP fell on 18/23 upgrades (median −0.12%) versus 28/52 other finals. A single tenth gave −0.08% (12/17 down) with just 8/17 down by the fifth subsequent close. Only three of those 17 came at 07:00 London. All 23 upgrades had concurrent current account data.

Prior close to D0 / fifth later close (n), split by each asset’s prior five sessions. UK slopes use 75 finals. AUD medians use 146 holds. FX closes at 17:00 NY, gilts at the BoE daily mark.

{response_table(betas,responses)}

**08:30 SGT · skip the AUD headline.** Bullock said only a 4.85% hold was considered. In the first 30 minutes AUDUSD rose on 14/28 hawkish and 16/35 dovish holds with exact bars. Monday’s close decides the weekly split. Unchanged from Friday, AUDUSD would switch to up and EURGBP to down. [Entry clocks, positioning and revisions](code/t12_releases.md) · [Sources](code/t12_sources.csv)"""
    publish(ID, 'UK GDP revisions and RBA minutes', body,
            'EURGBP fell 18/23 times from 30 minutes after a UK GDP upgrade to that day’s 17:00 NY close, median −0.12%.',
            23, 'All 23 had simultaneous current account data. Ordinary +0.1pp revisions gave −0.08% (12/17 down), only three on the current schedule.',
            ['EURGBP','GBPUSD','UK2Y','AUDUSD'],
            wanted=['ONS release-day vintages (ons.gov.uk is outside the allowlist), archived poll timestamps, '
                    'pre-minutes RBA tone expectations and a current AU OIS strip. The RBA F1 six-month OIS ends in 2022.'])


if __name__ == '__main__':
    main()
