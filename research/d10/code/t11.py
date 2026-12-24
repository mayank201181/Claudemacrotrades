"""First foreign buy after at least ten KRX net sales. Run after the common markets build.

D07 (f580dbf, t03) supplies venue, investor classification and calendar conventions.
The event here is the *next positive print*, and every outcome begins at its close.
"""
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
import re
from zipfile import ZipFile

import numpy as np
import pandas as pd
import requests

from common import (BRICK, NAVY, TEAL, GREY, chart, finish, fmt, price, record,
                    report_states, states, table)
from seoul import build as seoul
from sources import CACHE, CODE, END, WORK, verify

TOPIC = '11'
TITLE = 'KOSPI · first foreign net buy after ≥10 consecutive net sales'
ROOT = WORK / 'prior'
PIN = 'jejukairos/ai-credit-risk-dashboard/e4c7ea51e9924d82e4b6b5bc3f26b513223d96dd/'
FILES = {**{k:PIN+'data/'+k for k in ('kr_investors_krx.csv','kr_investors.csv','kospi_long.csv')},
         'update.py':PIN+'update.py'}
H = (1, 2, 5, 20)
KEYS = [f'+{h}' for h in H]
SAMPLES = ('Streak ends','All buys','All dates')


def sources():
    verify()
    ROOT.mkdir(exist_ok=True,parents=True)
    receipts = []
    for name, suffix in FILES.items():
        url = 'https://raw.githubusercontent.com/' + suffix
        path = ROOT / name
        if not path.exists():
            r = requests.get(url, timeout=45, allow_redirects=False,
                             headers={'User-Agent':'D10-public-research/1.0'})
            assert r.status_code == 200, (name, r.status_code)
            path.write_bytes(r.content)
        stamp = datetime.fromtimestamp(path.stat().st_mtime,timezone.utc).isoformat(timespec='seconds')
        receipts.append(dict(file=name, url=url, sha256=sha256(path.read_bytes()).hexdigest(),fetched_utc=stamp))
    manifest = CODE/'t11_sources.csv'
    if manifest.exists():
        assert pd.read_csv(manifest)[['file','url','sha256']].equals(
            pd.DataFrame(receipts)[['file','url','sha256']])
    else:
        pd.DataFrame(receipts).to_csv(manifest,index=False)
    # Read source methodology only. The downloaded script is never executed.
    method = (ROOT/'update.py').read_text()
    assert all(s in method for s in ('"foreign": ["9000", "9001"]','kr_investors_krx.csv',
                                     '("KRX", "NXT")', '/ 1e8, 2', '< "1540"'))
    # Check the entire C12 futures-only inventory including the latest two reports.
    def inventory(text):
        assert 'JAPANESE YEN' in text
        assert not re.search(r'KOREA|KOSPI|KRW|KRX|\bWON\b',text,re.I)
    files = [CACHE/'back.zip',*sorted(CACHE.glob('tff*.zip'))]
    assert len(files)==18
    for path in files:
        with ZipFile(path) as z:
            data = pd.read_csv(BytesIO(z.read(z.namelist()[0])),encoding='latin1',usecols=[0])
        inventory(' '.join(data.iloc[:,0].unique()))
    for stamp in ('121626','122126'):
        inventory((CACHE/f'financial_lf{stamp}.htm').read_text(encoding='latin1'))


def load():
    def read(name):
        return pd.read_csv(ROOT/name,index_col='date',parse_dates=['date']).loc[:END]
    k = price('KOSPI')
    assert k.equals(read('kospi_long.csv').kospi)
    def foreign(name):
        d = read(name)
        f = d.loc[d.market.eq('kospi'),'foreign']/10  # KRW 100 million into KRW billion
        assert f.index.equals(k.loc[f.index[0]:].index) and f.notna().all() and f.index.is_unique
        return f
    f, combined = foreign('kr_investors_krx.csv'), foreign('kr_investors.csv')
    assert f.ne(0).all() and len(f)==5422
    assert combined.iloc[-14:-1].lt(0).all() and combined.iloc[[-15,-1]].gt(0).all()
    assert f.index[0] == pd.Timestamp('2005-01-03')
    krw, ktb = seoul()
    # Use cash equity sessions as the common end-date grid, with no FX carry.
    krw = krw.reindex(k.loc[krw.index[0]:].index)
    assert krw.notna().all() and krw.index[0]==pd.Timestamp('2010-01-04')
    assert (k.iloc[-2:].tolist(),krw.iloc[-2:].tolist())==([5173.41,5223.44],[1339.3,1338.9])
    assert np.allclose([f.iloc[-1],combined.iloc[-1]],[20.618,260.213])
    return f, {'KOSPI':k,'USDKRW':krw}, ktb


def events(f):
    neg = f.lt(0)
    run = neg.groupby((~neg).cumsum()).cumsum().shift()
    starts = f.gt(0) & run.ge(10)
    assert starts.equals(f.gt(0) & neg.shift().rolling(10).sum().eq(10))
    # No same-day sale. Censor the full five-session question for incomplete paths.
    next_five = pd.concat({i:f.shift(-i) for i in range(1,6)},axis=1)
    complete = next_five.notna().all(axis=1)
    sold = next_five.lt(0).any(axis=1).astype(float).where(complete)
    d = pd.DataFrame({'event':f.index,'net_buy_bn':f,'prior_sales':run,'signal':starts,'sold_again':sold})
    d['first_sale'] = pd.NaT
    d['first_sale_lag'] = np.nan
    for i in np.flatnonzero(starts):
        n = int(run.iloc[i])
        assert f.iloc[i-n-1] > 0 and f.iloc[i-n:i].lt(0).all() and f.iloc[i]>0
        if complete.iloc[i] and sold.iloc[i]:
            lag = int(np.flatnonzero(f.iloc[i+1:i+6].lt(0))[0])+1
            d.loc[f.index[i],['first_sale','first_sale_lag']] = [f.index[i+lag],lag]
    assert starts.sum()==38 and starts.iloc[-1] and run.iloc[-1]==13
    assert f.index[-14]==pd.Timestamp('2026-12-04') and f.index[-1]==END
    return d


def analyse(data, prices, ktb):
    panels = {}
    for asset,x in prices.items():
        d = states(asset,px=x,y2=ktb,local=True).shift().join(data,how='inner')
        d['start_mark'] = x
        for h in H:
            d[f'end_{h}'] = x.index.to_series().shift(-h)
            d[f'+{h}'] = (100*(x.shift(-h)/x-1)).round(9)
        d['context'] = d.prior_sales.fillna(0).astype(int).astype(str) + ' sales'
        hist = d[d.signal & d.event.lt(END)]
        assert hist[KEYS].notna().all().all() and d.iloc[-1][KEYS].isna().all()
        assert d.pre.iloc[-1]==pd.Timestamp('2026-12-22')
        assert hist.pre.lt(hist.event).all() and hist.net.isna().all()
        desc = (f'{asset} % from the first KRX net-buy close after ≥10 straight sales through +1, +2, +5 and '
                f'+20 KRX closes. From {d.index[0].date()} through 2026-12-23, all starts as base. '
                'Pre-state through the previous session, Korea 2y from March 2021. '
                '+5 and +20 are background, not caused by the event.')
        record(TOPIC,asset,hist,d.iloc[-1],KEYS,desc,base=d)
        panels[asset] = d
    report_states(TOPIC,TITLE)
    return panels


def statistics(panels):
    # Keep the matched prior-week denominators alongside the unconditional figures.
    rows = []
    for asset,d in panels.items():
        masks = (d.signal, d.net_buy_bn.gt(0), d.event.notna())
        for label,mask in zip(SAMPLES,masks):
            def add(field,bucket,gate):
                x = d.loc[mask & gate,field].dropna()
                rows.append(dict(asset=asset,sample=label,prior_week=bucket,measure=field,
                                 start=d.index[0],cut=END,n=len(x),hits=x.gt(0).sum(),
                                 hit_pct=100*x.gt(0).mean(),median_pct=x.median() if field!='sold_again' else np.nan,
                                 window=('Any KRX net sale in sessions +1 to +5 after start close'
                                         if field=='sold_again' else f'{asset} higher from start close to {field} KRX closes')
                                 + ('. Prior sign over five KRX sessions through D−1' if bucket!='all' else '')
                                 + ('. Background, not caused by the event' if field in ('+5','+20','sold_again') else '')))
            for key in KEYS:
                add(key,'all',d.event.notna())
            if asset=='KOSPI':
                add('sold_again','all',d.event.notna())
                add('+5','up',d.w.gt(0))
                add('+5','down',d.w.lt(0))
    out = pd.DataFrame(rows).set_index(['asset','sample','prior_week','measure'])
    out.to_csv(CODE/'t11_counts.csv',float_format='%.9g',date_format='%Y-%m-%d')
    return out


def figure(t):
    fig,ax = chart('Foreigners sold again within five sessions in all 37 prior cases',
        'First buy after ≥10 net sales in a row  ·  Buy-day close → +5 KRX closes  ·  3 Jan 2005–23 Dec 2026',4.25)
    fig.subplots_adjust(left=.27,right=.642,top=.714,bottom=.238)
    ax.set_xlim(-2,102)
    ax.set_ylim(-.48,3.48)
    ax.set_xticks([0,25,50,75,100],['0%','25%','50%','75%','100%'])
    ax.set_yticks([])
    ax.grid(axis='x')
    cols = [('Streak ends', TEAL, 1.18), ('All buys',NAVY,1.485), ('All dates',BRICK,1.79)]
    for label,color,x in cols:
        ax.text(x,1.048,label,weight='bold',ha='center',color=color,transform=ax.transAxes)
    for y,(text,week,metric) in enumerate([
        ('Any net sale, +1 to +5','all','sold_again'),
        ('KOSPI up at +5','all','+5'),
        ('Up after prior gain','up','+5'),
        ('Up after prior loss','down','+5')]):
        yy=3-y
        ax.text(-.06,yy,text,ha='right',va='center',weight='bold' if y<2 else 'normal',
                color=NAVY if y<2 else GREY,transform=ax.get_yaxis_transform())
        if y:
            ax.axhline(yy+.5,color='#dbe4ec',lw=.7,xmin=-.59,xmax=1.94,clip_on=False)
        for (label,color,x),offset,marker in zip(cols,(.235,0,-.235),('o','s','D')):
            r=t.loc[('KOSPI',label,week,metric)]
            ax.scatter(r.hit_pct,yy+offset,c=color,s=49 if marker=='o' else 27,marker=marker,zorder=4)
            ax.text(x,yy,f'{r.hits:,}/{r.n:,}',ha='center',va='center',color=color,
                    weight='bold' if label==SAMPLES[0] else 'normal',transform=ax.get_yaxis_transform())
    finish(fig,TOPIC,'KRX via Naver. Prior gain or loss = five KOSPI sessions through D−1. +5 is background, not caused by the event.')


def publish(panels,t):
    def ratio(q):
        return f'{q.hits:,}/{q.n:,}'
    def triplet(week,measure):
        return [t.loc[('KOSPI',name,week,measure)] for name in SAMPLES]
    a,b,c = triplet('all','sold_again')
    assert [ratio(q) for q in (a,b,c)]==['37/37','2,155/2,618','4,808/5,417']
    first = (f'Foreigners sold again within five KRX sessions after {ratio(a)} streak ends '
             f'vs {ratio(b)} net-buy days and {ratio(c)} sessions overall.')
    rows = []
    for asset in panels:
        for i,name in enumerate(SAMPLES):
            group = [t.loc[(asset,name,'all',key)] for key in KEYS]
            label = f'**{asset} · streak ends**' if i==0 else name
            counts = [f'{q.n:,}' for q in group]
            n = counts[0] if len(set(counts))==1 else ' / '.join(counts)
            rows.append([label,n,*[fmt(q.median_pct) for q in group]])
    m = panels['KOSPI']
    assert m.iloc[-1].w>0 and m.iloc[-1].ma50==m.iloc[-1].ma200==0
    def summary(direction):
        e,buys,full = triplet(direction,'+5')
        return (f'{ratio(e)} ({fmt(e.median_pct)}%) vs {ratio(buys)} ({fmt(buys.median_pct)}%) '
                f'for matched buys and {ratio(full)} ({fmt(full.median_pct)}%) for all matched starts')
    pending = ('On 23 Dec foreigners bought a net KRW20.618bn on KRX after 13 straight sales from 4 to 22 Dec. '
               'Including NXT gives +KRW260.213bn. KOSPI closed at 5,223.44 and USDKRW at 1,338.9. '
               'All forward windows are pending.')
    lead = (f'**{first}** A single net sale qualifies. ' + pending)
    window = ('**Median % from the first net-buy close after ≥10 consecutive net sales**, or the indicated '
              'comparison close, through +1, +2, +5 and +20 KRX closes. Counts follow horizon order. '
              'KOSPI starts 3 Jan 2005, Seoul USDKRW 4 Jan 2010. Both end 23 Dec 2026. '
              '+5 and +20 are background, not caused by the event.')
    split = (f'**Prior week.** KOSPI gained {m.iloc[-1].w:.2f}% in the five sessions to 22 Dec but stayed '
             f'below its 50- and 200-session means. After prior gains, KOSPI closed higher at +5 in {summary("up")}. '
             f'After prior declines, the figures were {summary("down")}. Parentheses show median returns. '
             '[All pre-event splits and five nearest](code/t11_states.md) · [Counts](code/t11_counts.csv).')
    detail = ('[Naver data and venue definitions](code/t11_sources.csv) · [Seoul close and KTB 2y](code/seoul_sources.csv). '
              'Foreign codes 9000 and 9001. The collector waits until 15:40 KST, '
              'after the close. History excludes NXT. 16/37 cases predate 2010. KTB 2y starts in Mar 2021. No KOSPI or KRW leveraged-funds series in the '
              '[CFTC files](code/market_sources.csv). **Sources wanted** — earlier Seoul FX closes and '
              'direct KRX release timestamps.')
    parts = ['## 11. '+TITLE,lead,window,table(['Market · start','n',*KEYS],rows),split,
             '![Foreign selling and KOSPI gains within five sessions](charts/t11.png)',detail]
    (WORK/'t11.md').write_text('\n\n'.join(parts)+'\n')
    record = dict(topic=TITLE,headline='After ≥10 consecutive net sales, foreigners sold again in at least one '
                  'of the five KRX sessions after the first net-buy close in all 37 prior cases.',
                  n=37,base_rate=f'{ratio(b)} all net-buy days and {ratio(c)} all sessions, 3 Jan 2005–23 Dec 2026.',
                  caveat='A single negative day counts. KRX only. 16/37 predate 2010. The 23 Dec 2026 buy has no forward outcome. '
                  'Five sessions are background, not caused by the event.',
                  assets=['KOSPI','USDKRW'],as_of='2026-12-23',
                  why_rejected='The first purchase looked like a turn in flows. None of 37 cases stayed free of selling '
                  'over the next five KRX sessions vs 463/2,618 buys and 609/5,417 dates overall.')
    (WORK/'t11.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n')
    (WORK/'t11.bullet').write_text('- **KOSPI, 23 Dec first net buy after 13 sales.** '+first+
        ' A single negative print counts. KRX only. Background, not caused by the event.\n')


if __name__=='__main__':
    sources()
    flow,prices,ktb = load()
    panels = analyse(events(flow),prices,ktb)
    summary = statistics(panels)
    figure(summary)
    publish(panels,summary)
