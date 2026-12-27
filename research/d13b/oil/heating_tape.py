"""Item 1 pre-specified May 2026 heating oil tape check, separate from grade.

Use the public collector's HOK26 mapping throughout. Every overlapping weekend
in the Feb–Apr file, including month-ends and the lone attack on 2 March.
Use the open of the first nonzero-volume minute in Sunday's 18:00 NY hour,
cross-check the finer feed if available. Last print in Friday and Tuesday
14:28–14:29 New York bars proxies settlement. Show the whole interval of
outcomes using the low/high of those windows. No substitutions from the
rolling series. Use 20 front high-low ranges through Friday for scaling,
as in the named WTI check. Hold delivery fixed and attribute no scheduled roll.
"""
from hashlib import sha256
import io
import urllib.request

import pandas as pd

from inputs import OIL, yahoo
from oil import EVENTS, NY, timestamp, ONE

ROOT = 'https://raw.githubusercontent.com/axb0306/cme-futures-ohlc/60abd3fb6369c6ce0b6a4a65b0f2562fc96b1264/'
FILES = {
    'public_topstep.py': ('update_data.py', '7f014d397fc416143ed45fc723a1b4d9ebaac292cef19d0662611cd09eb30a41'),
    'HO_1min_20260215_20260415.csv': ('HO/HO_1min_20260215_20260415.csv',
                                     '0ac907f767f222ae434fe2b6ec143194945b530c51945a0a89d71aaae96e1fde'),
    'HO_tick_20260308_20260415.csv': ('HO/HO_tick_20260308_20260415.csv',
                                     '0e288eda5f1ce3314477c1c75e8a526695917eccf97d65fbae53a86c2535eea9'),
}


def load():
    feeds = []
    local = OIL.parent / '.cache'
    local.mkdir(exist_ok=True)
    for key, (remote, digest) in FILES.items():
        path = local / key
        if not path.is_file():
            req = urllib.request.Request(ROOT+remote, headers={'User-Agent': 'Mozilla/5.0 D13b'})
            with urllib.request.urlopen(req, timeout=90) as src:
                path.write_bytes(src.read())
        content = path.read_bytes()
        assert sha256(content).hexdigest() == digest
        if key.endswith('.py'):
            # Inspect static text only. Do not import or execute a downloaded script.
            assert b'"HO":  "CON.F.US.HOE.K26"' in content
            continue
        data = pd.read_csv(io.BytesIO(content))
        data.index = pd.to_datetime(data.pop('datetime'),utc=True).dt.tz_convert(NY)
        assert data.index.is_monotonic_increasing
        data = data[(data.volume > 0) & data.open.between(data.low,data.high)
                    & data.close.between(data.low,data.high) & (data.low > 0)]
        feeds.append(data)
    return feeds


def marks(tape, d):
    start = timestamp(d,14)+pd.Timedelta(minutes=28)
    bars = tape[(tape.index >= start) & (tape.index < start+pd.Timedelta(minutes=2))]
    if bars.empty:
        return {}
    return dict(mark=bars.close.iat[-1], bars=len(bars), low=bars.low.min(), high=bars.high.max())


def run():
    tape, fine = load()
    front = yahoo('HO=F').round(4)
    adr = (front.high-front.low).rolling(20).mean()
    rows = []
    for d in pd.date_range('2026-02-16', '2026-04-13', freq='W-MON'):
        fri, tue = d-3*ONE, d+ONE
        start = timestamp(d-ONE,18)
        stop = timestamp(tue,14)+pd.Timedelta(minutes=30)
        row = dict(session=d.date(), attack=d in EVENTS.index, contract='HOK26', scheduled_roll=0.,
                   friday=fri.date(), tuesday=tue.date(), status='no opening trade')
        rows.append(row)
        window = tape[(tape.index >= start) & (tape.index < stop)]
        first = window[window.index < start+pd.Timedelta(hours=1)]
        second = fine[(fine.index >= start) & (fine.index < start+pd.Timedelta(hours=1))]
        if first.empty:
            continue
        op = first.open.iat[0]
        row.update(first_ny=first.index[0].isoformat(), open=op, first_bar_volume=first.volume.iat[0])
        if len(second):
            row.update(fine_ny=second.index[0].isoformat(), fine_open=second.open.iat[0],
                       open_agrees=bool(abs(op-second.open.iat[0]) < .00005))
        for name, day in [('friday',fri), ('monday',d), ('tuesday',tue)]:
            row.update({name+'_'+k:v for k,v in marks(tape,day).items()})
        if not all(k+'_mark' in row for k in ('friday','monday','tuesday')):
            row.update(status='missing settlement window')
            continue
        prior, end = row['friday_mark'], row['tuesday_mark']
        scale = adr.at[fri]
        adverse, favourable = window.low.min()-op, window.high.max()-op
        row.update(gap_pct=100*(op/prior-1), gap_low_pct=100*(op/row['friday_high']-1),
                   gap_high_pct=100*(op/row['friday_low']-1), range20=scale, adverse=adverse,
                   favourable=favourable, adverse_adr=adverse/scale, favourable_adr=favourable/scale,
                   observed_minutes=len(window), status='below 1%')
        if op < 1.01*prior-1e-9:
            continue
        # Retained fraction is monotone in each mark for strictly positive gaps.
        row.update(status='eligible', kept=(end-prior)/(op-prior), hit=end >= (op+prior)/2-1e-9)
        if op > row['friday_high']:
            variants = [(row['tuesday_'+u]-row['friday_'+v])/(op-row['friday_'+v])
                        for u in ['low','high'] for v in ['low','high']]
            row.update(kept_min=min(variants), kept_max=max(variants))
    out = pd.DataFrame(rows)
    out.to_csv(OIL/'heating_tape.csv',index=False,float_format='%.9g')
    print(out.reindex(columns=['session','attack','first_ny','open','open_agrees','gap_pct',
                               'kept','status']).to_string(index=False))


if __name__ == '__main__':
    run()
