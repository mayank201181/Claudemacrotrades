"""Independent ledger, vintage and schedule checks. Run after analyse.py."""
from collections import deque
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
import json
import re
from statistics import median

import numpy as np
import pandas as pd

from markets import zn, yahoo, d11_nearby, tick
from positions import START, LAST, tapes, reports
from sources import CACHE, ROOT, C12, CODES, git_file, group, verify


def vintages(frame, r):
    # The CFTC footer can reflect preparation on Thursday. Compare both the
    # archived date and the release calendar. As in C12, ignore dynamic HTML.
    cal = pd.read_csv(BytesIO(git_file(C12, 'tff_calendar.csv')), index_col=0,
                      parse_dates=['position_date','updated','usable_ny'])
    keys = [(v.symbol,v.held) for v in frame[frame.public].itertuples()]
    keys.extend([('ZN',pd.Timestamp(s)) for s in
                 [r['today']['held'],r['now']['held'],r['later']['held']]])
    urls = []
    for d in sorted({day for _,day in keys}):
        name = f'financial_lf{d:%m%d%y}.htm'
        url = 'https://www.cftc.gov/sites/default/files/files/dea/cotarchives/'
        urls.append((name,f'{url}{d.year}/futures/{name}',''))
    group(urls)
    for sym, d in keys:
        x = tapes()[sym].loc[d]
        doc = (CACHE/f'financial_lf{d:%m%d%y}.htm').read_text(encoding='latin1')
        if 'Word.Document' in doc:
            doc = re.sub(r'<[^>]*>', '',doc.replace('</pre>', '\n'))
        flat = ' '.join(doc.split())
        header = r'Traders in Financial Futures *- Futures Only Positions as of ([a-z]+ \d+, \d{4})'
        assert {pd.Timestamp(v) for v in re.findall(header,flat,re.I)} == {d}
        stamp, = set(re.findall(r'Updated ([a-z]+ \d+, \d{4})',flat,re.I))
        if d in cal.index:
            assert pd.Timestamp(stamp) == cal.at[d,'updated']
            assert cal.at[d,'usable_ny'] == x.release
        else:
            assert pd.Timestamp(stamp) == x.release
        pattern = 'CFTC Code #'+CODES[sym]+r'\s+Open Interest is\s+([\d,]+)\s+Positions\s+([^\r\n]+)'
        (oi, line), = re.findall(pattern,doc,re.I)
        counts = [int(v) for v in line.replace(',','').split()]
        assert len(counts)==14 and int(oi.replace(',',''))==x.oi
        assert counts[3:5]==[x.am_long,x.am_short] and counts[6:8]==[x.lf_long,x.lf_short]
    for v in frame[~frame.public].itertuples():
        legacy = (CACHE/f'cbt{v.held:%m%d%y}.htm').read_text(encoding='latin1')
        assert pd.Timestamp(re.search(r'Updated ([^<]+)',legacy,re.I)[1]) == v.release
    print('CFTC checked',int(frame.public.sum()),'public triggers,',int((~frame.public).sum()),
          'legacy dates and the three threshold rows')


def rational_flags(frame):
    # A second implementation using exact rational comparisons and a deque.
    for sym, t in tapes().items():
        signals, history, records = [], deque(), deque()
        for row in t.itertuples():
            d = row.held
            monday = d - pd.Timedelta(days=d.weekday())
            while history and history[0][0] <= d-pd.DateOffset(years=3):
                history.popleft()
            while records and records[0] < monday-pd.Timedelta(weeks=12):
                records.popleft()
            ratio = Fraction(row.lf,row.oi)
            if (d >= t.index[0]+pd.DateOffset(years=3) and ratio < 0 and
                    ratio < min(x[1] for x in history)):
                if not records:
                    signals.append(d)
                records.append(d)
            history.append((d,ratio))
        assert signals == sorted(frame.loc[frame.symbol.eq(sym),'held'].tolist()), sym
    print('Exact fractions reproduced all',len(frame),'starts on the six tapes')


def rotation(prices, arms, observed, expected):
    # Independent scalar enumeration. No vectorised results or random draws
    # enter this calculation. There is no price bridging the sample boundary.
    n, good = 0, 0
    m = len(prices)
    for k in range(m):
        success = False
        for h, starts in arms:
            ids = [(i+k) % m for i in starts]
            if max(ids)+h >= m:
                break
            moves = [prices[i+h]-prices[i] for i in ids]
            rate_ok = sum(a<0 for a in moves)*observed['n'] >= observed['hits']*len(ids)
            if rate_ok and median(moves) <= observed['median']:
                success = True
        else:
            n += 1
            good += int(success)
    assert expected['distinct']==n and expected['draws']%n==0 and expected['draws']>=10000
    assert expected['any_count']*n == good*expected['draws']
    assert expected['any_joint'] == good/n
    return f'{good}/{n}'


def phases(frame, c):
    z = zn().px
    main = z[z.index>START]
    arms = []
    for u in ('share','contracts'):
        t = reports(units=u)
        for h in [10,5,20]:
            starts = [int(main.index.searchsorted(d,side='right'))
                      for d in t.loc[t.public & t['first'],'release']]
            arms.append((h,[i for i in starts if i+h < len(main)]))
    for test, subset in [('frozen',arms[:1]), ('family',arms)]:
        print(test,rotation(main.tolist(), subset, c['frozen']['observed'], c[test]))
    for key, f in [('pooled', frame.leader.eq(True)), ('unshared',frame.independent),
                   ('public_unshared',frame.independent & frame.public)]:
        start = START if key=='public_unshared' else pd.Timestamp('2009-06-01')
        q = z[z.index>start]
        ids = q.index.get_indexer(frame.loc[f,'entry']).tolist()
        assert min(ids)>=0 and all(b-a>10 for a,b in zip(ids,ids[1:]))
        print(key,rotation(q.tolist(), [(10,ids)], c[key]['observed'], c[key]))


def peer_check(d):
    # Do not infer a settlement from intraday observations in TNM20. This
    # direction check is supplemental and never changes an own-market count.
    missing = d[d.own.isna()]
    row, = missing.itertuples()
    assert row.symbol=='TN' and row.entry==pd.Timestamp('2020-03-09') and row.exit==pd.Timestamp('2020-03-23')
    a = pd.read_csv(CACHE/'TN.csv',index_col='DATETIME',parse_dates=True)
    a = a[a.PRICE_CONTRACT.eq(20200600)]
    a = a[a.index.normalize().isin([row.entry,row.exit])]
    p = a.pivot_table(index=a.index.hour,columns=a.index.date,values='PRICE')
    matched = (p.iloc[:,-1]-p.iloc[:,0]).dropna()
    assert len(matched)==20 and matched.max()==-2.140625 and matched.min()==-5.40625
    print('TNM20, auxiliary paired hourly observations lower',int(matched.lt(0).sum()),'of',len(matched))


def validate(d, tests):
    z = zn()
    orig = d[d['sample'].eq('scan')]
    assert (orig.switches==0).all() and (orig.entry_contract==orig.exit_contract).all()
    assert (orig.exit_mark-orig.entry_mark == orig.p10).all()
    secondary = yahoo('ZN').close
    # The additive tape switches at settlement. That day's price change
    # must equal the outgoing delivery on all 27 OI rolls in this extract.
    days = z.index[z.switch & z.source.eq('TY_adj')]
    assert len(days)==27
    assert z.delta.loc[days].equals(secondary.reindex(z.index).diff().loc[days])
    splice = pd.read_csv(CACHE/'TYadj.csv',index_col='DATE',parse_dates=['DATE'])
    active = z[z.source.eq('TY_adj')]
    implied = active.mark*(1-np.exp(-splice.ret_splice.reindex(active.index)))
    assert (tick(implied)==active.delta).all()
    legacy = d11_nearby()
    raw_delta = legacy.shift(-10)-legacy
    for v in orig.itertuples():
        assert secondary.at[v.exit]-secondary.at[v.entry] == v.p10
        assert raw_delta.at[v.release] == v.pub_move
        assert legacy.index[legacy.index.get_loc(v.release)+10] == pd.Timestamp(v.pub_exit)

    assert d.atr_bars.eq(20).all() and d.path_bars.eq(10).all() and d.complete.all()
    assert d.prior_date.lt(d.release).all() and d.release.lt(d.entry).all()
    assert d.matched_n.eq(5).all() and d.year_n.gt(0).all()
    assert d.hit.eq(d.p10<0).all()
    for v in d.itertuples():
        j = z.index.get_loc(v.entry)
        assert z.index[j-1]<=v.release and z.index[j+10]==v.exit
        assert v.p10 == sum(z.delta.iloc[j+1:j+11])
        assert v.mae>=0 and v.mfe>=0 and v.atr>0
        assert np.isclose(v.mae/v.atr,v.mae_atr) and np.isclose(v.mfe/v.atr,v.mfe_atr)
        assert len(set(v.dates.split()))==5
        assert v.old_min>v.lf_share and v.lf_share<0
        assert pd.isna(v.bp)==pd.isna(z['yield'].at[v.exit]-z['yield'].at[v.entry])
    assert len(orig)==8 and orig.hit.sum()==7 and orig.p10.median()==-.8671875
    assert len(d[d.leader.eq(True)])==26 and len(d[d.independent])==25
    assert d[d.independent].hit.sum()==8 and d[d.independent].p10.median()==.5
    assert len(d[d.independent & d.public])==21
    assert len(tests['fragility'])==20
    assert len(zn())==4660 and tests['grade']=='D'
    t = tests['threshold']
    for k, day in [('now',LAST), ('later',pd.Timestamp(t['expiry']))]:
        x = tapes()['ZN']
        window = x[x.index>day-pd.DateOffset(years=3)]
        old = min(Fraction(v.lf,v.oi) for v in window.itertuples())
        threshold = t[k]['threshold']
        oi = t['today']['oi']
        assert Fraction(threshold,oi)<old<=Fraction(threshold+1,oi)
        assert t[k]['more']==t['today']['lf']-threshold
    print('Marks, horizons, path coverage, cluster counts, grade and integer boundaries agree')


def fingerprints():
    # Pin economic observations, not volatile metadata or appended observations.
    def digest(x):
        return sha256(x.to_csv(float_format='%.12g',date_format='%Y-%m-%d',
                               lineterminator='\n').encode()).hexdigest()
    return {'tff':digest(pd.concat(tapes())), 'zn':digest(zn()),
            'tests':sha256((CACHE/'tests.json').read_bytes()).hexdigest(),
            'ledger':sha256((ROOT/'events.csv').read_bytes()).hexdigest()}


def main():
    verify()
    if not __debug__:
        raise RuntimeError('Run without -O so assertions are enabled')
    frame = pd.read_csv(ROOT/'events.csv', dtype={'code':str},
                        parse_dates=['held','release','entry','exit','prior_date'])
    tests = json.loads((CACHE/'tests.json').read_text())
    vintages(frame,tests['threshold'])
    rational_flags(frame)
    phases(frame,tests['chance'])
    peer_check(frame)
    validate(frame,tests)
    pins = json.loads((ROOT/'code'/'pins.json').read_text())
    for name, digest in fingerprints().items():
        assert digest==pins[name], f'{name} data changed, investigate the vintage'
    item, = json.loads((ROOT/'codex_research.json').read_text())
    assert set(item)==set('topic headline n base_rate caveat assets as_of why_rejected grade'.split())
    assert item['grade']==tests['grade'] and item['n']==frame.independent.sum()
    assert item['as_of']==str(zn().index[-1].date())
    assert set(item['assets'])==set(CODES)|{'US10Y'}
    print('Normalized inputs and results match the recorded fingerprints')



if __name__=='__main__':
    main()
