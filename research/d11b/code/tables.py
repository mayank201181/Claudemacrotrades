"""Refresh the numeric tables in result.md. The surrounding analysis is editorial."""
import argparse
import json
import re

import pandas as pd

from sources import ROOT, CACHE, CODES, verify


def point(v, places=3):
    return f'{v:+.{places}f}'.replace('-','−') if v else f'{0:.{places}f}'


def count(s):
    return f"{s['hits']}/{s['n']}"


def rate(s):
    return f"{count(s)} ({s['rate']:.1%})"


def table(header, rows, align_left=1):
    def line(fields):
        assert len(fields)==len(header)
        return '| '+' | '.join(str(v) for v in fields)+' |'
    fmt = ['---' if j<align_left else '---:' for j in range(len(header))]
    return '\n'.join([line(header),line(fmt),*(line(r) for r in rows)])


def prices(t, original):
    rows = []
    for k,title in [('scan','D11 nearby, publication'), ('pub','Adjusted, publication'),
                    ('next','**Adjusted, next settlement**')]:
        a = t[k]
        y = a.get('yield_up')
        if k=='scan':
            # All eight publication marks and exits match the D11 tape.
            y = t['pub']['yield_up']
        rows.append([title, rate(a['events']), point(a['events']['median']),
                     rate(a['base']), point(a['base']['median']),count(y),point(-y['median'],1)])
    yield 'entry',table(['Entry and price series','ZN lower','Median pts','All dates lower',
                         'All median pts','10y up','Median bp'],rows)
    rows = []
    for v in original.itertuples():
        rows.append([v.held,v.release,point(v.pub_move),point(v.pub_bp,0),v.entry,v.exit,
                     point(v.p10),point(v.bp,0)])
    yield 'dates',table(['Positions','Released','Pub pts','Pub bp','Next entry','Exit +10','Next pts','Next bp'],rows,2)


def fresh(t):
    f = t['fresh']
    titles = {'ZN':'Early 10y', 'ZT':'2y', 'ZF':'5y', 'TN':'Ultra 10y', 'ZB':'Bond', 'UB':'Ultra bond'}
    rows = []
    for k in list(CODES)+['all_starts','pooled','unshared','public_unshared']:
        a = f[k]
        title = f'{k} · {titles[k]} · {CODES[k]}' if k in CODES else {
            'all_starts':'All fresh starts', 'pooled':'Pooled, ten sessions',
            'unshared':'**Pooled, no D11 overlap**','public_unshared':'Also exclude backfills'}[k]
        y = a['yield_up']
        rows.append([title,count(a['base']) if 'base' in a else '—',rate(a['events']),
                     point(a['events']['median']),count(y),point(-y['median'],1),
                     count(a['own']),point(a['own']['median'])])
    return table(['Signal','ZN base','ZN lower','ZN pts','10y up','10y bp','Own lower','Own pts'],rows)


def matches(x):
    rows = []
    for v in x.itertuples():
        pre = ' / '.join(point(p,2) for p in [v.prior5,v.prior20,v.prior60])
        rows.append([v.release, pre,point(v.ma_dist,2),point(v.p10),f'{v.matched_hits}/5',
                     point(v.matched_median),point(v.outmatch),f'{v.year_hits}/{v.year_n}',point(v.year_median)])
    return table(['Release','Prior 5 / 20 / 60','vs MA200','Event','Matched ↓','Match med.',
                  'Gap','Year ↓','Year med.'],rows)


def shifts(t):
    rows = []
    for key,title in [('frozen','D11 fixed'),('family','D11 any of six'),
                      ('pooled','Fresh pooled'),('unshared','Fresh, no D11 overlap'),
                      ('public_unshared','Also exclude backfills')]:
        a=t['chance'][key]
        reps=a['draws']//a['distinct']
        rows.append([title,f"{a['any_hit']:.2%}",f"{a['any_median']:.2%}",
                     f"**{a['any_joint']:.2%}**",f"{a['any_count']:,}/{a['draws']:,}",
                     f"{a['any_count']//reps:,}/{a['distinct']:,}"])
    return table(['Calendar','Hit rate alone','Median alone','Both','Joint draws','Joint distinct shifts'],rows)


def grid(t):
    rows=[]
    h=['1','3','5','10','15','20']
    for a in t['fragility']:
        row = [a['label']]+[f"{count(a[k])} · {point(a[k]['median'],3)}" for k in h]
        if row[0]=='3y / 12w':
            row = [f'**{cell}**' for cell in row]
        rows.append(row)
    return table(['Lookback / gap or omitted release']+['+'+k for k in h],rows)


def paths(x, extra=False):
    rows = []
    for v in x.itertuples():
        first = {'up':v.up_date,'down':v.down_date,'same bar':v.up_date,'neither':''}[v.first_touch]
        title = f'{v.symbol} {v.release}' if extra else v.release
        title += ' *' if v.path_method!='adjusted' else ''
        rows.append([title, f'{v.atr:.3f}', f'{v.mae:.3f}',f'{v.mae_atr:.2f}×',
                     f'{v.mfe:.3f}',f'{v.mfe_atr:.2f}×',f'{v.first_touch} {first}'.strip()])
    return table(['Signal release' if extra else 'Release','ATR20','Up pts','Up / ATR','Down pts','Down / ATR','First 1 ATR'],rows)


def news(x, extra=False):
    rows = []
    for v in x.itertuples():
        title=f'{v.symbol} {v.release}' if extra else v.release
        am = ('Y' if v.am_record else 'N')+' / '+('Y' if v.am_contract_record else 'N')
        dates = []
        for s in v.news.split(' | ') if pd.notna(v.news) else []:
            day, body=s.split(' ',1)
            event, delta=body.rsplit(' ',1)
            day_name = pd.Timestamp(day).strftime('%d %b')
            name = day_name+' '+event+' '+point(float(delta))
            if pd.notna(v.majority) and day in v.majority:
                part = next(line.split()[-1] for line in v.majority.split(' | ') if line.startswith(day))
                name = f'**{name} ({part})**'
            dates.append(name)
        rows.append([title,point(100*v.lf_share,2)+'%',point(100*v.am_share,2)+'%',am,
                     point(v.p10),'<br>'.join(dates) if dates else 'None'])
    return table(['Release','LF/OI','AM/OI','AM high¹','ZN pts','Release day and daily ZN points'],rows,6)


def trigger(t):
    r = t['threshold']
    rows = []
    for name,caption in [('now','21 Dec 2026'),('later','From '+r['expiry'])]:
        a=r[name]
        rows.append([caption,a['held'],f"{a['net']:,} / {a['oi']:,}".replace('-','−'),
                     point(100*a['fraction'],6)+'%',f"{a['threshold']:,}".replace('-','−'),f"{a['more']:,}"])
    return table(['As of positions','Binding report','Net / OI then','Minimum share','First qualifying net','More short'],rows,2)


def refresh(check=False):
    verify()
    path = ROOT/'result.md'
    report = path.read_text()
    t = json.loads((CACHE/'tests.json').read_text())
    d = pd.read_csv(ROOT/'events.csv',dtype={'code':str})
    old,extra = d[d['sample']=='scan'],d[d['sample']!='scan']
    sections = dict(prices(t,old), fresh=fresh(t), controls=matches(old), shifts=shifts(t), grid=grid(t),
                    paths=paths(old), freshpaths=paths(extra,True), news=news(old),
                    freshnews=news(extra,True), threshold=trigger(t))
    assert t['grade']=='D' and report.startswith('# Grade D')
    for name, body in sections.items():
        start = '<!-- '+name+' -->'
        end = '<!-- /'+name+' -->'
        report,n = re.subn(start+'.*?'+end, lambda _: start+'\n\n'+body+'\n\n'+end, report, flags=re.S)
        assert n==1, name
    if check:
        assert report==path.read_text(), 'numeric table drift'
    else:
        path.write_text(report)
    print('Checked' if check else 'Refreshed',len(sections),'tables')


if __name__=='__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--check',action='store_true')
    refresh(cli.parse_args().check)
