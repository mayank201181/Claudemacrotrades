"""Item 1 supplemental 2007–09 weekday reports. Run after oil/replay_inputs.py.

The Reuters archive is read as inert bytes only. Validate hand-screened keys
against the source. Do not store headline text or raw price files in Git.
"""
import csv
from datetime import datetime, timedelta
from hashlib import file_digest, sha256
import io
from pathlib import Path
import re
import tarfile
import urllib.request
import zipfile
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from inputs import OIL
from oil import NY, ROLL, old_prices
from price_checks import download
from replay_inputs import common, quotes

PIN = 'f364f74ff3ac1652f16ac9127405684d000230b7'
WIRE = 'https://codeload.github.com/mike0sv/Reuters-full-data-set/tar.gz/' + PIN
HASH = 'f96766648ef0eff522259a27f82354fc8b7d8611fb69da5321b087332903f1fa'
CACHE = OIL.parent / '.cache'
TZ = ZoneInfo(NY)
FIRST, LAST = '2007-01-01', '2009-10-31'
ONE = pd.Timedelta(days=1)
TARGET = re.compile(rb'\b(?:oilfields?|pipelines?|pipe line|tankers?|oil fields?|oil platforms?|oil rigs?|bonga|hormuz|bab el[- ]mandeb|malacca strait|oil well|crude line|oil flowstation|oil faciliti\w*|flow station|oil installation\w*|oil pumping station|oil export line)\b',re.I)
ACTION = re.compile(rb'bomb|attack|explod|explos|blast|militant|sabot|bl[oe]w|blown|fire|gunm[ae]n|str[iu]ck|raid|\bhit|gunfire|damag|assault|\bstrike|\bshot\b|destroy|pirate',re.I)


def archive():
    CACHE.mkdir(exist_ok=True)
    path = CACHE / 'wire.tgz'
    if not path.is_file():
        req = urllib.request.Request(WIRE, headers={'User-Agent': 'Mozilla/5.0 D13b'})
        tmp = path.with_suffix('.download')
        with urllib.request.urlopen(req, timeout=360) as src, tmp.open('wb') as dst:
            while data := src.read(1048576):
                dst.write(data)
        tmp.replace(path)
    with path.open('rb') as src:
        assert file_digest(src, 'sha256').hexdigest() == HASH
    return path


def screened():
    with (OIL / 'wire_selection.csv').open() as src:
        selected = {(r['archive_day'], int(r['record'])): r for r in csv.DictReader(src)}
    evidence = {}
    news_days = set()
    with tarfile.open(archive(), 'r|gz') as tar:
        for member in tar:
            name = member.name.split('/')[-1]
            if not re.fullmatch(r'\d{8}\.pkl', name):
                continue
            day = name[:8]
            if day > LAST.replace('-', ''):
                break
            data = tar.extractfile(member).read()
            if re.search(rb'[AP]M E[SD]T', data):
                news_days.add(pd.Timestamp(day))
            for i, rec in enumerate(data.split(b'(dp')[1:], 1):
                if not TARGET.search(rec):
                    continue
                fields = re.findall(rb"""^S['"](.*)['"]$""", rec, re.M)
                if len(fields) < 3:
                    continue
                url, raw, headline = fields[-3:]
                if not TARGET.search(headline) or not ACTION.search(headline):
                    continue
                if (day, i) not in selected:
                    continue
                row = selected[day, i]
                assert url.decode().rsplit('/', 1)[-1] == row['story_id']
                stamp = raw.decode().replace(r'\xc2\xa0', ' ')
                assert stamp == row['reported_ny']
                local = datetime.strptime(stamp[:-4], '%Y%m%d %I:%M %p').replace(tzinfo=TZ)
                assert local.tzname() == stamp[-3:]
                minute = local.hour * 60 + local.minute
                assert (local.weekday() < 4 and minute > 870) or (0 < local.weekday() < 5 and minute < 540)
                session = pd.Timestamp(local.date()) + (ONE if minute > 870 else 0 * ONE)
                assert session not in evidence
                evidence[session] = dict(row, report_utc=local.astimezone(ZoneInfo('UTC')).isoformat(),
                                         ny_offset=minute - 1440 if minute > 870 else minute)
    assert len(evidence) == len(selected)
    return evidence, news_days


def quotes_by_minute():
    key = next(k for k in quotes.HIST if k.startswith('Brent-Crude-Oil-1m-2005'))
    raw = common.get(quotes.PACKAGE + key + '/zip/' + quotes.HIST[key], 'proxy_' + key + '.zip', timeout=160)
    assert sha256(raw).hexdigest() == '97ca761965b28e3346b7101c0573ab56110efcf9fcb2d4a4a9cefa3de0f79f04'
    parts = []
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for f in sorted(z.namelist()):
            if f.endswith('.csv') and FIRST <= f[-14:-4] <= '2009-11-10':
                parts.append(z.read(f).split(b'\n', 1)[1] + b'\n')
    q = pd.read_csv(io.BytesIO(b''.join(parts)), header=None, usecols=[0, 2, 3, 4, 5, 6])
    q.columns = ['time', 'open', 'high', 'low', 'close', 'volume']
    q = q[(q.volume > 0) & (q.low > 0) & q.open.between(q.low, q.high) & q.close.between(q.low, q.high)]
    q.index = q.time // 60000
    assert q.index.is_unique and q.index.is_monotonic_increasing
    return q


def epoch(d, offset=870):
    return int((d + pd.Timedelta(minutes=offset)).tz_localize(NY).timestamp() // 60)


def run():
    reports, news_days = screened()
    minutes = quotes_by_minute()
    stamps = minutes.index.to_numpy()
    opening, close = minutes.open.to_numpy(), minutes.close.to_numpy()
    co = pd.read_csv(io.BytesIO(download('co1.csv')), skiprows=6)
    co.index = pd.to_datetime(co.Date, format='%m/%d/%Y')
    co = co.PX_LAST[co.PX_VOLUME > 0].dropna().sort_index()
    x = old_prices()
    adr = (x.high - x.low).rolling(20).mean()
    rolls = set(ROLL.loc[ROLL.market == 'BRENT', 'date'])
    nights = {}

    def last_price(t):
        k = stamps.searchsorted(t) - 1
        return close[k] if k >= 0 and 1 <= t - stamps[k] <= 3 else np.nan

    for d in pd.bdate_range(FIRST, LAST):
        if d.weekday() == 0:
            continue
        pre = d - ONE
        r = nights[d] = dict(session=d.date(), prior_day=pre.date(), status='missing news day')
        if pre not in news_days or d not in news_days:
            continue
        if pre not in x.index or d not in x.index:
            r.update(status='missing session')
            continue
        i = x.index.get_loc(d)
        days = x.index[i-1:i+3]
        end = days[-1]
        assert days[0] == pre
        r.update(end=end.date())
        if pre.year != end.year:
            assert d not in reports
            r.update(status='crosses December')
            continue
        if end-d > 5*ONE or any(a in rolls for a in days[1:]):
            r.update(status='calendar roll or long break')
            continue
        closes = co.reindex(days)
        if closes.isna().any() or (closes-x.close.reindex(days)).abs().max() > 0.0051:
            r.update(status='CO1 missing or different delivery')
            continue
        level = [last_price(epoch(a)) for a in days]
        if not all(np.isfinite(level)):
            r.update(status='missing 14:30 quote')
            continue
        r.update(status='ok', prior=closes.iloc[0], d0=closes.iloc[1], d1=closes.iloc[2],
                 d2=closes.iloc[3], prior_quote=level[0], d2_quote=level[3], adr=adr[pre],
                 scheduled_roll=0.0)

    def measure(d, target, path=False):
        r = dict(nights[d], target_ny=(d+pd.Timedelta(minutes=target)).isoformat())
        if r['status'] != 'ok':
            return r
        tm = epoch(d, target)
        k = stamps.searchsorted(tm)
        if k >= len(stamps) or stamps[k] - tm > 5:
            r.update(status='no timely quote')
            return r
        op = opening[k]
        gap = op - r['prior_quote']
        r.update(entry_quote=op, delay_min=int(stamps[k]-tm), gap_usd=gap,
                 gap_pct=100*gap/r['prior'], implied_entry=r['prior']+gap)
        if path:
            e = stamps.searchsorted(epoch(pd.Timestamp(r['end'])))
            window = minutes.iloc[k:e]
            adverse, favourable = window.low.min()-op, window.high.max()-op
            r.update(observed_minutes=len(window), adverse=adverse, favourable=favourable,
                     adverse_adr=adverse/r['adr'], favourable_adr=favourable/r['adr'])
        if gap < .01*r['prior']-1e-9:
            r.update(status='below 1%')
            return r
        r.update(kept1=(r['d1']-r['prior'])/gap, kept2=(r['d2']-r['prior'])/gap,
                 quote_kept2=(r['d2_quote']-r['prior_quote'])/gap)
        r.update(hit=r['kept2'] >= .5-1e-9, hit1=r['kept1'] >= .5-1e-9,
                 quote_hit=r['quote_kept2'] >= .5-1e-9)
        return r

    observed, controls = [], []
    for clock, width in [('minute', 1), ('hour', 60)]:
        last = pd.Timestamp.min
        for d, record in sorted(reports.items()):
            target = max(-360, (record['ny_offset']//width+1)*width)
            row = dict(clock=clock, **record, **measure(d, target, True))
            observed.append(row)
            if row['status'] != 'ok':
                continue
            if d <= last:
                row.update(status='linked')
                continue
            last = pd.Timestamp(row['end'])
            pool = [measure(t, target) for t in nights if t not in reports]
            base = [v for v in pool if v['status'] == 'ok']
            row.update(control_hits=sum(v['hit'] for v in base), control_n=len(base))
            controls.extend(dict(clock=clock, matched_session=d.date(), **v) for v in base)
    obs = pd.DataFrame(observed)
    for name, frame in [('wire_paths', obs), ('wire_controls', pd.DataFrame(controls))]:
        frame.to_csv(OIL/(name+'.csv'), index=False, float_format='%.9g')
    print(obs.groupby(['clock', 'status']).size())
    for clock, group in obs[obs.status == 'ok'].groupby('clock'):
        print(clock, len(group), group[['hit1', 'hit', 'quote_hit']].sum().to_dict(),
              'matched rate', (group.control_hits/group.control_n).mean())


if __name__ == '__main__':
    run()
