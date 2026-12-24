"""Offline verification. Recompute split denominators and audit the published decision clocks."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote

import numpy as np
import pandas as pd
from PIL import Image

from sources import BASE, CHARTS, CODE, END, OUTPUT, ROOT, WORK, verify

FIELDS = {'topic','headline','n','base_rate','caveat','assets','as_of','why_rejected'}
NAMES = [f't{j:02}' for j in range(1,13)]


def dated(s):
    return pd.to_datetime(s,errors='raise',format='mixed')


def same(x, y, tol=1e-6):
    np.testing.assert_allclose(x,y,rtol=tol,atol=tol,equal_nan=True)


def price(k):
    return pd.read_csv(OUTPUT/f'{k}.csv',index_col=0,parse_dates=[0]).value


def verify_markets():
    for row in pd.read_csv(CODE/'market_coverage.csv').itertuples():
        k = row.asset
        x = price(k)
        assert x.index.is_unique and x.index.is_monotonic_increasing
        assert x.index.max() == END and x.index.min() == pd.Timestamp(row.start)
        assert len(x) == row.n and np.isfinite(x).all()
        assert set(pd.date_range('2026-12-21',END)) <= set(x.index),k
        assert sha256((OUTPUT/f'{k}.csv').read_bytes()).hexdigest() == row.sha256
        same(x.iloc[-1],row.last)
    for n in [5,10]:
        x = price(f'US{n}Y') - price(f'USREAL{n}')
        y = price(f'USBE{n}')
        same(x.loc[y.index],y)
    assert sha256((OUTPUT/'positions.csv').read_bytes()).hexdigest()==(CODE/'positions.sha256').read_text().split()[0]
    pos = pd.read_csv(OUTPUT/'positions.csv',parse_dates=['released','report'])
    assert pos.released.max() == END and pos.report.lt(pos.released).all()
    assert (pos.long - pos.short).equals(pos.net)
    assert not pos.duplicated(['asset','released']).any()


def audit_neighbours(rows, ref, outcomes, nearest):
    """Independently recover the selected dates and scores from the published state ledgers."""
    grouping=(('w','m','zw','zm'),('ma50','ma200'),('y5','y21'),
              ('net','pctile','change'),('rv','dxy5'))
    errors=[]
    seen=np.zeros(len(rows),dtype=int)
    for cols in grouping:
        if ref.asset in ('US2Y','JP2Y','JGB2') and cols[0]=='y5':
            continue
        keys=[k for k in cols if pd.notna(ref[k]) and rows[k].std()>1e-10]
        if not keys:
            continue
        a=rows[keys].to_numpy(float)
        diff=(a-ref[keys].to_numpy(float))/np.nanstd(a,axis=0,ddof=1)
        seen+=np.isfinite(diff).any(axis=1)
        errors.append(np.nan_to_num(diff**2,nan=1.).mean(axis=1))
    if not errors:
        assert nearest.empty
        return
    paths=rows.copy()
    paths['score']=np.sqrt(np.mean(errors,axis=0))
    eligible=(seen>=3) & (paths.pre<ref.pre) & paths[outcomes].notna().all(axis=1)
    expected=paths.loc[eligible].sort_values(['score','pre'],ascending=[True,False],kind='stable').head(5)
    assert expected.pre.tolist()==nearest.pre.tolist(),ref['sample']
    same(expected.score,nearest.distance,1e-5)
    same(expected[outcomes],nearest[outcomes])


def audit_splits(key):
    f = CODE / (key + '_splits.csv')
    if not f.exists():
        return
    s = pd.read_csv(f,dtype={"outcome":str})
    if 'bucket' not in s:
        return
    e = pd.read_csv(CODE/(key+'_events.csv'))
    near = pd.read_csv(CODE/(key+'_nearest.csv'))
    refs = pd.read_csv(CODE/(key+'_targets.csv'))
    assert refs['sample'].is_unique
    assert s.n.ge(0).all() and s.base_n.ge(0).all()
    assert (s.up+s.down+s.flat).eq(s.n).all()
    assert (s.base_up+s.base_down+s.base_flat).eq(s.base_n).all()
    assert s.loc[s.n.gt(0),'median'].notna().all()
    assert s.loc[s.base_n.gt(0),'base_median'].notna().all()
    assert s.window.notna().all()
    for frame in [e,near,refs]:
        for field in ['pre','event','report','released','ydate','w_start','m_start','end','end_1','end_2','end_5','end_20','next_close']:
            if field not in frame:
                continue
            d = dated(frame[field])
            assert d.dropna().le(END).all(),(key,field)
            if field in ['report','released','ydate','w_start','m_start']:
                assert (d.isna() | d.le(dated(frame.pre))).all(), (key,field)
        if 'event' in frame and key!='t06':
            assert (frame.event.isna() | frame.pre.isna() | dated(frame.pre).lt(dated(frame.event))).all(),key
    for sample, block in s.groupby('sample'):
        rows = e[e['sample']==sample]
        ref = refs.loc[refs['sample']==sample].iloc[0]
        nearest = near.loc[near['sample']==sample]
        assert len(nearest)<=5 and nearest.distance.is_monotonic_increasing
        assert nearest.blocks.ge(3).all() and dated(nearest.pre).lt(pd.Timestamp(ref.pre)).all()
        assert set(['w','m','ma50','ma200','rv','net','y5','y21'])<=set(block.feature)
        for (outcome,feature), part in block.groupby(['outcome','feature']):
            z = rows[feature]
            y = rows[outcome]
            bound = {'rv':1.,'pctile':50.}.get(feature,0.)
            masks = {'>':z>bound,'<=':z<=bound,'<':z<0,'=':z==0,'<-1':z< -1,
                     '-1..+1':z.between(-1,1),'>+1':z>1}
            for r in part.itertuples():
                data = y[masks[r.bucket]].dropna()
                assert len(data)==r.n,(key,sample,outcome,feature,r.bucket,len(data),r.n)
                assert (data>0).sum()==r.up and (data<0).sum()==r.down
                if len(data):
                    same(data.median(),r.median)
        assert nearest[list(block.outcome.unique())].notna().all().all()
        audit_neighbours(rows,ref,list(block.outcome.unique()),nearest)
    print(f'{key} • {len(e)} event/asset rows, {len(s)} split cells, {len(near)} neighbours')


def verify_touches():
    rows = pd.read_csv(CODE/'t06_touches.csv')
    assert len(rows)==12*2*4
    coverage=pd.read_csv(CODE/'t06_coverage.csv')
    assert len(coverage)==12*21 and not coverage.duplicated(['asset','year']).any()
    events=pd.read_csv(CODE/'t06_events.csv')
    assert len(events)==coverage.eligible.sum()
    assert events.end.gt(events.pre).all()
    assert set(rows.barrier_pct)=={.5,1,1.5,2}
    for (k,direction), t in rows.groupby(['asset','direction']):
        for col in ['turn','other','rv5']:
            assert t.sort_values('barrier_pct')[col+'_hits'].is_monotonic_decreasing
            same(100*t[col+'_hits']/t[col+'_n'],t[col+'_pct'])
        fs=events.loc[events.asset==k]
        assert fs.vol_match.sum()==5
        for r in t.itertuples():
            m=fs.high_pct.ge(r.barrier_pct-1e-8) if direction=='up' else fs.low_pct.le(-r.barrier_pct+1e-8)
            assert m.sum()==r.turn_hits and m[fs.vol_match].sum()==r.rv5_hits
            assert r.other_n==coverage.loc[coverage.asset==k,'base_n'].sum()


def verify_orders():
    data=pd.read_csv(CODE/'t02_surprises.csv')
    same(data.actual-data.survey,data.surprise)
    use=data.sd.notna() & data.sd.gt(0)
    same(data.loc[use,'surprise']/data.loc[use,'sd'],data.loc[use,'z'])
    d=pd.read_csv(CODE/'t02_daily.csv')
    for k in ['US2Y','US10Y','SPX','DXY']:
        x=price(k)
        pre=d[k+'_pre'].map(x.rename(index=lambda t: t.strftime('%Y-%m-%d')))
        for end,h in [('event','D0'),(k+'_next_close','+1')]:
            p=d[end].map(x.rename(index=lambda t: t.strftime('%Y-%m-%d')))
            y=100*(p-pre) if k.startswith('US') else 100*(p/pre-1)
            same(y,d[k+'_'+h])
    u=d[(d.event<'2026-12-23') & (d['sample']=='Home sales')]
    assert len(u)==223 and u.signal.sum()==15
    assert (u.US10Y_D0<0).sum()==104 and (u[u.signal].US10Y_D0<0).sum()==10


def raw_turn_comparisons():
    """Recount barriers by direct session indexing, independently of the rolling windows."""
    from t06 import PAIR,PINS,oanda,proxies
    from sources import CACHE
    fixes=pd.read_csv(CACHE/'t06_ECB.csv',usecols=['TIME_PERIOD','CURRENCY','OBS_VALUE'],
                      parse_dates=['TIME_PERIOD']).pivot(
        index='TIME_PERIOD',columns='CURRENCY',values='OBS_VALUE').sort_index()
    dates=pd.read_csv(CODE/'t06_coverage.csv',parse_dates=['entry','end'])
    observations=pd.read_csv(CODE/'t06_events.csv',parse_dates=['pre']).set_index(['asset','pre'])
    result=pd.read_csv(CODE/'t06_touches.csv')
    n=0
    for asset in PAIR:
        x, px, *_ = oanda(asset) if asset in PINS else proxies(asset,fixes)
        target=np.log(px.tail(21)).diff().std()*np.sqrt(252)*100
        rows=result.loc[result.asset.eq(asset)]
        same(rows.rv20_target,target)
        c,h,l,ok=(v.to_numpy() for v in [x.close,x.high,x.low,x.reason.eq('')])
        pool=[]
        for r in dates[dates.asset.eq(asset) & dates.eligible].itertuples():
            a,b=x.index.get_indexer([r.entry,r.end])
            assert b-a==r.sessions and a>=0 and ok[a+1:b+1].all()
            rec=observations.loc[(asset,r.entry)]
            same([c[a],100*(max(h[a+1:b+1])/c[a]-1),100*(min(l[a+1:b+1])/c[a]-1)],
                 [rec.level,rec.high_pct,rec.low_pct])
            year=np.where(x.index.year==r.year)[0]
            start=year[year!=a]
            end=start+r.sessions
            assert end.max()<len(x)
            idx=start[:,None]+np.arange(1,r.sessions+1)
            use=ok[idx].all(axis=1) & np.isfinite(c[start]) & np.isfinite(c[end])
            assert use.sum()==r.base_n
            high=h[idx[use]].max(axis=1)/c[start[use]]
            low=l[idx[use]].min(axis=1)/c[start[use]]
            pool.append(np.column_stack((high,low)))
        controls=np.vstack(pool)
        n+=len(controls)
        for r in rows.itertuples():
            k=r.barrier_pct/100
            hits=controls[:,0]>=1+k-1e-12 if r.direction=='up' else controls[:,1]<=1-k+1e-12
            assert len(hits)==r.other_n and int(hits.sum())==r.other_hits,(r.asset,r.direction,k)
        turns=observations.loc[asset]
        diff=np.abs(np.log(turns.rv20/target))
        assert turns.vol_match.equals(diff.rank(method='first')<=5)
    print(f'Turn paths • {len(observations)} starts and {n:,} non-turn controls, all barriers')


def check_ledgers():
    oil=pd.read_csv(CODE/'t04_events.csv')
    assert oil.event.is_unique and oil.D0.le(-3.5+1e-8).all()
    assert oil.loc[oil.tagged,'w'].gt(0).all()
    assert oil.retraced.eq(oil.first_hit.notna()).all()
    assert (len(oil),oil.tagged.sum(),oil.retraced.sum(),oil[oil.tagged].retraced.sum())==(446,24,128,7)
    assert oil[oil.tagged].event.ge('2026').sum()==13
    assert oil.event.max()<'2026-12-23'
    weeks=pd.read_csv(CODE/'t05_weeks.csv')
    auctions=pd.read_csv(CODE/'t05_auctions.csv')
    assert weeks.over_2_lakh.equals(weeks.deficit_cr.gt(200000))
    assert auctions.most.equals(2*auctions.competitive_cr<auctions.tenders_cr)
    issues=pd.read_csv(CODE/'t05_issues.csv')
    assert issues.shortfall.equals(2*issues.award<issues.notified)
    flagged=issues.groupby('event').shortfall.any()
    assert auctions.shortfall.equals(auctions.event.map(flagged))
    for f,kind,want in [(weeks,'over_2_lakh',(19,15,886,356)),(auctions,'shortfall',(13,10,884,404))]:
        same((dated(f.next_date)-dated(f.event)).dt.days,f.calendar_days)
        assert f.calendar_days.dropna().gt(0).all()
        within=f.calendar_days.le(2)
        assert (f[kind].sum(),within[f[kind]].sum(),len(f),within.sum())==want
    cal=pd.read_csv(CODE/'t07_calendar.csv')
    assert len(cal)==89 and cal.event.is_unique and (cal.meeting<cal.event).all()
    assert cal.iloc[-1].event=='2026-12-28' and cal.iloc[-1].hiked
    j=pd.read_csv(CODE/'t07_events.csv')
    fx=j[j['sample'].str.endswith('All summaries') & j.asset.eq('USDJPY')]
    assert set(fx.event)==set(cal.event.iloc[:-1]) and len(fx)==88 and fx.hiked.sum()==6
    for k in ['60m','D0','+1']:
        mark=fx['hour' if k=='60m' else 'mark_'+k]
        same(100*(mark/fx.start-1),fx[k])
    assert (dated(fx.pre)<dated(fx.event)).all()
    budgets=pd.read_csv(CODE/'t08_announcements.csv')
    jp=pd.read_csv(CODE/'t08_events.csv')
    assert set(jp.loc[jp['sample'].str.startswith('December Cabinet'),'event'])==set(budgets.loc[budgets.type.eq('Cabinet'),'date'])
    y=jp[jp['sample'].eq('10y JGB, bp')]
    assert y.five_bp.ge(15).all() and y.event.is_unique
    pre=y[y.m.lt(0)]['+5'].dropna()
    assert (len(pre),pre.lt(0).sum())==(8,7)
    same(pre.median(),-4.6)
    sg=CODE/'t09_events.csv'
    if sg.is_file():
        sg=pd.read_csv(sg)
        marks=pd.read_csv(CODE/'t09_marks.csv')
        sg=sg[sg['sample'].str.contains('All core CPI dates') & sg.asset.eq('USDSGD')].set_index('event')
        marks=marks[marks.pair.eq('USDSGD')].set_index('event').loc[sg.index]
        for k in ['H1','D0','D1','D2']:
            same(10000*(marks['hour' if k=='H1' else k]/marks.initial-1),sg[k],1e-5)
    print('Ledgers • Brent cut and retracements, RBI awards and lags, BoJ clocks, JGB jumps and SGD tape')


def receipts(raw):
    """Cover shared and topic-specific receipts, including repeated names at different vintages."""
    from hashlib import file_digest
    from collections import defaultdict
    from functools import lru_cache
    from urllib.parse import urlsplit
    from sources import HOSTS, read_git
    files=defaultdict(list)
    if raw:
        for p in WORK.rglob('*'):
            if p.is_file():
                files[p.name].append(p)
    @lru_cache(maxsize=None)
    def digest(p):
        with p.open('rb') as f:
            return file_digest(f,'sha256').hexdigest()
    count=0
    for manifest in sorted(CODE.glob('*_sources.csv')):
        rows=pd.read_csv(manifest)
        assert rows.file.is_unique and rows.sha256.str.fullmatch('[0-9a-f]{64}').all()
        for r in rows.itertuples():
            count+=1
            if r.url.startswith('git:'):
                _,oid,name=r.url.split(':')
                assert re.fullmatch('[0-9a-f]{40}',oid) and name.startswith('research/')
                if raw:
                    assert sha256(read_git(oid,name)).hexdigest()==r.sha256
                continue
            u=urlsplit(r.url)
            assert u.scheme=='https' and u.hostname in HOSTS|{'github.com'},r.url
            assert not u.username and not u.password
            if raw:
                if u.hostname=='github.com' and '/Claudemacrotrades/blob/' in u.path:
                    oid,ref=u.path.split('/blob/')[1].split('/',1)
                    assert sha256(read_git(oid,ref)).hexdigest()==r.sha256
                elif not any(digest(p)==r.sha256 for p in files[r.file]):
                    # Narrow snapshots preserve the observation when the window expires.
                    if files[r.file] or u.hostname!='query1.finance.yahoo.com':
                        raise AssertionError((manifest,r.file,r.url))
                    assert manifest.stem in {'t02_sources','t07_sources','t10_sources'}
    print(f'Receipts • {count} source rows, ' + ('local hashes checked' if raw else 'URL and hash format checked'))


def more_ledgers():
    t=pd.read_csv(CODE/'t01_events.csv')
    assert (t.event<=t.us_day).all() and (t.entry>t.us_day).all()
    assert t.taiex_pct.le(-3).all() and t.sox_pct.ne(0).all()
    same(100*(t.taiex_close/t.taiex_pre-1),t.taiex_pct,1e-5)
    same(100*(t.sox_close/t.sox_pre-1),t.sox_pct,1e-5)
    for n in (1,2,5):
        end=t[f'end_{n}']
        assert (end.isna() | end.gt(t.entry)).all()
        same(100*(t[f'mark_{n}']/t.entry_mark-1),t[f'+{n}'],1e-5)
    tw=t[t.asset.eq('TAIEX') & t.sox_pct.gt(0)]
    assert (len(tw),tw['+2'].gt(0).sum())==(54,29)
    assert (tw.w.gt(0).sum(),(tw.w.gt(0)&tw['+2'].gt(0)).sum())==(14,4)
    r=pd.read_csv(CODE/'t03_highs.csv')
    assert r.higher.equals(r.real_5y.gt(r.prior_high))
    assert r.first_in_60.equals(r.higher & r.highs_in_prior_59.eq(0))
    assert r.higher.sum()==24 and r.first_in_60.sum()==3
    assert r.iloc[-1].gap_bp==8 and r.iloc[-1].date=='2026-12-23'
    states=pd.read_csv(CODE/'t03_events.csv')
    assert set(states.event)==set(r.loc[r.first_in_60,'date']) and len(states)==21
    for n in (5,20,60):
        end=states[f'mark_{n}']
        delta=np.where(states.asset.str.startswith('US'),end-states.start_mark,end/states.start_mark-1)
        same(100*delta,states[f'+{n}'],1e-5)
    m=pd.read_csv(CODE/'t10_releases.csv')
    same(m.actual-m.survey,m.surprise_pp)
    assert m.beat_on_hold.equals(m.hold&m.surprise_pp.gt(0))
    assert (m.released<=m.pre).all() and (m.pre<m.event).all()
    assert m.meeting.lt(m.event).all()
    assert m.iloc[-1].unit=='YoY %' and pd.isna(m.iloc[-1].z)
    assert m.loc[m.eligible,'unit'].eq('first half %').all()
    history=m[m.eligible]
    same(history.surprise_pp/history.sd_pp,history.z)
    for k in ['60m','D0','+1','+2']:
        same(100*(m['hour' if k=='60m' else 'mark_'+k]/m.start-1),m[k])
    sub=history[history.beat_on_hold]
    assert (len(history),len(sub),sub.net.gt(0).sum())==(129,22,19)
    assert sub[['60m','D0','+2']].lt(0).sum().tolist()==[10,14,15]
    assert history[['60m','D0','+2']].lt(0).sum().tolist()==[59,66,68]
    buys=pd.read_csv(CODE/'t11_events.csv')
    assert buys.net_buy_bn.gt(0).all() and buys.prior_sales.ge(10).all()
    k=buys.loc[buys.asset.eq('KOSPI')]
    assert len(k)==37 and k.first_sale_lag.between(1,5).all()
    assert k.w.gt(0).sum()==18 and k.loc[k.w.gt(0),'+5'].gt(0).sum()==4
    korea=pd.read_csv(CODE/'t12_errors.csv')
    assert dated(korea.month).max()==pd.Timestamp('2026-11-01')
    assert (korea.oil_end<=korea.cut).all() and (korea.input_cpi_through<korea.month).all()
    assert (korea.cut<korea.release).all()
    same(korea.nowcast_yoy-korea.actual,korea.rule_error)
    same(korea.consensus-korea.actual,korea.poll_error)
    for d,answer in [(korea,(141,0.204,0.178)),(korea[dated(korea.month).dt.month.eq(12)],(11,0.155,0.109))]:
        assert (len(d),round(d.rule_error.abs().mean(),3),round(d.poll_error.abs().mean(),3))==answer
    print('Ledgers • SOX clocks, real-yield states, CPI surveys, KRX sale resumption and paired errors')


def scope():
    verify()
    for cmd in [['git','diff','--name-only',BASE,'--'],['git','ls-files','--others','--exclude-standard']]:
        entries=subprocess.check_output(cmd,cwd=ROOT.parents[1],text=True).splitlines()
        assert all(k.startswith('research/d10/') and '/.work/' not in k for k in entries),entries[:3]


def publication():
    items=json.loads((ROOT/'codex_research.json').read_text())
    assert isinstance(items,list) and len(items)==12 and len({i['topic'] for i in items})==12
    for i in items:
        assert set(i)==FIELDS and isinstance(i['n'],int) and i['n']>=0
        assert all(isinstance(i[k],str) and i[k].strip() for k in ('headline','topic','caveat','base_rate'))
        assert isinstance(i['why_rejected'],str) and isinstance(i['assets'],list) and i['assets']
        assert i['as_of']=='2026-12-23'
    report=(ROOT/'stands_out.md').read_text()
    assert [int(n) for n in re.findall(r'^## (\d+)\.',report,re.M)]==list(range(1,13))
    assert 1<=len(re.findall(r'^- ',report.split('## 1.')[0],re.M))<=8
    assert {f't{i:02}' for i in range(1,13)}==set(re.findall(r'<a id="(t\d+)"></a>',report))
    assert set(re.findall(r'\]\(#(t\d+)\)',report))==set(NAMES)
    sections=re.split(r'^## \d+\.',report,flags=re.M)[1:]
    for key,body in zip(NAMES,sections):
        assert re.search(r'^\|.*\|',body,re.M),key
        charts=re.findall(r'!\[.*?\]\((charts/[^)]+)\)',body)
        assert len(charts)==1 and Path(charts[0]).stem==key,(key,charts)
    for f in list(ROOT.glob('*.md'))+list(CODE.glob('*.md')):
        for dest in re.findall(r'\[[^\]]+\]\(([^()]+)\)',f.read_text()):
            if dest.startswith(('https://','#','http://')):
                continue
            p=(f.parent/unquote(dest.split('#')[0])).resolve()
            assert p.is_relative_to(ROOT) and p.is_file(),(f.name,dest)
    figures=[k for k in CHARTS.iterdir() if k.is_file()]
    assert len(figures)==12 and {x.stem for x in figures}==set(NAMES)
    for p in figures:
        if p.suffix=='.png':
            with Image.open(p) as img:
                assert img.width>=850 and img.height>=310
                img.verify()
        else:
            assert p.suffix=='.svg' and '<script' not in p.read_text().lower()
    assert len(re.findall(r'^## \d+\.',(ROOT/'confirm_candidates.md').read_text(),re.M))<=3


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--partial',action='store_true')
    parser.add_argument('--published-only',action='store_true')
    args=parser.parse_args()
    scope()
    receipts(not args.published_only)
    if not args.published_only:
        verify_markets()
        verify_orders()
        raw_turn_comparisons()
    verify_touches()
    check_ledgers()
    for name in NAMES:
        audit_splits(name)
    if not args.partial:
        more_ledgers()
        publication()
    print('Checks passed')
