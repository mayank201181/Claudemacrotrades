"""USDJPY around the New Year bank shutdown. Run t02_report.py to rebuild all outputs."""
from __future__ import annotations

import io
import json
import re
from functools import lru_cache
from zipfile import ZipFile

import numpy as np
import pandas as pd

import common
from t02_inputs import DAY, D, T, TMP, INPUTS, SAM, blob, jgb, freeze, market, raw, receipts, sessions

HOUR = pd.Timedelta(hours=1)
MINUTE = pd.Timedelta(minutes=1)
NY = 'America/New_York'
CUT = T('2026-12-28')


def ret(a, b):
    return 100 * (b / a - 1)


@lru_cache(None)
def ny_close(d):
    return (d + 17*HOUR).tz_localize(NY).tz_convert('UTC').tz_localize(None)


def previous_fri(d):
    return d if d.weekday() < 5 else d - pd.offsets.BDay()


def fx_calendar(d, e):
    days = pd.bdate_range(d, e)
    return days[~days.strftime('%m-%d').isin(['01-01', '12-25'])]


def fed_noon():
    """Date-only supplement. No conversion of H.10 into a Tokyo or New York closing price."""
    text = raw('usdja.html').decode()
    rows = re.findall(r'<th [^>]*>\s*(\d+-[A-Z]+-\d{2})\s*</th>\s*<td [^>]*>\s*([0-9.]+|ND)', text)
    dt, px = zip(*rows)
    recent = pd.Series(pd.to_numeric(list(px), errors='coerce'),
                       index=pd.to_datetime(dt, format='%d-%b-%y')).sort_index()
    with ZipFile(common.CACHE/'h10.zip') as archive:
        xml = archive.read("H10_data.xml").decode()
    body = xml.split('SERIES_NAME="RXI_N.B.JA"')[1].split('SERIES_NAME=')[0]
    obs = re.findall(r'OBS_VALUE="([0-9.-]+)" TIME_PERIOD="([0-9-]+)"', body)
    daily = pd.Series({T(d): float(v) if float(v)>0 else np.nan for v, d in obs})
    overlap = (recent-daily).abs().dropna()
    assert len(overlap)>5000 and overlap.max()<.01
    return daily.sort_index().loc['1990':CUT]


def noon_panel(ev, controls):
    x = fed_noon()
    # Known US holidays and missing fixings are retained as ND. Do not move any endpoint.
    def at(d, e):
        if pd.isna(d) or d not in x or e not in x:
            return np.nan
        path = x.reindex(fx_calendar(d, e))
        if path.isna().any():
            return np.nan
        return ret(x[d], x[e])
    def panel(events):
        rows = []
        for r in events.itertuples():
            rows.append(dict(event=getattr(r, 'event', r.start), start=r.start,
                             pre=at(r.start, r.split), post=at(r.split, r.reopen),
                             full=at(r.start, r.reopen), day1=at(r.reopen, r.next1),
                             day2=at(r.reopen, r.next2)))
        return pd.DataFrame(rows)
    hist = ev[(ev.family == 'Turn') & (ev.start < CUT)]
    a = panel(hist)
    c = panel(controls[controls.event.isin(hist.start)])
    return a, c


class Tape:
    """Use available minute bars only. A missing expected NY close invalidates a path."""

    def __init__(self, frame):
        assert frame.index.is_monotonic_increasing and frame.index.is_unique and frame.index.tz is None
        self.ix = frame.index
        self.close = frame.close.to_numpy()
        self.open = frame.open.to_numpy()
        self.low = frame.low.to_numpy()
        self.high = frame.high.to_numpy()
        dates = fx_calendar(self.ix[0].normalize(), self.ix[-1].normalize())
        expected = (dates + 17*HOUR).tz_localize(NY).tz_convert('UTC').tz_localize(None)
        prev = self.ix.searchsorted(expected) - 1
        self.missing = expected[(prev < 0) | (expected - self.ix[prev] > 5*MINUTE)]
        self.iv = {}
        self.ny_input = common.usdjpy()
        # Same-source daily candle can substantiate a 31 Dec shortened session.
        for end in self.missing:
            d = end.normalize()
            k = self.ix.searchsorted(end)-1
            if (d.strftime('%m-%d') == '12-31' and d in self.ny_input and
                    end - self.ix[k] < 5*HOUR and abs(self.ny_input[d] - self.close[k]) < 0.0001):
                self.iv[end] = self.ix[k] + MINUTE
        self.missing = self.missing.difference(list(self.iv))

    @lru_cache(None)
    def at(self, stamp, opening=False):
        if pd.isna(stamp):
            return np.nan
        i = self.ix.searchsorted(stamp)
        if opening:
            return self.open[i] if i < len(self.ix) and self.ix[i] == stamp else np.nan
        if i > 0 and stamp - self.ix[i-1] <= 5*MINUTE:
            return self.close[i-1]
        return np.nan

    def extent(self, a, b):
        if (pd.isna(a) or pd.isna(b) or b < a or a < self.ix[0] or b > self.ix[-1] + MINUTE
                or self.missing.searchsorted(b, 'right') > self.missing.searchsorted(a, 'right')):
            return None
        i, j = self.ix.searchsorted(a), self.ix.searchsorted(b)
        if j <= i:
            return None
        return i, j

    def leg(self, a, b, tag, start_open=False, end_open=False):
        ix = self.extent(a, b)
        p, q = self.at(a, start_open), self.at(b, end_open)
        if not ix or not np.isfinite([p, q]).all():
            return {}
        i, j = ix
        lo, hi = i+self.low[i:j].argmin(), i+self.high[i:j].argmax()
        return {tag: ret(p, q), tag+'_low': ret(p, min(p, q, self.low[lo])),
                tag+'_high': ret(p, max(p, q, self.high[hi])),
                tag+'_lo_time': self.ix[lo], tag+'_hi_time': self.ix[hi]}

    def window(self, row, origin):
        a = row.start + 8*HOUR
        b = row.reopen
        split = ny_close(row.split) if not pd.isna(row.split) else None
        result = dict(event=origin.start, family=row.family, start=row.start, reopen=b)
        result.update(self.leg(a, b, 'shut', end_open=True))
        if split:
            split = self.iv.get(split, split)
            result['split_utc'] = split
            result.update(self.leg(a, split, 'dec'))
            result.update(self.leg(split, b, 'jan', end_open=True))
        for i, d in enumerate([b, row.next1, row.next2]):
            result.update(self.leg(b, d+8*HOUR, f'day{i}', start_open=True))
        if origin.family == 'Turn' and 'shut' in result:
            # Match each case through the same number of days to the final Jan NY close.
            last = previous_fri(T(origin.reopen.year, 1, 31)) - origin.reopen + b
            finish = ny_close(last)
            follow = self.extent(b, finish)
            if follow and np.isfinite(self.at(finish)):
                i, j = follow
                lo = self.low[i:j].min() < min(self.at(a), self.at(b, True), self.low[slice(*self.extent(a, b))].min())
                hi = self.high[i:j].max() > max(self.at(a), self.at(b, True), self.high[slice(*self.extent(a, b))].max())
                result.update(break_low=int(lo), break_high=int(hi), either=int(lo or hi), both=int(lo and hi),
                              break_worst=int(lo if -result['shut_low'] >= result['shut_high'] else hi))
        return result


def setup(tape, ops):
    days = sessions()[0]
    days = days[(days >= tape.ix[0].normalize()) & (days <= CUT)]
    spot = pd.Series([tape.at(d+8*HOUR) for d in days], index=days)
    y, = json.loads(raw('jp.json'))['chart']['result']
    assert y['meta']['symbol'] == 'JPY=X'
    ix = pd.to_datetime(y['timestamp'], unit='s')
    h = pd.Series(y['indicators']['quote'][0]['close'], index=ix)
    h = h[(ix.hour == 7) & (ix.minute == 0) & (ix.second == 0)]
    h.index = h.index.normalize()
    overlap = (spot/h-1).abs().dropna()
    assert len(overlap) >= 10 and overlap.max() < .003
    spot = spot.fillna(h.reindex(spot.index))
    # Keep Christmas on the Tokyo grid. Yahoo supplies Tokyo-hour marks for the recent gap.
    recent, = json.loads((common.CACHE/'JPYH1.json').read_text())['chart']['result']
    idx = pd.to_datetime(recent['timestamp'], unit='s')
    v = pd.Series(recent['indicators']['quote'][0]['close'], index=idx)
    v = v[(idx.hour == 7) & (idx.minute == 0) & (idx.second == 0)]
    v.index = v.index.normalize()
    assert len((spot/v).dropna()) > 350 and (spot/v-1).abs().quantile(.95)<.003
    spot = spot.fillna(v.reindex(spot.index))
    tff = common.tff('097741')
    s = common.state(spot, '097741', early=True)
    s[['us5', 'us21']] = s[['y5', 'y21']]
    # C12 domestic-rate version. The JP observation is available by the Tokyo close.
    local = pd.concat([jgb(blob(INPUTS, SAM)), jgb(raw('jgb.csv'))]).reindex(
        sessions()[0].intersection(pd.date_range('1989-01-01', CUT)))
    s[['y5', 'y21']] = common.state(spot, rates=local)[['y5', 'y21']]
    s['high63'] = ret(spot.rolling(63).max(), spot)
    s['tokyo'] = spot
    # Public C10 Tokyo indications, as known by 17:00 Tokyo. No extension beyond five calendar days.
    iv = pd.read_csv(io.BytesIO(blob('6ffe732e7e52a2ab6ae8b73c67f3ea4affb04165',
                                     'research/c10/iv.csv')))
    iv.index = pd.to_datetime(iv.date+' '+iv.published_jst)
    assert len(iv) == 477 and iv.index.is_monotonic_increasing
    x = iv.reindex(s.index+17*HOUR, method='ffill', tolerance=5*DAY)
    s['iv1m'] = x.usdjpy_1mo_pct.to_numpy()
    s['iv_date'] = x.date.to_numpy()
    # A second clock with its own explicitly complete calendar, previous NY close for the event state.
    prev = pd.DatetimeIndex([d-pd.offsets.BDay() for d in s.index])
    nx = common.long_usdjpy().reindex(fx_calendar('1999-01-04', CUT))
    nstate = common.state(nx)
    nstate['high63'] = ret(nx.rolling(63).max(), nx)
    nstate = nstate[['w5','w21','ma50','ma200','rv','high63']].reindex(prev, method='ffill')
    nstate.index = s.index
    s = s.join(nstate.add_prefix('ny_'))
    checks = pd.concat([spot.rename('Tokyo_17'), local.rename('JGB2'),
                        common.y2().rename('UST2'), tff.pos.rename('JPY_TFF_release'),
                        fed_noon().rename('H10_noon'), tape.ny_input.rename('NY_17')], axis=1).reindex(common.AUDIT)
    checks.to_csv(D / 't02_marks.csv', index_label='date', float_format='%.5f')
    print('End checks', checks.to_string())
    # Daily operations disclose amounts, not execution rates. Use the FX high on the named NY session.
    def op_high(date):
        t = ny_close(date)
        start = t - DAY
        ix = tape.extent(start, t)
        if ix and np.isfinite(tape.at(t)):
            return tape.high[slice(*ix)].max()
        return np.nan
    ops['day_high_proxy'] = [op_high(d) for d in ops.date]
    ops.to_csv(D/'t02_interventions.csv', index=False, float_format='%.5f')
    return s


def proximity(d, price, ops):
    if not np.isfinite(price):
        return np.nan
    op = ops.loc[(ops.date.dt.year == d.year) & (ops.date < d), 'day_high_proxy']
    if (abs(price/op-1) <= .01).any():
        return 1
    if d > T('2026-11-26') or op.isna().any():
        return np.nan
    return 0


def panel(frame):
    ev, control, ops = freeze()
    tape = Tape(frame)
    print('Unverified NY marks', len(tape.missing), tape.missing[:12], 'Early closes', tape.iv)
    s = setup(tape, ops)
    ev = ev[ev.start < CUT]
    rows = []
    matched = []
    for orig in ev.itertuples():
        r = tape.window(orig, orig)
        rows.append(r)
        if orig.start < frame.index[0] or orig.reopen > frame.index[-1]:
            continue
        for trial in control[control.event == orig.start].itertuples():
            if orig.family == 'Turn' and trial.reopen + 30*DAY >= T(trial.start.year+1, 1, 1):
                continue
            matched.append(tape.window(trial, orig))
    df = pd.DataFrame(rows).set_index('start').join(s).sort_index()
    target = s.loc[CUT].copy()
    df['near_buy'] = [proximity(d, p, ops) for d, p in df.tokyo.items()]
    target['near_buy'] = proximity(CUT, target.tokyo, ops)
    ctrl = pd.DataFrame(matched).set_index('start')
    for data in [df, ctrl]:
        data['worst'] = data.shut_high.where(data.shut_high > -data.shut_low, data.shut_low)
        data['abs_worst'] = data.worst.abs()
        sub = data.dropna(subset=['jan', 'dec', 'shut'])
        assert np.allclose((1+sub.jan/100)*(1+sub.dec/100), 1+sub.shut/100)
    df.drop(columns=['event']).to_csv(D/'t02_cases.csv', index_label='start', float_format='%.5f')
    sample = df[(df.family=='Turn') & df.shut.notna()].copy()
    sample['date'] = sample.index
    nearest = common.nearest(sample, target)
    assert len(nearest) == 5
    nearest.to_csv(D/'t02_nearest.csv', index_label='start', float_format='%.5f')
    print('Latest proxy', target.to_string())
    print('Nearest', nearest[['shut', 'jan', 'day0', 'day1','day2', 'blocks','distance']])
    print(sample[['shut', 'dec', 'jan','shut_low', 'shut_high', 'day0','day1', 'day2', 'either', 'high63', 'rv','pos','near_buy']].round(3).to_string())
    print(df.groupby('family')[['shut', 'dec','jan','day0','day1','day2','either']].count())
    return df, ctrl, target, nearest, ops


def daily_supplement():
    ev = pd.read_csv(D/'t02_calendar.csv', parse_dates=['start', 'split', 'reopen', 'next1', 'next2'])
    controls = pd.read_csv(TMP/'controls.csv', parse_dates=['event', 'start', 'split', 'reopen', 'next1', 'next2'])
    a, c = noon_panel(ev, controls)
    a.to_csv(D/'t02_noon.csv', index=False, float_format='%.5f')
    return a, c


def inputs():
    freeze()
    receipts()
    q = market()
    earlier = common.early_usdjpy()
    return pd.concat([earlier[earlier.index < T('2005-01-01')], q])
