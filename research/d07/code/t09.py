"""D07 #09. USDINR closing highs, intraday highs and dated RBI auction results.

Run from research/d07 after markets.py. Only the common market files and
code/t09_sources.csv are inputs. External code receipts are read as text.
"""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha1, sha256
import json
from pathlib import Path
import re
from urllib.parse import quote, urlsplit
from zipfile import ZipFile

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import requests

from common import (BRICK, GREY, NAVY, TEAL, finish, fmt, price, publish,
                    record, states, table)
from sources import CACHE, CODE, END, NY, WORK, verify

DIR = WORK / 't09'
PIN = 'bf724f3c20cc8671b6d3ca7e39efc56f2dd4504a'
RBI = ('https://raw.githubusercontent.com/imsovikde/rbi-regulatory-archive-1991-2026/'
       + PIN + '/data/Press-Releases/')
SERIES = ('Closing marks', 'Intraday highs')
OPS = ('No match', 'Injection only', 'Absorption only', 'Both')
RET = ('+5 %', '+20 %')
DAY = pd.Timedelta(days=1)


def inputs():
    verify()
    DIR.mkdir(exist_ok=True)
    manifest = pd.read_csv(CODE / 't09_sources.csv', parse_dates=['date'])
    assert manifest.file.is_unique and manifest.date.dropna().le(END).all()
    shared = manifest.role.eq('Shared market')
    registry = pd.read_csv(CODE / 'market_sources.csv').set_index('file')
    for r in manifest[shared].itertuples():
        assert registry.at[r.file, 'sha256'] == r.sha256 and registry.at[r.file, 'url'] == r.url
        if r.file.startswith('tff'):
            with ZipFile(CACHE / r.file) as archive:
                raw = archive.read(archive.namelist()[0]).decode('latin1')
            names = {row.split(',', 1)[0] for row in raw.splitlines()}
            assert not any(re.search(r'\bINR\b|RUPEE|\bINDIA[N]?\b', t, re.I) for t in names)
    assert set(manifest.loc[shared & manifest.file.str.startswith('tff'), 'file']) == {
        f'tff{year}.zip' for year in range(2010, 2027)}

    def pull(r):
        u = urlsplit(r.url)
        assert u.scheme == 'https' and u.hostname in (
            'api.github.com', 'raw.githubusercontent.com', 'query1.finance.yahoo.com')
        assert Path(r.file).name == r.file
        dest = DIR / r.file
        if not dest.exists():
            res = requests.get(r.url, headers={'User-Agent': 'D07-public-research/1.0'},
                               timeout=90, allow_redirects=False)
            if res.status_code != 200:
                raise ValueError(f'{r.file} returned HTTP {res.status_code}')
            dest.write_bytes(res.content)
        # Yahoo live metadata refreshes even for fixed periods. Pin numeric fields below.
        if u.hostname != 'query1.finance.yahoo.com':
            assert sha256(dest.read_bytes()).hexdigest() == r.sha256, r.file

    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(pull, manifest[~shared].itertuples()))
    return manifest


def read_json(name):
    return json.loads((DIR / name).read_bytes())


def normalized(df, pin):
    data = df.to_csv(float_format='%.12g', date_format='%Y-%m-%d').encode()
    assert sha256(data).hexdigest() == pin, (pin, sha256(data).hexdigest())


def quotes():
    """Do not pair a noon NY close with an intraday high from a different window."""
    def frame(name):
        item, = read_json(name)['chart']['result']
        assert item['meta']['symbol'] == 'INR=X'
        idx = pd.to_datetime(item['timestamp'], unit='s', utc=True)
        z = pd.DataFrame(item['indicators']['quote'][0], index=idx)
        assert z.index.is_monotonic_increasing and z.index.is_unique
        return z[['high', 'low', 'close']].dropna()

    daily = frame('INRdaily.json')
    daily.index = daily.index.tz_convert('Europe/London').tz_localize(None).normalize()
    daily = daily.loc[:END]
    normalized(daily, '9f813723f07765595edfcc00631100c5eefb62e5416f8bbaffd9faf7f9c3ce4a')
    # Reject this series as a historical OHLC source. Count malformed bars for audit.
    outside = int((~daily.close.between(daily.low, daily.high)).sum())
    assert outside > 0

    raw = frame('INRhourly.json')
    t = raw.index.tz_convert(NY)
    day = t.tz_localize(None).normalize() + pd.to_timedelta((t.hour >= 17).astype(int), unit='D')
    # Vendor timestamps mark opens. Only completed weekday sessions through Friday 17 NY.
    live = raw.assign(date=day, end_hour=t.hour + 1).loc[
        (day <= END) & (day.weekday < 5) & (t.minute == 0)]
    assert live.close.between(live.low, live.high).all()
    bars = live.groupby('date').agg(high=('high', 'max'), close=('close', 'last'),
                                    end_hour=('end_hour', 'last'), hours=('close', 'size'))
    normalized(bars, '517f4a2a2c40cb9f2f7c3d2e9a36681830b5bb5d3a27464391bf78570c517177')
    x = price('USDINR')
    np.testing.assert_allclose(bars.close.tail(5), x.tail(5), atol=1e-8, rtol=0)
    assert bars.end_hour.iloc[-1] == 17 and bars.index[-1] == x.index[-1] == END
    # Official noon reference through 11 Dec, then the observed bar endings.
    ref = pd.DataFrame({'close': x, 'high': x, 'end_hour': 12})
    ref.loc['2026-12-14':, 'end_hour'] = bars.end_hour.loc['2026-12-14':]
    return (ref, bars), (daily.index[0], len(daily), outside)


def indian_par(manifest):
    """FBIL supplemental local 2y split. Same two public archives as D06 #11."""
    meta, = [r for r in read_json('manifest.json')['series']
             if r['file'] == 'fbil/gsec/par/2Y.csv']
    assert sha256((DIR / '2Y.csv').read_bytes()).hexdigest() == meta['sha256']
    assert 'semi-annual' in (DIR / 'par_method.txt').read_text()
    x = pd.read_csv(DIR / '2Y.csv', parse_dates=['date'], index_col='date').value
    assert len(x) == meta['rows'] and x.index[-1] == pd.Timestamp(meta['end'])
    # Exclude the isolated policy dates before daily par observations begin.
    x = x.loc['2023-02-07':]
    tail = {}
    for r in manifest.loc[manifest.role == 'FBIL par snapshot'].itertuples():
        obj = read_json(r.file)
        india, = [z for z in obj['countries'] if z['code'] == 'IN']
        assert india['source'] == 'Financial Benchmarks India G-Sec par yield curve'
        assert india['method'] == 'Par yield, semi-annual YTM, percent per annum'
        assert pd.Timestamp(india['asOf']) == r.date
        tail[r.date] = india['yields']['2Y']
    y = pd.Series(tail).sort_index()
    assert x.index[-1] == y.index[0] and y.index[-1] == END
    np.testing.assert_allclose(x.iloc[-1], y.iloc[0])
    return pd.concat([x, y.iloc[1:]], verify_integrity=True)


def scan(bars, indian):
    x, high = bars.close, bars.high
    early = bars.end_hour.to_numpy() < 16
    st = states('USDINR', px=x, local=early)
    # Domestic par is by Indian valuation date. Keep US2Y in the main C12 ranking.
    own = states('USDINR', px=x, local=early, y2=indian)
    st = st.join(own[['ydate', 'y5', 'y21']].add_prefix('india_'))
    assert st.net.isna().all()
    rv = np.log(x).diff().rolling(20).std() * np.sqrt(252) * 100
    q = rv.shift().rolling(252).quantile(.25, interpolation='linear')
    ceiling = high.shift().rolling(20).max()
    dates = x.index.to_series()
    obs = pd.DataFrame(dict(event=dates, entry=x, end_hour_ny=bars.end_hour,
                            high_from=dates.shift(20), high_to=dates.shift(),
                            previous_high=ceiling, rv20_pct=rv, q25_pct=q,
                            q_from=dates.shift(252), q_to=dates.shift(),
                            signal=x.gt(ceiling) & rv.lt(q)))
    if 'hours' in bars:
        obs['previous20_min_hours'] = bars.hours.shift().rolling(20).min()
    for h, col in zip((5, 20), RET, strict=True):
        obs[f'exit{h}'] = dates.shift(-h)
        obs[f'price{h}'] = x.shift(-h)
        obs[col] = 100 * (x.shift(-h) / x - 1)
    # The reference is Friday's state for the next prospective session.
    # Friday did not trigger. The prior-state fields on each historical row stop at t-1.
    assert not obs.signal.iloc[-1]
    target = pd.concat([st.iloc[-1], obs.iloc[-1]]).rename(END)
    rows = st.shift().join(obs).loc[obs.signal].copy()
    rows['first_in_run'] = ~obs.signal.shift(fill_value=False).loc[rows.index]
    pos = x.index.get_indexer(rows.index)
    last = -21
    keep = []
    for j in pos:
        keep.append(j > last + 20)
        if keep[-1]:
            last = j
    rows['spaced'] = keep
    assert (rows.pre < rows.event).all() and rows[list(RET)].notna().all().all()
    assert (rows.high_to == rows.pre).all() and (rows.q_to == rows.pre).all()
    assert np.diff(pos[keep]).min() > 20
    # Independent signal audit using contiguous windows and NumPy order statistics.
    r = np.diff(np.log(x.to_numpy()))
    vol = np.lib.stride_tricks.sliding_window_view(r, 20).std(axis=1, ddof=1) * 100 * np.sqrt(252)
    v25 = np.quantile(np.lib.stride_tricks.sliding_window_view(vol[:-1], 252), .25, axis=1)
    mx = np.lib.stride_tricks.sliding_window_view(high.to_numpy()[:-1], 20).max(axis=1)
    ok = (vol[252:] < v25) & (x.to_numpy()[272:] > mx[252:])
    assert rows.index.equals(x.index[272:][ok])
    return rows, target, rv, q.first_valid_index()


def bound(bars, rv, sample):
    """Infimum RV for an eventual breakout, ignoring unknown interim higher highs.

    At horizon h, the remaining 20-h known returns have a fixed mean. For a
    fixed future sum, equal future log returns minimize variance. The mean
    minimizing overall variance is then the larger of the known mean and the
    minimum required per-step return to reach the surviving historical high.
    Replacing every unknown prior RV with +infinity gives a p25 upper bound.
    """
    x = bars.close
    ret = np.log(x).diff()
    out = []
    for h in range(1, 7):
        fixed = ret.iloc[-(20-h):]
        prior = bars.high.tail(21-h)
        need = np.log(prior.max() / x.iloc[-1]) / h
        avg = max(need, fixed.mean())
        lo = np.r_[fixed, np.repeat(avg, h)].std(ddof=1) * 100 * np.sqrt(252)
        known = rv.tail(253-h)
        ordered = np.sort(known)
        # Rank 62.75 (zero-based) of 252 values. The unknowns sort to the right.
        cap = .25 * ordered[62] + .75 * ordered[63]
        floor = np.quantile(np.r_[known, np.zeros(h - 1)], .25)
        # Test a concrete path reaching one paisa above the surviving maximum.
        step = np.log((prior.max() + .01) / x.iloc[-1]) / h
        extension = np.r_[ret.tail(20), np.repeat(step, h)]
        rv_path = [extension[k:k+20].std(ddof=1) * 100 * np.sqrt(252)
                   for k in range(1, h + 1)]
        hurdle = np.quantile(np.r_[known, rv_path[:-1]], .25)
        assert floor <= hurdle + 1e-9 and lo <= rv_path[-1] + 1e-9
        # In these data the rank bound is attained by each example path.
        np.testing.assert_allclose(hurdle, cap, atol=1e-10, rtol=0)
        assert (lo > cap) == (h <= 5) and (rv_path[-1] < hurdle) == (h == 6)
        # Sum and squared sum suffice to reproduce the result without a vendor feed.
        out.append(dict(sample=sample, as_of=END, spot=x.iloc[-1], marks=h,
                        known_returns=len(fixed), fixed_from=prior.index[0],
                        sum_log=fixed.sum(), sum_squared_log=fixed.pow(2).sum(),
                        remaining_high=prior.max(), high_date=prior.idxmax(),
                        min_breakout_rv_pct=lo, oldest_prior_rv=known.index[0],
                        rv_rank63=ordered[62], rv_rank64=ordered[63],
                        q25_floor_pct=floor, q25_cap_pct=cap, excluded=lo > cap,
                        example_end=prior.max() + .01, example_rv_pct=rv_path[-1],
                        example_q25_pct=hurdle))
    return pd.DataFrame(out)


# Verified accepted amounts in irregularly converted tables. Keep the exact
# tokens in the source units. One INR billion is 100 crore.
OTHER_REPOS = {
    20970: '600', 30478: '39,001', 32132: '15,503', 32162: '1,800',
    32171: '15,503', 32481: '15,007', 32508: '17,005', 33347: '11,270',
    33367: '15,004', 33368: '28,508', 33735: '10,005',
    36914: '20.00', 40842: '400.06', 40875: '81.30', 40902: '14.00',
    40906: '179.30', 40909: '382.85', 41636: '160.19', 41675: '86.25',
    47711: '150.04', 47720: '200.07', 47729: '250.08', 47740: '65.60',
}
# RBI open-market auction summaries. First tuple is purchases, second sales.
OMO = {
    5603: ((), ('3731.00',)), 5604: ((), ('2000.00',)),
    6676: ((), ('2240.00', '2000.00')), 6687: ((), ('1040.00',)),
    20991: (('1,661.420',), ()), 21226: (('5,410.919',), ()),
    21268: (('2,656.805',), ()), 27901: (('7,845.000',), ()),
    28156: (('9,997.504',), ()), 30453: (('9,477.27',), ()),
    36945: (('100.14',), ()), 41669: ((), ('100.00',)), 46939: (('125.00',), ()),
    48996: (('10,000',), ('8,501',)), 52327: (('15,000',), ('15,000',)),
    62019: (('50,000',), ()), 62090: (('50,000',), ()),
    63635: ((), ('25,000',)), 63680: ((), ('25,000',)),
}
CUTOFFS = {52322: 52327, 62018: 62019, 62084: 62090, 63633: 63635, 63679: 63680}
EARLY_SALE = {5603: 5592, 5604: 5592, 6676: 6671, 6687: 6681}


def amount(tokens, body):
    assert all(value in body for value in tokens)
    return sum(float(value.replace(',', '')) for value in tokens)


def repo(no, body):
    if no in (21166, 21244, 21291):
        assert 'Number Nil' in body and 'Bids accepted' in body
        return 0.
    if no in OTHER_REPOS:
        return amount([OTHER_REPOS[no]], body) * (100 if 'billion' in body else 1)
    (unit, values), = re.findall(
        r'^\|+Amount (?:allot+ed|accepted) \(in[| ₹`]*(billion|crore)\)\|+([0-9,. |]+|nil\|+)$',
        body, re.I | re.M)
    tokens = re.findall(r'[0-9][\d,.]*', values)
    assert tokens or 'nil' in values.lower(), no
    return amount(tokens, body) * (100 if unit.lower() == 'billion' else 1)


def results(manifest, events):
    """Use annual, untruncated Press-Releases trees. Read every matched body."""
    days = {d - k*DAY for d in events for k in range(1, 8)}
    assert min(days).year == 1999 and max(days) == END - DAY
    tree = read_json('india09index.json')
    assert not tree['truncated'] and tree['sha'] == '4df87dbdd2274e342ed65ca44dd2e8fdf4861c5c'
    shas = {r['path']: r['sha'] for r in tree['tree']}
    selected = {}
    receipts = manifest.set_index('file')
    instrument = re.compile(r'\b(?:repo|vrrr?|omo|open[ -]market|swap|t?ltro|g-sap)\b', re.I)
    result = re.compile(r'\b(?:results?|held on|cut.?offs?)\b', re.I)
    for year in range(1999, 2027):
        annual = read_json(f'india09_{year}.json')
        assert annual['sha'] == shas[str(year)] and not annual['truncated']
        for row in annual['tree']:
            path = row['path']
            if path == 'INDEX.md':
                continue
            day, _, num, title = path.split('_', 3)
            d = pd.Timestamp(day)
            assert d.year == year and d <= END
            if d not in days:
                continue
            if not (instrument.search(title) and result.search(title)):
                continue
            no = int(num)
            assert no not in selected
            name = f'rbi{no}.md'
            file = DIR / name
            raw = file.read_bytes()
            assert receipts.at[name, 'url'] == f'{RBI}{year}/{quote(path)}'
            assert receipts.at[name, 'date'] == d
            assert row['size'] == len(raw)
            assert sha1(f'blob {len(raw)}\0'.encode() + raw).hexdigest() == row['sha']
            text = raw.decode()
            assert f'doc_id: "Press-Releases_{year}_{no}"' in text and 'ocr_pages: 0' in text
            body = text.split('<!-- PAGE 1 -->', 1)[1]
            stamp = rf'{d:%b}(?:{d.strftime("%B")[3:]})?\.?\s+0?{d.day},?\s+{year}'
            assert re.search(stamp, body, re.I), name
            selected[no] = (d, title[:-3].lower(), body)

    assert {f'rbi{i}.md' for i in selected} == set(manifest.loc[manifest.role == 'RBI release', 'file'])
    ledger = []
    for no, (d, title, body) in selected.items():
        if no in CUTOFFS:
            assert selected[CUTOFFS[no]][0] == d
            continue
        inject = absorb = usd = 0.
        if no in OMO:
            if no in EARLY_SALE:
                # Older result titles omit side. The related prior notice states it.
                plan = f'rbi{EARLY_SALE[no]}.md'
                assert receipts.at[plan, 'date'] < d and 'for sale' in (DIR / plan).read_text()
            purchase, sale = OMO[no]
            scale = 100 if 'billion' in body.lower() else 1
            inject, absorb = amount(purchase, body) * scale, amount(sale, body) * scale
            kind = 'OMO'
        elif no in (46867, 62025):
            assert 'buy-sell swap' in title and 'total amount accepted' in body.lower()
            usd = amount(['5.00' if no == 46867 else '10.00'], body)
            kind = 'USD buy/sell'
        else:
            assert 'repo' in title and ('reverse' in title) == ('reverse repo' in body.lower())
            side = 'reverse' in title
            kind = ('Reverse repo' if side else 'Special repo' if 'special' in title
                    else 'Term repo' if 'term repo' in title else 'VRR')
            value = repo(no, body)
            if side:
                absorb = value
            else:
                inject = value
        ledger.append(dict(date=d, release=no, operation=kind, injection_crore=inject,
                           absorption_crore=absorb, swap_usd_bn=usd, add=inject > 0 or usd > 0,
                           drain=absorb > 0, file=f'rbi{no}.md'))

    ops = pd.DataFrame(ledger).set_index('release')
    # Detailed OMO totals must agree with separately published security allocations.
    for brief, detail in CUTOFFS.items():
        body = selected[brief][2]
        totals = [amount(re.findall(r'[0-9][0-9,]*', s), s) for s in body.splitlines()
                  if 'accepted by rbi' in s.lower()]
        row = ops.loc[detail]
        assert sorted(totals) == sorted(v for v in (row.injection_crore, row.absorption_crore) if v)
    assert set(ops.index[~ops['add'] & ~ops.drain]) == {21166, 21244, 21291, 40873, 40888, 41663, 41673, 49053}
    ops = ops.reset_index().sort_values(['date', 'release'])
    ops.to_csv(CODE / 't09_auctions.csv', index=False, float_format='%.10g')
    return ops


def reversals(manifest, ops):
    """Separate known principal maturities from a scheduled, unallocated repo."""
    receipts = manifest.set_index('file')
    mmo = (DIR / 'mmo_2026-12-16.md').read_text().replace(',', '')
    assert 'Money Market Operations as on December 16 2026' in mmo
    data = []
    for notice, result in [(64145, 64147), (64189, 64191), (64200, 64203), (64208, 64209)]:
        plan, award = f'rbi{notice}.md', f'rbi{result}.md'
        day = receipts.at[award, 'date']
        mat = day + 14 * DAY
        text = (DIR / plan).read_text()
        assert receipts.at[plan, 'date'] <= day <= END
        assert 'Date of Reversal' in text and mat.strftime('%B %d, %Y') in text
        assert day.strftime('%B %d, %Y') in text
        body = (DIR / award).read_text().split('<!-- PAGE 1 -->')[1]
        assert '14-day' in body and day.strftime('%B %d, %Y') in body
        allocated = repo(result, body)
        notified = int(re.search(r'Notified Amount \(in ₹ crore\)\|([\d,]+)', body)[1].replace(',', ''))
        assert str(notified) in text.replace(',', '')
        if day <= pd.Timestamp('2026-12-16'):
            assert any(f'{day:%d/%m/%Y}' in s and f'{mat:%d/%m/%Y}|{allocated:.2f}|' in s
                       for s in mmo.splitlines())
        if result != 64147:
            assert ops.set_index('release').at[result, 'injection_crore'] == allocated
        data.append(dict(notice=notice, announced=receipts.at[plan, 'date'], auction=day,
                         result=result, reversal=mat, notified_crore=notified, allotted_crore=allocated))
    # RBI 64224 is a summary of a future auction. Its size never enters the historical split.
    later, = manifest.loc[manifest.role.eq('VRR plan summary'), 'file']
    doc = (DIR / later).read_text()
    assert all(value in doc for value in ('prid=64224', '2026-12-18T19:05:00+05:30', '28-day',
            'December 21, 2026', '09:30 AM to 10:00 AM', '₹1,00,000 crore', 'January 18, 2027'))
    data.append(dict(notice=64224, announced=END, auction=pd.Timestamp('2026-12-21'),
                     result=None, reversal=pd.Timestamp('2027-01-18'),
                     notified_crore=100000, allotted_crore=np.nan))
    dates = pd.DataFrame(data)
    dates.to_csv(CODE / 't09_reversals.csv', index=False, float_format='%.10g')
    return dates


def classify(ops, event):
    before = ops[ops.date.between(event - 7 * DAY, event - DAY)]
    additions, drains = before['add'].any(), before.drain.any()
    valid = before[before['add'] | before.drain]
    ids = ' '.join(valid.release.astype(str))
    return dict(rbi_from=event - 7 * DAY, rbi_to=event - DAY,
                context=OPS[int(additions) + 2 * int(drains)], rbi_releases=ids,
                rbi_n=len(valid), rbi_dates=valid.date.nunique())


def save_groups(samples):
    """Cross the auction direction with the previous two moving averages."""
    cells = []
    for name, rows in samples.items():
        for scope, z in (('All', rows), ('First in run', rows[rows.first_in_run]),
                         ('Spaced', rows[rows.spaced])):
            def add(group, part):
                for col in RET:
                    v = part[col].dropna()
                    cells.append(dict(sample=name, scope=scope, group=group, horizon=col,
                                      first_signal=part.event.min(), last_signal=part.event.max(),
                                      last_exit=part.exit5.max() if col == RET[0] else part.exit20.max(),
                                      years=part.event.dt.year.nunique(), n=len(v), median=v.median(),
                                      mean=v.mean(), p25=v.quantile(.25), p75=v.quantile(.75),
                                      up=v.gt(0).sum(), down=v.lt(0).sum(), flat=v.eq(0).sum()))
            add('All', z)
            add('Any matched', z[z.rbi_n > 0])
            for side in OPS:
                add(side, z[z.context == side])
            for f in ['ma50', 'ma200', 'india_y5', 'india_y21']:
                add(f + ' > 0', z[z[f] > 0])
                add(f + ' <= 0', z[z[f] <= 0])
            for flag in ['AA', 'AB', 'BA', 'BB']:
                part = z[(z.ma50 == (flag[0] == 'A')) & (z.ma200 == (flag[1] == 'A'))]
                add(flag, part)
                for side in OPS:
                    add(flag + ' / ' + side, part[part.context == side])
    df = pd.DataFrame(cells)
    df.to_csv(CODE / 't09_groups.csv', index=False, float_format='%.10g')


def draw(gate, r):
    fig = plt.figure(figsize=(10.4, 4.25))
    fig.text(.025, .95, 'USDINR needs at least six more marks to meet both tests',
             size=15, weight='bold', va='top')
    fig.text(.025, .866, 'Closing marks  ·  18 Dec 2026  ·  92.295 USDINR  ·  20-mark RV of 6.32% against a 4.23% lower quartile',
             color=GREY, size=10, va='top')
    ax = fig.add_axes([.072, .225, .375, .475])
    ax.set_title('Minimum RV to reach a new high', fontsize=10.5, pad=13)
    ax.set_ylim(2.93, 7.19)
    ax.set_yticks([3, 4, 5, 6, 7], ['3%', '4%', '5%', '6%', '7%'])
    ax.set_xlim(.69, 6.45)
    ax.set_xticks(range(1, 7), [f'+{i}' for i in range(1, 7)])
    ax.set_xlabel('Subsequent USDINR marks', fontsize=9, labelpad=5)
    ax.grid(axis='y')
    low, high = gate.min_breakout_rv_pct, gate.q25_cap_pct
    ax.axhspan(2.93, high.iloc[-1], color='#e6f3f1', zorder=0)
    ax.plot([.69, 6.45], high.iloc[[0, -1]], color=TEAL, lw=1.3, ls='--')
    ax.text(.92, high.iloc[0] - .26, '4.23% cap on the RV cutoff', fontsize=8.5,
            weight='bold', va='top', color=TEAL)
    ax.plot(gate.marks, low, color=NAVY, lw=1.6, zorder=3)
    for k, v in enumerate(low, 1):
        color = TEAL if k == 6 else NAVY
        ax.scatter(k, v, s=55, color=color, ec='white', lw=1.1, zorder=4)
        ax.annotate(f'{v:.2f}', (k, v), xytext=((8 if k == 6 else 0), 8),
                    textcoords='offset points', ha='center', weight='bold',
                    size=8.5, color=color, zorder=4)
    fwd = fig.add_axes([.632, .225, .34, .475])
    fwd.set_title('Median move from breakout', fontsize=10.5, pad=13)
    fwd.set_xlim(-.5, .53)
    fwd.set_ylim(-.52, 3.87)
    fwd.set_xticks([-.5, -.25, 0, .25, .5], ['−0.50%', '−0.25%', '0', '+0.25%', '+0.50%'])
    fwd.tick_params(axis='x', labelsize=8)
    fwd.set_xlabel('RBI auction results in the previous 7 calendar days', fontsize=8.5, labelpad=5)
    fwd.grid(axis='x')
    fwd.axvline(0, color=GREY, lw=.95)
    labels = []
    for i, side in enumerate([OPS[1], OPS[2], OPS[3], OPS[0]]):
        z = r[r.context == side]
        labels.append(f'{side}  ({len(z)})')
        a, b = z[list(RET)].median()
        y = 3 - i
        fwd.plot([a, b], [y, y], color='#adbfc9', lw=2)
        fwd.scatter(a, y, marker='s', s=42, color=NAVY, zorder=5,
                    label='+5 marks' if i == 0 else None)
        fwd.scatter(b, y, s=57, color=BRICK if b < 0 else TEAL, zorder=5, edgecolor='white', lw=.7)
        fwd.text(b, y - .23, fmt(b) + '%', ha='center', va='top', fontsize=8.5,
                 color=BRICK if b < 0 else TEAL, weight='bold')
    fwd.scatter([], [], marker='o', s=43, color=GREY, label='+20 marks')
    fwd.set_yticks([3, 2, 1, 0], labels)
    fwd.tick_params(axis='y', labelsize=8.8, pad=9)
    fwd.spines['bottom'].set_visible(False)
    fwd.legend(ncol=2, loc='upper center', bbox_to_anchor=(.5, 1.075),
               handletextpad=.3, columnspacing=1.6, fontsize=8.5)
    finish(fig, '09', 'Fed H.10 noon NY, then Yahoo hourly marks on 14–18 Dec. Recompute if replaced. '
           'Right covers 189 overlapping signals from 2 Feb 1999 to 18 Dec 2026. '
           'Positive auction awards only. Unmatched weeks can include other RBI activity.')


def show(z):
    return ' / '.join(fmt(z[k].median()) for k in RET) + f' ({len(z)})'


def dstr(d):
    return d.strftime('%d %b %Y').lstrip('0')


def evidence(samples, targets, bars, bounds, par, quality, ops, cash):
    r, hourly = samples.values()
    main = targets[SERIES[0]]
    g, h = bounds
    status, line, trends, rates = [], [], [], []
    for name, tg in targets.items():
        status.append([name, f'{dstr(tg.high_from)} → {dstr(tg.high_to)}',
                       f'{tg.previous_high:.4f}', f'{tg.rv20_pct:.3f}%',
                       f'{dstr(tg.q_from)} → {dstr(tg.q_to)}', f'{tg.q25_pct:.3f}%'])
    for i, j in zip(g.itertuples(), h.itertuples(), strict=True):
        line.append([f'+{i.marks}', i.known_returns, f'{i.remaining_high:.2f}',
                     f'{i.min_breakout_rv_pct:.4f}%', f'{i.q25_cap_pct:.4f}%',
                     f'{j.remaining_high:.4f}', f'{j.min_breakout_rv_pct:.4f}%',
                     f'{j.q25_cap_pct:.4f}%'])
    for j in ['AA', 'AB', 'BA', 'BB']:
        def trend(z):
            return z[(z.ma50 == (j[0] == 'A')) & (z.ma200 == (j[1] == 'A'))]
        trends.append([j, show(trend(r)), show(trend(hourly))])
    for f, label in [('india_y5', 'India 2y, 5 marks'), ('india_y21', 'India 2y, 21 marks')]:
        rates.append([label, show(r[r[f] > 0]), show(r[r[f] <= 0]), r[f].isna().sum()])
    filters = []
    for label, cond in [('All', lambda z: z), ('First in a run', lambda z: z[z.first_in_run]),
                        ('Spaced', lambda z: z[z.spaced]),
                        ('Any matched', lambda z: z[z.rbi_n > 0])]:
        filters.append([label, show(cond(r)), show(cond(hourly))])
    for side in OPS:
        filters.append([side, show(r[r.context == side]), show(hourly[hourly.context == side])])
    for side in OPS:
        filters.append(['Spaced · ' + side, show(r[r.spaced & (r.context == side)]),
                        show(hourly[hourly.spaced & (hourly.context == side)])])
    valid = ops[ops['add'] | ops.drain]
    latest = valid[valid.date.between(main.rbi_from, main.rbi_to)]
    assert latest.operation.eq('VRR').all() and latest.release.tolist() == [64191, 64203, 64209]
    awards = ' + '.join(f'{x:,.0f}' for x in latest.injection_crore)
    maturities = [[int(v.notice), v.auction.date(), f'{v.notified_crore:,.0f}',
                   'Pending' if pd.isna(v.result) else f'{v.allotted_crore:,.0f}',
                   '—' if pd.isna(v.result) else int(v.result), v.reversal.date()]
                  for v in cash.itertuples()]
    intervals = []
    for day, v in hourly.iterrows():
        intervals.append([day.date(), f'{v.end_hour_ny:.0f}:00', f'{v.entry:.4f}',
                          f'{v.previous_high:.4f}', f'{v.rv20_pct:.2f} / {v.q25_pct:.2f}',
                          v.context, fmt(v[RET[0]]), fmt(v[RET[1]])])
    first, n, bad = quality
    short = bars[1]
    note = f"""# USDINR · what would let the breakout qualify?

[Scan](../stands_out.md) · [C12 splits and nearest dates](t09_states.md) · [Sources](t09_sources.csv) · [Signal ledger](t09_events.csv)

## Friday 18 December 2026

At 17:00 New York, USDINR was {main.level:.3f}. Both rules failed on both clocks. Compare the observed mark with the maximum over the **previous** 20 observations. Annualise the sample standard deviation of 20 daily log returns ending on the signal by multiplying by √252, then express it in percent. It must be strictly below the interpolated 25th percentile of the previous 252 such RV estimates. The prior high excludes the current mark. Ties fail.

{table(['Rule', 'Previous 20', 'High', 'Current RV', 'Previous 252 RV estimates', '25th pct'], status)}

The main series uses US Federal Reserve H.10 noon New York **reference rates as close proxies** through 11 Dec, then the last Yahoo hourly indications ending 15:00, 17:00, 15:00, 16:00 and 17:00 New York on 14–18 Dec. A later H.10 replacement of that week can change the result. The second rule uses only Yahoo hourly bars aggregated by the weekday session ending at 17:00 New York. It compares the last observed hourly close by that cut with the maximum recorded intraday high of the prior 20 sessions. Neither source guarantees a tradeable Indian close.

## The first possible signal is six marks away

Hold the 18 Dec history fixed. At horizon h, **20 − h** known returns survive. The final price must exceed the highest surviving mark from the prior 20. Holding the sum of new log returns fixed, equal new returns minimise squared deviations. Set that common return to the larger of the surviving returns’ mean and log(remaining high ÷ spot) ÷ h. This gives a lower bound on breakout RV. The true test requires strictly clearing the high. Higher intervening highs can only make that harder.

For each h separately, the previous 252-estimate window contains 253 − h known values and h − 1 future RV estimates. Rank the latter above all known values for the largest possible lower-quartile threshold. The cap is the same at all six horizons within each clock. In [each example path](t09_bounds.csv) the price moves in equal log steps to one paisa above the remaining high, with no higher intervening print. Those paths attain the caps on both clocks. The first feasible examples are at +6.

To reproduce the bound from the table of inputs, let S and Q be the sum of the fixed log returns and the sum of their squares. With a equal to the chosen per-step return, the RV floor in percent is `100 × √(252 × [Q + h × a² − (S + h × a)² / 20] / 19)`. The 25th percentile cap weights the 63rd and 64th lowest known RV values by 25% and 75%.

{table(['Marks', 'Known returns', 'Mark high', 'RV floor', 'Cutoff cap', 'Intraday high', 'RV floor', 'Cutoff cap'], line)}

Both high thresholds for the next mark drop as the oldest high rolls off. The main series still has the 27 Nov mark of {g.remaining_high.iloc[0]:.2f} in its window through +5. The horizon counts new observations after the 18 Dec cut. Holiday calendars may differ.

## Forward outcomes

Medians in percent from the signal mark to **+5 / +20** subsequent observations (n for both). Positive means a weaker rupee. The long sample screens 2 Feb 1999–18 Dec 2026 after a 2 Jan 1998 start. The intraday series screens 8 Jan–18 Dec 2026 after a 24 Dec 2024 start. Each counts its own observed calendar. The first signal in each run follows a day that did not qualify. Spacing takes the earliest signal then skips every date through its +20 mark and repeats before splitting by auctions. [Means, medians, quartiles, direction counts and crossed groups](t09_groups.csv)

{table(['Filter', 'Closing marks', 'Intraday highs'], filters)}

**Prior trend** uses the last observed mark before each signal. A means above and B at or below, in 50-day then 200-day order. Both 18 Dec states were BB. All {len(hourly)} intraday-high signals had AA, so that series has no comparable BB event.

In the closing-mark sample, the +20 median was flat across {len(r)} signals, but the mean was {fmt(r[RET[1]].mean())}%. The middle half ran from {fmt(r[RET[1]].quantile(.25))}% to {fmt(r[RET[1]].quantile(.75))}%. A fade would have carried meaningful upside risk in USDINR.

{table(['50 / 200', 'Closing marks', 'Intraday highs'], trends)}

The [standard comparison](t09_states.md) uses US 2y. The two alternative rows below use the FBIL government bond 2y semiannual par yield for the closing-mark sample. Measure changes over the last 5 and 21 local marks through the pre-signal valuation date, subject to a five-calendar-day staleness limit. Exact publication times are unavailable. The daily archive starts {dstr(par.index[0])}. The two public histories coincide on 19 Oct 2026. At 18 Dec, its 5- and 21-observation changes were {fmt(main.india_y5, 0)} bp from {dstr(par.index[-6])} and {fmt(main.india_y21, 0)} bp from {dstr(par.index[-22])}. The 2010–26 CFTC futures-only TFF files yielded no matching rupee contract.

{table(['Alternative split', 'Yield rose', 'Flat or fell', 'Missing'], rates)}

## Auction records

Use **D−7 to D−1 calendar days** on the dated Indian releases, excluding the signal date. This clock uses the reported auction results, independent of cash settlement, maturity or any later net liquidity measure. A positive allotment on a named term, special or variable-rate repo, open-market purchase or USD buy/sell auction counts as injection. A positive variable-rate reverse repo or open-market sale counts as absorption. A two-sided auction or awards in both directions within the week count as both. Exclude routine fixed-rate facilities, generic LAF reports, advance notices and zero awards. A week with no match can include other RBI activity, including FX intervention.

The [release ledger](t09_auctions.csv) covers only windows needed by a signal or Friday’s reference. The public transcript mirror provides untruncated annual title indexes from 1999 through 17 Dec 2026. The release text dates agree with the indexed dates for the matched results. The sample includes {len(ops)} distinct reports after matching {len(CUTOFFS)} additional cutoff releases to detailed results. Of these reports, {len(valid)} have positive awards and {len(ops)-len(valid)} show zero or nil. Notices 5592, 6671 and 6681 confirm the side of four older OMO results. Security-level cutoffs reconcile to totals where both releases were available. The ledger reports gross rupee allotments or OMO face values in crore and swaps in USD billions. No cash amounts are netted across instruments. The original PDFs and completeness of the third-party archive could not be independently verified. A title screen can miss differently labelled operations.

For 11–17 Dec 2026 there were three 14-day repo allotments on 14, 16 and 17 Dec, respectively **{awards} crore**, or ₹{latest.injection_crore.sum()/100000:.3f}tn gross. The last injection-only signal in the long series occurred on {dstr(r[r.context == OPS[1]].index[-1])}. That split spans {r[r.context == OPS[1]].index.year.nunique()} years with qualifying observations. Policy, funding and volatility regimes differ across groups.

## RBI funding through year-end

As of the 18 Dec cut, the four identified December 14-day repos have **₹{cash.allotted_crore.sum()/100000:.3f}tn** of scheduled principal reversals over 21–31 Dec. The 8 Dec award sits outside the seven-day historical filter. RBI’s 16 Dec Money Market Operations table, published 17 Dec, also shows the first three amounts and maturities. These are gross amounts before any replacement auctions or offsetting facilities. [Reversal dates and source IDs](t09_reversals.csv)

{table(['Notice', 'Auction date', 'Offered ₹ crore', 'Awarded ₹ crore', 'Result', 'Reversal date'], maturities)}

A secondary summary of RBI notice 64224 dated 18 Dec at 19:05 IST reports a 28-day auction for Monday 21 Dec at 09:30–10:00 IST (12:00–12:30 SGT). Its ₹1tn notified size would almost cover Tuesday’s reversal if fully allotted. The original notice and size still need confirmation. This plan has no result at the Friday cutoff and is excluded from the historical split. Watch for a replacement of the larger 30 Dec maturity.

## Intraday cross-check

The Yahoo daily file had {bad:,} closes outside its reported range among {n:,} complete bars from {dstr(first)} through 18 Dec 2026, so it was excluded. The hourly file has {len(short)} observed sessions from 24 Dec 2024 through 18 Dec 2026. Its last bar ends at 17:00 NY on {short.end_hour.eq(17).sum()} of them. Median coverage is {short.hours.median():.0f} hourly bars per session. No sessions were observed on 13–14 Jul 2026. Gaps can understate intraday highs. No missing marks are filled. Yahoo limits rolling intraday history. The script verifies the normalised numeric fields and stops if they change or expire.

**All qualifying dates on this clock** use the rate at the indicated hourly bar end in New York. The last two columns show cumulative moves in percent from that mark, with exact exit dates in the signal ledger. The eight observations reduce to two starts after spacing, in January and September 2026.

{table(['Signal', 'NY end', 'USDINR', 'Prior high', 'RV / p25 %', 'RBI week', '+5 %', '+20 %'], intervals)}
"""
    (CODE / 't09_audit.md').write_text(note)


def main():
    manifest = inputs()
    bars, quality = quotes()
    par = indian_par(manifest)
    samples, targets, bounds = {}, {}, []
    for label, b in zip(SERIES, bars, strict=True):
        rows, ref, rv, start = scan(b, par)
        samples[label] = rows
        targets[label] = ref
        bounds.append(bound(b, rv, label))
    pd.concat(bounds, ignore_index=True).to_csv(CODE / 't09_bounds.csv', index=False,
                                               float_format='%.12g')
    dates = {END}.union(*[set(z.index) for z in samples.values()])
    ops = results(manifest, dates)
    nearby = pd.DataFrame.from_dict({d: classify(ops, d) for d in sorted(dates)}, orient='index')
    for label, b in zip(SERIES, bars, strict=True):
        rows = samples[label] = samples[label].join(nearby)
        ref = targets[label] = pd.concat([targets[label], nearby.loc[END]])
        high = ('the highest of the previous 20 close proxies (H.10 noon NY, then Yahoo hourly on 14–18 Dec 2026)'
                if label == SERIES[0] else 'the highest hourly high across the previous 20 observed Yahoo sessions ending at 17:00 NY')
        window = (f'{dstr(b.index[272])} through {dstr(END)}. The signal mark must exceed {high}. '
                  '20-return annualised log RV through the signal must be below the prior 252 estimates’ 25th percentile. '
                  'Percent from the signal mark to +5 and +20 subsequent marks. C12 state ends one mark earlier. '
                  'US controls stop a day earlier for marks before 16:00 NY. US 2y in bp, no identified INR TFF contract. '
                  'RBI labels cover positive auction awards in the preceding seven calendar days. '
                  'Friday is a comparison state for the next mark and did not qualify. [Details](t09_audit.md)')
        record('09', 'USDINR', rows, ref, RET, window, label='USDINR · ' + label)
    save_groups(samples)
    cash = reversals(manifest, ops)
    evidence(samples, targets, bars, bounds, par, quality, ops, cash)
    r, hourly = samples.values()
    target = targets[SERIES[0]]
    gate = bounds[0].iloc[4]
    draw(bounds[0], r)

    def row(label, z):
        return [label, len(z), fmt(z[RET[0]].median()), fmt(z[RET[1]].median()),
                int(z[RET[1]].gt(0).sum())]
    content = [row('All', r), row('Above 200-day mean', r[r.ma200 == 1]),
               row('At or below', r[r.ma200 == 0])]
    content.extend(row(side, r[r.context.eq(side)]) for side in (*OPS[1:], OPS[0]))
    tab = table(['Prior state or RBI week', 'n', '+5 %', '+20 %', 'Up at +20'], content)
    inject = r[r.context.eq(OPS[1])]
    gross = ops.loc[ops.date.between(target.rbi_from, target.rbi_to), 'injection_crore'].sum() / 100000
    body = f"""**With Friday’s history fixed, the next five marks cannot qualify.** At 17:00 NY on 18 Dec, USDINR was {target.level:.3f}, {100*(1-target.level/target.previous_high):.2f}% below its prior 20-mark high of {target.previous_high:.2f}. Annualised 20-mark RV was {target.rv20_pct:.2f}% versus the previous 252 estimates’ {target.q25_pct:.2f}% lower quartile. Even at +5, clearing the remaining 27 Nov high of {gate.remaining_high:.2f} puts the RV floor near {gate.min_breakout_rv_pct:.2f}% versus a maximum cutoff of {gate.q25_cap_pct:.2f}%. Recalculate if H.10 replaces the 14–18 Dec Yahoo marks.

Medians from a new 20-mark closing high with RV below that quartile to +5 / +20 marks, 2 Feb 1999–18 Dec 2026. H.10 noon NY proxies through 11 Dec. Trend ends one mark earlier. RBI rows use positive auction results dated 1–7 calendar days before the signal.

{tab}

**Watch the RBI roll.** A secondary notice summary puts Monday’s 28-day repo at ₹1tn, close to the 22 Dec reversal if fully allotted. Another ₹{gross:.3f}tn gross reverses on 28, 30 and 31 Dec, including ₹{cash.allotted_crore.iloc[2]/100000:.3f}tn on the 30th. The last injection-only breakout was {dstr(inject.index[-1])}. Separately, USDINR fell at +20 after {hourly[RET[1]].lt(0).sum()}/{len(hourly)} breaks of prior intraday highs over 8 Jan–18 Dec 2026, just {hourly.spaced.sum()} non-overlapping starts. [Bounds, trend and RBI records](code/t09_audit.md) · [Sources](code/t09_sources.csv)"""
    publish('09', title='USDINR · low-volatility breakouts', body=body,
            headline='With 18 Dec 2026 history fixed, no low-RV USDINR breakout is possible in the next five marks. '
                     f'The median +20 move from {len(r)} qualifying marks since 2 Feb 1999 was {fmt(r[RET[1]].median())}%.',
            n=len(r), caveat='Overlapping noon NY proxies. The 14–18 Dec Yahoo inputs may change when H.10 updates.',
            assets=['USDINR'],
            wanted=['USDINR · A continuous, timed onshore OHLC history and the original RBI auction PDFs. '
                    'RBI and FBIL are outside the allowlist. Verify the 21 Dec auction terms in RBI notice 64224. Stooq returned a browser check. '
                    'The C12 MT4 and MT5 archives have no INR series and the corresponding OANDA mirror paths returned 404. '
                    'Yahoo daily ranges were inconsistent and hourly data have gaps.'])
    print('USDINR', {name: (len(z), int(z.spaced.sum())) for name, z in samples.items()})


if __name__ == '__main__':
    main()
