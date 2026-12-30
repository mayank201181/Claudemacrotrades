"""D11.9. Narrow replayable cuts of public FX, cash and HG bars, all clocks in UTC."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re

import exchange_calendars as xc
import numpy as np
import pandas as pd
import requests

from sources import BASE, CODE, END, NY, WORK, read_git

DIR = WORK / 't09'
FX = ('USDCNH', 'AUDUSD')
SYMS = {'HSCEI': '^HSCE', 'CSI300': '000300.SS', 'HG': 'HG=F'}
VENUES = {'HSCEI': 'XHKG', 'CSI300': 'XSHG', 'USDCNH': '24/5', 'AUDUSD': '24/5', 'HG': 'CMES'}
MINUTE = pd.Timedelta(minutes=1)
HOUR = pd.Timedelta(hours=1)
PINS = pd.read_csv(CODE / 't09_sources.csv', index_col='file')


def export(frame, stem):
    frame.to_csv(CODE / f't09_{stem}.csv', index=False, float_format='%.12g', lineterminator='\n')


def read(name):
    """Rolling Yahoo quotes replay from the saved extract. Immutable GitHub files can be fetched."""
    path = DIR / name
    pin = PINS.loc[name]
    assert Path(name).name == name
    if not path.exists():
        assert re.match(r'https://raw\.githubusercontent\.com/[^/]+/[^/]+/[a-f0-9]{40}/', pin.url)
        DIR.mkdir(exist_ok=True, parents=True)
        r = requests.get(pin.url, allow_redirects=False, timeout=90)
        r.raise_for_status()
        assert sha256(r.content).hexdigest() == pin.sha256
        path.write_bytes(r.content)
    assert sha256(path.read_bytes()).hexdigest() == pin.sha256
    return path


def schedule():
    """The repository preserves the exact China NBS annual-grid row and print time."""
    rows = pd.read_csv(BytesIO(read_git(BASE, 'countries/calendar.csv')))
    china, = rows.loc[(rows.country == 'China') & (rows.indicator == 'pmi')].itertuples()
    assert 'December 31/Thu | 9:30' in china.evidence and 'ReleaseCalendar' in china.source_url
    release = pd.Timestamp(china.release_date + ' ' + china.release_time_local, tz=china.tz)
    assert release == pd.Timestamp('2026-12-31T01:30Z')
    out = []
    for a, key in VENUES.items():
        session = xc.get_calendar(key, start='2011-01-01', end='2026-12-31').schedule.loc[china.release_date]
        assert session.open <= release < session.close
        out.append(dict(asset=a, calendar=key, version=xc.__version__, release=release,
                        source=china.source_url, evidence=china.evidence,
                        session_start_utc=session.open, session_end_utc=session.close,
                        phase='opens' if session.open == release else 'open'))
    export(pd.DataFrame(out), 'calendar')
    return china.source_url


def surprises():
    names = ['when', 'ccy', 'impact', 'series', 'actual', 'survey', 'previous']
    ff = pd.read_csv(read('ff.csv'), names=names, low_memory=False)
    s = ff[(ff.ccy == 'CNY') & (ff.series == 'Manufacturing PMI') & ff.survey.notna()].copy()
    s['when'] = pd.to_datetime(s.when, utc=True)
    s['event'] = s.when.dt.tz_convert('Asia/Shanghai').dt.tz_localize(None).dt.normalize()
    # Historically released on 1 Jan for the preceding December, then at month-end.
    assert (s.event.dt.day.le(4) | s.event.dt.day.ge(25)).all()
    s['reference'] = (s.event - pd.Timedelta(days=10)).dt.to_period('M').astype(str)
    s['clock_SGT'] = s.when.dt.tz_convert('Asia/Shanghai').dt.strftime('%H:%M')
    s = s.sort_values('event').reset_index(drop=True)
    s[['actual', 'survey']] = s[['actual', 'survey']].astype(float)
    s['source'] = 'ff.csv'
    s['investing_survey'] = np.nan
    s['forexlive_survey'] = np.nan
    # The contemporaneous survey is in FF's other PMI row on 30 April 2021.
    # Retain the raw forecasts beside the number used in the classification.
    s['ff_survey'] = s.survey
    s['ff_other_pmi'] = np.nan
    alt = pd.read_csv(read('investing2021.csv'))
    mask = (alt.Date == '2021-04-30') & (alt['Cur.'] == 'CNY') & alt.Event.str.startswith('Manufacturing PMI')
    row, = alt[mask].itertuples()
    assert float(row.Forecast) == 51.7 and float(row.Actual) == 51.1
    s.loc[s.event == '2021-04-30', 'investing_survey'] = float(row.Forecast)
    # Dated contemporaneous secondary calendar at 01:01 UTC. No URLs in the archive are followed.
    post = read('forexlive-2021.csv').read_text().splitlines()[18714]
    assert post.startswith('1387934990021939202,') and '2021-04-30,02:01:02,+0100' in post
    assert 'Manufacturing 51.1 (vs. expected 51.8)' in post
    s.loc[s.event == '2021-04-30', 'forexlive_survey'] = 51.8
    assert s.loc[s.event == '2021-04-30', 'survey'].item() == 55.9
    other = ff[(ff.ccy == 'CNY') & (ff.series == 'Non-Manufacturing PMI') &
               ff.when.str.startswith('2021-04-30 01:00:00')]
    assert len(other)==1 and float(other.survey.item()) == 51.8
    pick = s.event.eq('2021-04-30')
    s.loc[pick, 'ff_other_pmi'] = float(other.survey.item())
    s.loc[pick, 'survey'] = s.loc[pick, 'forexlive_survey']
    s.loc[pick, 'source'] = 'forexlive-2021.csv line 18715'
    s['surprise'] = (s.actual - s.survey).round(8)
    # C12 history excludes the print itself. Dated consensus only, no previous reading.
    lower = s.event.searchsorted(s.event - pd.DateOffset(years=3))
    s['prior_n'] = np.arange(len(s)) - lower
    s['sd'] = [s.surprise.iloc[j:i].std() if i-j >= 12 else np.nan for i, j in enumerate(lower)]
    s['z'] = s.surprise / s.sd.replace(0, np.nan)
    s['group'] = np.select([s.z >= 1, s.z <= -1], ['Beat', 'Miss'], default='Ordinary')
    s['in_scan'] = s.event.between('2012-01-01', END)
    cols = ['event', 'clock_SGT', 'reference', 'source', 'actual', 'survey', 'surprise',
            'prior_n', 'sd', 'z', 'group', 'ff_survey', 'ff_other_pmi', 'investing_survey', 'forexlive_survey', 'in_scan']
    s.loc[s.z.isna(), 'group'] = 'Warm-up'
    export(s[cols], 'surprises')
    data = s.loc[s.in_scan, cols + ['when']].copy().reset_index(drop=True)
    assert data.z.notna().all() and data.event.is_unique
    assert data.reference.tolist() == list(pd.period_range('2011-12', '2026-11', freq='M').astype(str))
    return data


def yahoo(name, step):
    q, = json.loads(read(f'{name}_{step}.json').read_text())['chart']['result']
    assert q['meta']['symbol'] == SYMS[name]
    t = pd.to_datetime(q['timestamp'], unit='s', utc=True)
    x = pd.Series(q['indicators']['quote'][0]['close'], index=t)
    assert t.is_unique and t.is_monotonic_increasing
    tail = x.groupby(t.tz_localize(None).normalize()).count().reindex(pd.date_range('2026-12-22', END))
    assert tail.gt(0).all()
    return x


def quote_ending(x, t, tolerance):
    """Latest available bar ending by t, with an explicit age cap. Never look forward."""
    i = x.index.searchsorted(t, side='right') - 1
    if i < 0 or t - x.index[i] > tolerance or pd.isna(x.iloc[i]):
        return pd.NaT, np.nan
    return x.index[i], float(x.iloc[i])


def extract(ledgers, refresh=False):
    """On replay the checked extract covers Yahoo's rolling two-year limit.
    To recreate it, restore the six verified Yahoo captures under .work/t09 and call with
    refresh=True. All other bars use commit-pinned public archives.
    """
    path = CODE / 't09_bars.csv'
    if path.exists() and not refresh:
        assert sha256(path.read_bytes()).hexdigest() == '6cf26241726cdc0eff6f85277b031c6ce09561a4e1699651172097eb3d463981'
        return pd.read_csv(path, parse_dates=['event', 'start_utc', 'end_utc'])
    hours = {a: yahoo(a, '1h') for a in SYMS}
    short = {a: yahoo(a, '5m') for a in SYMS}
    hg = pd.read_csv(read('hg_1min.csv'), index_col='datetime').close
    hg.index = pd.to_datetime(hg.index, utc=True) + MINUTE
    rows = []
    for a, panel in ledgers.items():
        for r in panel.itertuples():
            if pd.isna(r.d0_date):
                continue
            day, ts = r.d0_date, r.when
            origin, first, start, end, label, src = np.nan, np.nan, pd.NaT, pd.NaT, '', ''
            if a in FX:
                # Closed at release: last trading close through the first hour of the next NY session.
                closed = day > r.event
                if closed:
                    start = (day - pd.Timedelta(days=1) + 17*HOUR).tz_localize(NY).tz_convert('UTC')
                else:
                    start = ts
                end = start + HOUR
                src = f'{a}_{(end-MINUTE):%Y-%m}.parquet'
                if src not in PINS.index:
                    continue
                raw = pd.read_parquet(read(src), columns=['time', 'close'])
                x = pd.Series(raw.close.to_numpy(), index=pd.to_datetime(raw.time, unit='s', utc=True) + MINUTE)
                assert x.index.is_unique and x.index.is_monotonic_increasing
                if closed:
                    # 17:00 NY is the standard restart. Delayed holiday openings are actual quotes.
                    i = x.index.searchsorted(start, side='right')
                    if i == len(x) or x.index[i] > start + 4*HOUR:
                        continue
                    end = x.index[i] - MINUTE + HOUR
                end, first = quote_ending(x, end, 30*MINUTE)
                if closed:
                    label = 'prior close to NY reopening +30–60m'
                    start, origin = r.prior_utc, r.prior_close
                else:
                    label = 'FX M1'
                    start, origin = quote_ending(x, start, 5*MINUTE)
            elif a in ('HSCEI', 'CSI300'):
                # Indices have no continuous pre-open bar. Preserve the gap from the previous close.
                session = day.tz_localize('Asia/Shanghai').tz_convert('UTC') + 9*HOUR + 30*MINUTE
                assert session >= ts
                start, origin = r.prior_utc, r.prior_close
                end, first = session + HOUR, hours[a].get(session, np.nan)
                src, label = a + '_1h.json', 'prior close to 10:30 SGT'
                if session in short[a].index:
                    check = short[a].get(end - 5*MINUTE, np.nan)
                    if np.isfinite(check):
                        assert abs(check / first - 1) < .0005
            else:
                if day > r.event:
                    # At a weekend use the gap and first trading hour after Sunday 18:00 NY.
                    if r.event.weekday() < 5:
                        continue
                    session = (r.event + pd.Timedelta(days=6-r.event.weekday()) + 18*HOUR).tz_localize(NY).tz_convert('UTC')
                    start = r.prior_utc
                    origin = hours[a].get(start-HOUR, np.nan)
                    end, first = session + HOUR, hours[a].get(session, np.nan)
                    src, label = 'HG_1h.json', 'prior close to NY reopening +60m'
                elif ts in hg.index:
                    start, end = ts, ts + HOUR
                    origin, first = hg.get(start), hg.get(end, np.nan)
                    label, src = 'HG M1', 'hg_1min.csv'
                elif ts - 5*MINUTE in short[a].index:
                    start, end = ts, ts + HOUR
                    origin, first = short[a].get(start - 5*MINUTE), short[a].get(end - 5*MINUTE, np.nan)
                    label, src = 'HG M5', 'HG_5m.json'
                else:
                    start = ts.floor('h')
                    end = start + HOUR
                    origin = hours[a].get(start-HOUR, np.nan)
                    first = hours[a].get(start, np.nan)
                    label, src = 'HG H1 coarse', 'HG_1h.json'
            if not (np.isfinite(origin) and np.isfinite(first)):
                continue
            assert start <= ts < end and (day > r.event or 30*MINUTE <= end-ts <= 90*MINUTE)
            # HG=F intraday and daily series can point at different contract months.
            # Price both legs to 13:00 NY within the same intraday tape.
            d0_mark = d1_mark = np.nan
            if a == 'HG':
                for n, d in enumerate([day, r.next_date]):
                    if pd.isna(d):
                        continue
                    c = (d + 13*HOUR).tz_localize(NY).tz_convert('UTC')
                    if label == 'HG M1':
                        _, mark = quote_ending(hg, c, 5*MINUTE)
                    elif label == 'HG M5':
                        mark = short[a].get(c - 5*MINUTE, np.nan)
                    else:
                        mark = hours[a].get(c - HOUR, np.nan)
                    if n == 0:
                        d0_mark = mark
                    else:
                        d1_mark = mark
            rows.append(dict(asset=a, event=r.event, bar_source=src, clock=label, start_utc=start,
                             end_utc=end, before=origin, first=first, hg_d0=d0_mark, hg_next=d1_mark))
    out = pd.DataFrame(rows)
    assert not out.duplicated(['asset','event']).any()
    export(out, 'bars')
    return pd.read_csv(path, parse_dates=['event', 'start_utc', 'end_utc'])
