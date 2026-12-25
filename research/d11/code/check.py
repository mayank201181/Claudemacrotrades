"""Offline verification. Recompute split denominators and audit the published decision clocks."""
from __future__ import annotations

import argparse
from collections import defaultdict
from functools import lru_cache
from hashlib import sha256, file_digest
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote, urlsplit

import numpy as np
import pandas as pd
from PIL import Image

from sources import BASE, CHARTS, CODE, END, OUTPUT, ROOT, WORK, verify, HOSTS, read_git

FIELDS = {'topic','headline','n','base_rate','caveat','assets','as_of','why_rejected'}
NAMES = [f't{j:02}' for j in range(1,10)]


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
        assert set(pd.date_range('2026-12-22',END)) <= set(x.index),k
        assert sha256((OUTPUT/f'{k}.csv').read_bytes()).hexdigest() == row.sha256
        same(x.iloc[-1],row.last)
        receipt=pd.read_csv(CODE/'market_coverage.csv', index_col='asset').loc[k]
        for day in pd.date_range('2026-12-22', END):
            same(x.at[day], receipt[str(day.date())])
    same([price(k).at[END] for k in ['HO','Brent','WTI','CNYfix']], [3.16,90.80,80.93,6.7040])
    assert price('CNYfix').at[END] < price('CNYfix').iloc[-2]
    assert price('USDCNH').pct_change(fill_method=None).iloc[-1] <= -.0035
    assert sha256((OUTPUT/'positions.csv').read_bytes()).hexdigest()==(CODE/'positions.sha256').read_text().split()[0]
    pos = pd.read_csv(OUTPUT/'positions.csv',parse_dates=['released','report'])
    assert pos.released.max() == pd.Timestamp('2026-12-23') and pos.report.lt(pos.released).all()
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
    assert f.exists(), key
    s = pd.read_csv(f,dtype={"outcome":str})
    assert 'bucket' in s
    e = pd.read_csv(CODE/(key+'_events.csv'))
    near = pd.read_csv(CODE/(key+'_nearest.csv'))
    refs = pd.read_csv(CODE/(key+'_targets.csv'))
    assert refs['sample'].is_unique
    assert s.n.ge(0).all() and s.base_n.ge(0).all()
    assert (s.up+s.down+s.flat).eq(s.n).all()
    assert (s.base_up+s.base_down+s.base_flat).eq(s.base_n).all()
    assert s.loc[s.n.gt(0),'median'].notna().all()
    assert s.loc[s.base_n.gt(0),'base_median'].notna().all()
    assert refs.window.notna().all() and set(s['sample'])==set(refs['sample'])
    assert s.peer_n.between(0,s.base_n).all()
    assert s.peer_n.eq(s.peer_up+s.peer_down+s.peer_flat).all()
    assert s.peer_n.gt(0).eq(s.peer_median.notna()).all()
    if key!='t08':
        assert s.n.le(s.peer_n).all()
    for stat in ['n','up','down','flat']:
        number='peer_'+stat
        complete=s[s.bucket.isin(['>','<='])].groupby(['sample','outcome','feature'])[number].sum()
        all_dates=s.groupby(['sample','outcome','feature'])['base_'+stat].first()
        assert complete.le(all_dates).all()
    for frame in [e,near,refs]:
        for field in ['pre','event','report','released','ydate','w_start','m_start','end','end_1','end_2','end_5','end_20','next_close']:
            if field not in frame:
                continue
            d = dated(frame[field])
            assert d.dropna().le(END).all(),(key,field)
            if field in ['report','released','ydate','w_start','m_start']:
                assert (d.isna() | d.le(dated(frame.pre))).all(), (key,field)
        if 'event' in frame:
            assert (frame.event.isna() | frame.pre.isna() | dated(frame.pre).le(dated(frame.event))).all(),key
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
        expected = ['D0','Next'] if key=='t09' else list(block.outcome.unique())
        assert len(nearest)==5 and nearest[expected].notna().all().all()
        audit_neighbours(rows,ref,expected,nearest)
        if key=='t09':
            same(rows.set_index('pre').loc[nearest.pre,'H'],nearest.H)
    print(f'{key} • {len(e)} event/asset rows, {len(s)} split cells, {len(near)} neighbours')


def scope():
    verify()
    for cmd in [['git','diff','--name-only',BASE,'--'],['git','ls-files','--others','--exclude-standard']]:
        entries=subprocess.check_output(cmd,cwd=ROOT.parents[1],text=True).splitlines()
        assert all(k.startswith('research/d11/') and '/.work/' not in k for k in entries),entries[:3]


def publication():
    items=json.loads((ROOT/'codex_research.json').read_text())
    assert isinstance(items,list) and len(items)==9 and len({i['topic'] for i in items})==9
    for i in items:
        assert set(i)==FIELDS and isinstance(i['n'],int) and i['n']>=0
        assert all(isinstance(i[k],str) and i[k].strip() for k in ('headline','topic','caveat','base_rate'))
        assert isinstance(i['why_rejected'],str) and isinstance(i['assets'],list) and i['assets']
        assert i['as_of']=='2026-12-24'
    report=(ROOT/'stands_out.md').read_text()
    assert [int(n) for n in re.findall(r'^## (\d+)\.',report,re.M)]==list(range(1,10))
    assert 1<=len(re.findall(r'^- ',report.split('## 1.')[0],re.M))<=8
    assert {f't{i:02}' for i in range(1,10)}==set(re.findall(r'<a id="(t\d+)"></a>',report))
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
    assert len(figures)==9 and {x.stem for x in figures}==set(NAMES)
    for p in figures:
        if p.suffix=='.png':
            with Image.open(p) as img:
                assert img.width>=850 and img.height>=310
                img.verify()
        else:
            assert p.suffix=='.svg' and '<script' not in p.read_text().lower()
    assert len(re.findall(r'^## \d+\.',(ROOT/'confirm_candidates.md').read_text(),re.M))<=3


def first_response(raw):
    """Link each final action independently, then recover all 120 observed paths."""
    us=pd.read_csv(CODE/'t01_pairs.csv',parse_dates=['final','known','event','cut'])
    cn=pd.read_csv(CODE/'t01_china.csv',parse_dates=['event'])
    paths=pd.read_csv(CODE/'t01_actions.csv',parse_dates=['pre','event','end_D0','end_+1','end_+2'])
    for r in us.itertuples():
        assert r.cut==r.final+pd.Timedelta(days=90)
        future=cn[cn.event.between(r.final,r.cut,inclusive='right')]
        assert (future.empty and pd.isna(r.event)) or r.event==future.event.min()
        assert r.completed==(r.cut<=END)
        assert (r.group=='Flag')==(pd.notna(r.known) and (r.final-r.known).days>=7)
    assert len(us)==114 and us.completed.sum()==110 and us.event.notna().sum()==53
    assert us.loc[us.completed & us.group.eq('Flag'),'event'].notna().sum()==10
    assert us.loc[us.group.eq('Flag'),'completed'].sum()==20
    same(us.lag,(us.event-us.final).dt.days)
    assert us.lag.median()==29 and us[us.group.eq('Flag')].lag.median()==34
    assert len(paths)==len(cn)*5 and not paths.duplicated(['event','asset']).any()
    for a,frame in paths.groupby('asset'):
        assert frame.pre.le(frame.event).all() and frame.event.le(frame.end_D0).all()
        assert frame.end_D0.lt(frame['end_+1']).all() and frame['end_+1'].lt(frame['end_+2']).all()
        if not raw:
            continue
        x=price(a)
        i=x.index.get_indexer(frame.pre)
        assert (i>=0).all()
        for n,label in enumerate(['D0','+1','+2'],1):
            assert x.index[i+n].equals(pd.DatetimeIndex(frame['end_'+label]))
            same(100*(x.values[i+n]/x.values[i]-1),frame[label])
    hits=us.event.dropna().unique()
    movements=paths[paths.asset.eq('USDCNH') & paths.event.isin(hits)]
    assert len(movements)==len(hits) and (movements['+2']>0).sum()==4


def pmi():
    """Recreate the consensus scale and compare results to each UTC endpoint."""
    s=pd.read_csv(CODE/'t09_surprises.csv',parse_dates=['event'])
    w=pd.read_csv(CODE/'t09_windows.csv',parse_dates=['event','pre','d0_date','next_date'])
    same(s.actual-s.survey,s.surprise)
    assert s.in_scan.sum()==180 and len(w)==900
    assert s.loc[s.ff_survey.ne(s.survey),'event'].tolist()==[pd.Timestamp('2021-04-30')]
    assert s.loc[s.event.eq('2021-04-30'),'survey'].iat[0]==51.8
    for r in s[s.in_scan].itertuples():
        past=s[s.event.between(r.event-pd.DateOffset(years=3),r.event,inclusive='left')].surprise
        assert len(past)==r.prior_n and len(past)>=12
        same(r.sd,past.std())
        same(r.z,r.surprise/past.std())
        assert r.group==('Beat' if r.z>=1 else 'Miss' if r.z<=-1 else 'Ordinary')
    assert w.pre.lt(w.event).all() and w.H.notna().sum()==421
    first_day=pd.to_datetime(w.end_utc,utc=True).dt.tz_convert('Asia/Singapore').dt.tz_localize(None).dt.normalize()
    assert (first_day-w.event).dt.days.dropna().between(0,2).all()
    same(w.H,100*(w['first']/w.anchor-1))
    same(w.D0,100*(w.close/w.anchor-1))
    same(w.Next,100*(w.following/w.close-1))
    for field in ['d0_date','next_date']:
        assert (w[field].dropna()-w.loc[w[field].notna(),'event']).dt.days.between(0,2).all()
    aud=w[(w.asset=='AUDUSD') & (w.group=='Beat')].H
    assert len(aud.dropna())==18 and (aud>0).sum()==14
    grid=pd.read_csv(CODE/'t09_calendar.csv')
    assert len(grid)==5 and pd.to_datetime(grid.release,utc=True).eq(pd.Timestamp('2026-12-31T01:30Z')).all()


def receipts(originals):
    """Existing source bodies only. Never download anything as part of verification."""
    traces=defaultdict(list)
    files=defaultdict(list)
    if originals:
        for path in WORK.rglob('*'):
            if not path.is_file() or 'lib' in path.relative_to(WORK).parts:
                continue
            files[path.name].append(path)
            if path.suffix not in {'.receipt','.meta'}:
                continue
            try:
                info=json.loads(path.read_text())
                traces[(info['url'],info['sha256'])].append(path.with_suffix(''))
            except (KeyError,UnicodeDecodeError,json.JSONDecodeError):
                continue
    @lru_cache(maxsize=None)
    def digest(p):
        with p.open('rb') as f:
            return file_digest(f,'sha256').hexdigest()
    total=0
    for path in sorted(CODE.glob('*_sources.csv')):
        sheet=pd.read_csv(path)
        assert sheet['file' if 'file' in sheet else 'key'].is_unique
        assert sheet.sha256.str.fullmatch('[a-f0-9]{64}').all()
        time='fetched_utc' if 'fetched_utc' in sheet else 'retrieved_utc'
        assert pd.to_datetime(sheet[time],utc=True,format='mixed').notna().all()
        for row in sheet.itertuples():
            total+=1
            if row.url.startswith('git:'):
                _,oid,ref=row.url.split(':')
                assert re.fullmatch('[0-9a-f]{40}',oid) and ref.startswith('research/')
                if originals:
                    assert sha256(read_git(oid,ref)).hexdigest()==row.sha256
                continue
            u=urlsplit(row.url)
            assert u.scheme=='https' and u.hostname in HOSTS|{'github.com','codeload.github.com'}
            assert not u.username and not u.password
            if not originals:
                continue
            if 'github.com/mayank201181/Claudemacrotrades/blob/' in row.url:
                oid,ref=u.path.split('/blob/')[1].split('/',1)
                assert sha256(read_git(oid,ref)).hexdigest()==row.sha256
                continue
            candidates=traces[(row.url,row.sha256)]+files[getattr(row,'file','')]+files[Path(u.path).name]
            assert any(p.is_file() and digest(p)==row.sha256 for p in set(candidates)),(path.name,row.url)
    print(f'{total:,} receipt rows • '+('local payload hashes verified' if originals else 'URLs, dates and SHA format checked'))


def claims():
    s=pd.read_csv(CODE/'t05_surprises.csv',parse_dates=['event','next_release'])
    same(s.actual-s.survey,s.surprise)
    assert s.event.is_unique and s.event.is_monotonic_increasing
    assert s.z.notna().sum()==1024
    indexed=s.set_index('event').surprise
    for r in s[s.z.notna()].itertuples():
        past=indexed[(indexed.index<r.event)&(indexed.index>=r.event-pd.DateOffset(years=3))].dropna()
        assert len(past)==r.prior_n and len(past)>=12
        same(r.sd,past.std())
        same(r.z,r.surprise/past.std())
        assert r.group==('Strong' if r.z<=-1 else 'Weak' if r.z>=1 else 'Ordinary')
    days=(s.event.shift(-1)-s.event).dt.days
    same(s.next_surprise,s.surprise.shift(-1).where(days.between(6,8)))
    d=s[s.group.eq('Strong')]
    assert len(d)==105 and d.next_surprise.count()==104 and (d.next_surprise>0).sum()==44
    w=pd.read_csv(CODE/'t05_windows.csv',parse_dates=['event','pre','next_close'])
    assert w.pre.lt(w.event).all() and w.H.notna().sum()==60
    assert (w.next_close.isna() | (w.next_close-w.event).dt.days.between(1,2)).all()
    for a,x in w.groupby('asset'):
        assert len(x)==1024 and x.event.is_unique
        for first,last,label in [('anchor','first','H'),('anchor','finish','D0'),('daily_close','following','Next')]:
            diff=x[last]-x[first] if a.startswith('US') else x[last]/x[first]-1
            same(100*diff,x[label])
    j=w[(w.asset=='US10Y') & (w.group=='Strong') & w.holiday.str.startswith('After Christmas', na=False)]
    assert len(j)==5 and j.D0.gt(0).sum()==4 and j.D0.median()==4


def france():
    w=pd.read_csv(CODE/'t06_windows.csv')
    j=pd.read_csv(CODE/'t06_january.csv')
    a=pd.read_csv(CODE/'t06_programmes.csv',index_col='year')
    assert len(j)==22 and len(w)==263 and j.year.to_list()==list(range(2005,2027))
    assert a.index.is_unique and a.loc[2006:,'source'].notna().all()
    same(a.amount_eur_bn.diff(),a.change_eur_bn)
    for d,labels in [(w,['to15','toEOM']),(j,['Jan15','Jan31'])]:
        for name in ['OAT−Bund 10y_', 'EURUSD_', 'EURCHF_']:
            begin=d[name+'entry_level']
            assert dated(d[name+'entry']).lt(dated(d.event)).all()
            for when,label in zip(['mid','end'],labels):
                val=d[name+when+'_level']
                delta=val-begin if name.startswith('OAT') else 100*(val/begin-1)
                same(delta,d[name+label])
                cutoff=dated(d.event)+(pd.DateOffset(days=14) if when=='mid' else pd.offsets.MonthEnd(0))
                assert dated(d[name+when]).le(cutoff).all()
    s=j.loc[(j.plan=='Higher') & (j.q4=='Wider'),'OAT−Bund 10y_Jan15']
    assert len(s)==5 and (s>0).sum()==1
    same(s.median(),-1.8)
    assert pd.read_csv(CODE/'t06_closes.csv').spread_pb.isna().tolist()==[False,False,True]


def oil():
    p=pd.read_csv(CODE/'t07_screen.csv',parse_dates=['event','pre'])
    m=pd.read_csv(CODE/'t07_summary.csv')
    q=p[p.eligible & p.group.notna()]
    assert q.pre.lt(q.event).all() and q.roll_0.eq('–').all()
    assert q.event.max()==END and q.iloc[-1].group=='Diesel led'
    for group in ['Diesel led','Both fell','Crude only']:
        z=q[q.group==group]
        ok={'Diesel led':(z.ho_move<=-3.5)&(z.brent_move>z.ho_move/2),
            'Both fell':(z.ho_move<=-3.5)&(z.brent_move<=z.ho_move/2),
            'Crude only':(z.ho_move>=0)&(z.brent_move<=-3.5)}
        assert len(z)>0 and ok[group].all()
        for r in m[m.group==group].itertuples():
            group_rows=z if r.curve=='All' else z[z.curve==r.curve]
            series=group_rows[f'{r.asset}_{r.horizon}'].dropna()
            assert len(series)==r.n and (series<0).sum()==r.down
            if len(series):
                same(series.median(),r.median)
    turn=pd.read_csv(CODE/'t07_turn.csv',parse_dates=['start','dec31','end'])
    assert turn.start.le(turn.dec31).all() and turn.dec31.lt(turn.end).all()
    assert turn.start.dt.year.eq(turn.dec31.dt.year).all() and turn.end.dt.year.eq(turn.dec31.dt.year+1).all()


def yen():
    x=pd.read_csv(CODE/'t08_sessions.csv',parse_dates=['date'])
    t=pd.read_csv(CODE/'t08_turns.csv',parse_dates=['pre','event','end'])
    r=pd.read_csv(CODE/'t08_rolling.csv',parse_dates=['event','end'])
    j=pd.read_csv(CODE/'t08_jumps.csv',parse_dates=['event','pre'])
    assert len(r)==7819 and r.event.is_unique and r.event.dt.year.eq(r.end.dt.year).all()
    assert len(t[(t.leg=='Full')&t.complete_turn])==31
    assert x.date.is_unique and x.date.max()==END
    same(x.Range,(x.high-x.low)/x.prior*100,1e-5)
    for row in t.itertuples():
        y=x[x.date.between(row.event,row.end)]
        assert row.observed==len(y)==row.n
        same([row.Down,row.Up,row.Range,row.Close],
             [y.Down.min(),y.Up.max(),y.Range.max(),100*(y.close.iat[-1]/y.prior.iat[0]-1)],1e-5)
    touches = [np.where(j.side.eq('Down'), j[k+'_reverse']>=j.prior_close,
                        j[k+'_reverse']<=j.prior_close) for k in ['D0','D1','D2']]
    assert j.retrace.eq(np.select(touches, ['D0','+1','+2'], default='no')).all()
    for group,n,hits in [('turn',15,2),('ordinary',569,164)]:
        g=j[j['sample']==group]
        assert len(g)==n and g.move.abs().ge(1.5).all()
        assert g.retrace.isin(['D0','+1','+2']).sum()==hits
        for k in ['D0','D1','D2']:
            split=dated(g[k+'_date']).dt.year.gt(g.pre.dt.year)
            same(100*((1+g.dec_return[split]/100)*(1+g['jan_'+k][split]/100)-1),g[k][split],1e-5)


def treasury():
    p=pd.read_csv(CODE/'t02_positions.csv',parse_dates=['holdings','event','public'])
    t=pd.read_csv(CODE/'t02_paths.csv',parse_dates=['holdings','event'])
    same(p.lf_long-p.lf_short,p.lf)
    same(p.am_long-p.am_short,p.am)
    same(100*p.am/p.oi,p.am_pct)
    same(100*p.lf/p.oi,p.lf_pct)
    assert p.holdings.is_unique and p.holdings.is_monotonic_increasing
    assert p.eligible.sum()==840 and len(t)==1680
    assert (p.holdings<p.public).all()
    assert p[p.eligible].event.is_monotonic_increasing and p[p.eligible].event.is_unique
    weeks=p.holdings.dt.to_period('W-SUN')
    for label,fund,manager in [('contracts','lf','am'),('scaled','lf_pct','am_pct')]:
        records=pd.Series(False,index=p.index)
        for i in p.index[weeks>=weeks[p.eligible].min()-12]:
            previous=weeks[(weeks<weeks[i]) & (p.holdings>p.holdings[i]-pd.DateOffset(years=3))]
            v=p.loc[previous.drop_duplicates(keep='last').index]
            low,high=v[fund].min(),v[manager].max()
            records[i]=p[fund][i]<min(low,0)
            if not p.eligible[i]:
                continue
            assert p.prior_n[i]==len(v) and (v.public<=p.event[i]).all()
            assert p[label+'_record'][i]==records[i]
            assert p[label+'_am_match'][i]==(p[manager][i]>max(0,high))
            first=records[i] and not records.loc[(p.index<i)&(weeks>=weeks[i]-12)].any()
            assert p[label+'_first'][i]==first
    for a,z in t.groupby('asset'):
        assert z.event.to_list()==p.event[p.eligible].to_list()
        for flag in ['scaled_first','contracts_first','contracts_am_match','scaled_am_match','turn']:
            assert z[flag].to_list()==p[flag][p.eligible].to_list()
        for h in ['5','10','20']:
            end=dated(z['end_'+h])
            turn=dated(z['turn_'+h])
            val=z['level_'+h]
            y=z['+'+h]
            same(y,100*(val/z.entry-1 if a=='ZN' else val-z.entry))
            cross=end.dt.year.gt(z.event.dt.year)&y.notna()
            assert turn.notna().eq(cross).all() and turn[cross].ge(z.event[cross]).all()
            u,v=z['to_Dec31_'+h],z['from_Dec31_'+h]
            same(y.where(cross),u+v+(u*v*.01 if a=='ZN' else 0))
    zn=t[t.asset.eq('ZN')]
    assert zn.scaled_first.sum()==8 and zn.contracts_first.sum()==10
    assert zn['+10'].count()==817 and zn['+10'].lt(0).sum()==416
    assert zn.loc[zn.scaled_first,'+10'].lt(0).sum()==7


def streaks(raw):
    s=pd.read_csv(CODE/'t03_paths.csv',parse_dates=['event','emini_released','emini_report'])
    legs=pd.read_csv(CODE/'t03_turns.csv',parse_dates=['event','dec31','end'])
    assert s.event.is_unique and s.VIX.lt(15).all() and s.signal.eq(s.run.eq(6)).all()
    assert s.position.eq('Short').eq(s.emini_net.lt(0)).all()
    assert s.emini_released.dropna().le(s.event[s.emini_released.notna()]).all()
    assert s.dec20.eq((s.event.dt.month==12)&(s.event.dt.day>=20)).all()
    assert len(s)==2963 and s.signal.sum()==42 and s.dec20.sum()==105
    assert not s.loc[s.signal,'dec20'].any()
    short=s[s.signal & s.position.eq('Short')]
    assert len(short)==21 and short.SPX_10.gt(0).sum()==19
    assert len(legs)==214
    if raw:
        sp=price('SPX')
        rises=sp.diff().gt(0)
        same(rises.groupby((~rises).cumsum()).cumsum().loc[s.event],s.run)
        same(price('VIX').loc[s.event],s.VIX)
        same(sp.loc[s.event],s.SPX)
    for h,u in legs.groupby('horizon'):
        v=s.set_index('event')
        ends=dated(v['end_'+str(h)])
        assert ends[ends.dt.year>v.index.year].index.tolist()==u.event.tolist()
        assert u.sessions_to_turn.add(u.sessions_after).eq(h).all()
        assert u.event.le(u.dec31).all() and u.dec31.lt(u.end).all()
        for a in ['SPX','VIX']:
            first,second=u[a+'_to_turn'].fillna(0),u[a+'_from_turn']
            same(v.loc[u.event,a+'_'+str(h)],first+second+(first*second*.01 if a=='SPX' else 0))


def yuan():
    p=pd.read_csv(CODE/'t04_paths.csv',parse_dates=['event','prev','last_fix_date'])
    s=pd.read_csv(CODE/'t04_summary.csv')
    assert len(p)==9*241 and p.x.ge(.35).all() and p.prev.lt(p.event).all()
    assert not p.duplicated(['asset','event']).any()
    assert p.bucket.eq('Stronger').eq(p.fix.lt(p.last_fix)).all()
    assert p.bucket.eq('Weaker').eq(p.fix.gt(p.last_fix)).all()
    assert p.bucket.eq('No new fix').eq(p.fix.isna()).all()
    assert p.last_fix_date.dropna().lt(p.event[p.last_fix_date.notna()]).all()
    same(100*(1-p.x_level/p.x_prior),p.x)
    for h,label in enumerate(['D0','+1','+2']):
        same(p[label]-p.dxy_loading*p['DXY'+str(h)],p['net'+str(h)])
    for row in s[~s.group.eq('All dates')].itertuples():
        v=p[p.asset==row.asset]
        if row.group!='All falls':
            v=v[v.bucket==row.group]
        x,y=('x',row.window) if row.mode=='Raw' else ('net_x',{'D0':'net0','+1':'net1','+2':'net2'}[row.window])
        xy=v[[x,y]].dropna()
        assert len(xy)==row.n and xy[y].gt(0).sum()==row.hits
        if len(xy)>1:
            same(np.polyfit(xy[x],xy[y],1)[0],row.beta)
    group=p[p.asset.eq('USDSGD') & p.bucket.eq('Stronger')]
    hits=group[group.net2.gt(0)]
    assert group.net2.count()==103 and len(hits)==83 and hits.net0.gt(0).sum()==65


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--published-only',action='store_true',help='Read only published tables and git objects.')
    parser.add_argument('--originals',action='store_true',help='Rehash all local source receipts, requires original cache.')
    args=parser.parse_args()
    scope()
    publication()
    if not args.published_only:
        verify_markets()
    receipts(args.originals)
    first_response(not args.published_only)
    treasury()
    streaks(not args.published_only)
    yuan()
    claims()
    france()
    oil()
    yen()
    pmi()
    for key in NAMES:
        audit_splits(key)
    print('D11 • task, scope, report, digest, sources, paths, splits and neighbours passed.')
