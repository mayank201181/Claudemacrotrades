"""Release, document and headline checks. No web calls or remote references required."""
from hashlib import sha256
from pathlib import Path
import csv
import gzip
import json
import re
import shutil
import struct
import subprocess

import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
TASK=ROOT.parents[1]/'astra_tasks/C27_euraud_turn_and_jgb_cuts_2026-12-26.md'
TASK_HASH='9e73174ffc820aaa71ea30173d34c0a2667d6a31380d9e3c1bb0900434c347d4'
FREEZE='c261fb518a434340943364112f7a8db927c7fe17'
JAPAN='9ff55b8fd4cda8994ace249c3c0dedebcaff1bb7'


def csvfile(stem,folder='tables'):
    return pd.read_csv(ROOT/folder/(stem+'.csv'))


def check_hashes():
    if TASK.exists():
        assert sha256(TASK.read_bytes()).hexdigest()==TASK_HASH
    frozen=(ROOT/'frozen.md').read_text()
    changes=(ROOT/'changes.md').read_text()
    assert TASK_HASH in frozen
    base,japan=frozen.split('## Japan pre-reaction code and source lock')
    parts=[(FREEZE,base),('02d1e8f89e421175852ad92facac3b3373bc09dc',changes.split('## 26 Dec 2026, 16:16')[0]),
           ('4075f7a8917856d52f015f03e7c74cb962f21fb3',
            '61ae8acdfea735d0db0ae25943f3f94c1390a5ddb63ed6a3d580fd6dc3d1b230  code/state_2025.py'),
           ('99f8f86481044111bc270d727228d44143bd1ec6',changes.split('## 26 Dec 2026, 16:33')[1].split('## 26 Dec 2026, 16:35')[0]),
           ('28c55980e353ed5d4f9d330713b1ee8950ffbda2',changes.split('## 26 Dec 2026, 16:35')[1]),
           (JAPAN,japan)]
    current,old={},0
    for rev,lines in parts:
        manifest=re.findall(r'^([0-9a-f]{64})  ([\w./-]+)$',lines,flags=re.M)
        assert manifest,rev
        history=shutil.which('git') and not subprocess.run(
            ['git','cat-file','-e',rev+'^{commit}'],cwd=ROOT,stderr=subprocess.DEVNULL).returncode
        for digest,filename in manifest:
            if history:
                data=subprocess.check_output(['git','show',rev+':research/c27/'+filename],cwd=ROOT)
                assert sha256(data).hexdigest()==digest,(rev,filename)
                old+=1
            current[filename]=digest
    for name,expected in current.items():
        assert sha256((ROOT/name).read_bytes()).hexdigest()==expected,name
    print('Checked',len(current),'final method and source hashes plus',old,'historical file versions')


def check_release():
    topics=json.loads((ROOT/'codex_research.json').read_text())
    keys=set('topic headline n base_rate caveat assets as_of grade why_rejected'.split())
    assert [x['n'] for x in topics]==[20,21,5,14,3]
    for x in topics:
        assert set(x)==keys and all(x.values())
        assert type(x['n']) is int and x['grade']=='C' and x['assets']
        assert x['as_of'] in ['2026-12-24','2026-12-26']
    assert len(set(x['topic'] for x in topics))==len(topics)
    lines=(ROOT/'verdict.md').read_text().splitlines()
    assert all(t.startswith('- ') and t.endswith('.') for t in lines[:5]) and lines[5]==''
    checks=[x.split(' | ')[1] for x in (ROOT/'completeness.md').read_text().splitlines()
            if x.startswith('| ') and 'Requested item' not in x]
    assert len(checks)>=35 and set(checks)=={'done','partial','not done'}
    charts=list((ROOT/'charts').glob('*'))
    assert {p.name for p in charts}=={'euraud.png','jgb.png'}
    for p in charts:
        b=p.read_bytes()
        assert b[:8]==b'\x89PNG\r\n\x1a\n'
        w,h=struct.unpack('>II',b[16:24])
        assert w>1400 and h>900
    links=0
    for doc in ROOT.glob('*.md'):
        for url in re.findall(r'\]\(([^)]+)\)',doc.read_text()):
            if url.startswith(('https://','http://')):
                continue
            path,_,anchor=url.partition('#')
            if path.startswith('../../astra_tasks/') and not TASK.exists():
                continue
            target=(ROOT/path).resolve()
            assert target.exists(),(doc.name,url)
            if anchor:
                heads=re.findall(r'^#{1,5} (.+)$',target.read_text(),flags=re.M)
                assert anchor in [re.sub(r'[^\w\- ]','',s.lower()).replace(' ','-') for s in heads],url
            links+=1
    files=0
    for folder in ['tables','inputs']:
        for path in (ROOT/folder).glob('*.csv*'):
            with (gzip.open if path.suffix=='.gz' else open)(path,'rt',encoding='utf-8-sig',newline='') as f:
                r=csv.reader(f)
                header=next(r)
                assert len(set(header))==len(header) and all(header),path
                n=0
                for n,row in enumerate(r,start=1):
                    assert len(row)==len(header),(path.name,n)
                    assert not set(row).intersection({'inf','-inf','NaN'}),(path.name,n)
                assert n>0,path.name
                files+=1
    print('Checked',len(topics),'JSON records,',len(checks),'task rows,',links,'local links, two PNGs and',files,'CSV files')


def check_headlines():
    x=csvfile('fx_turns')
    e=x[x.pair=='EURAUD']
    for sample,n,h,med in [('fresh',20,11,-.20727442),('spent',21,16,-.84091435)]:
        a=e[e['sample']==sample].ret_pct
        assert len(a)==n and a.lt(0).sum()==h and abs(a.median()-med)<1e-7
    b=csvfile('fx_placebo').iloc[0]
    np.testing.assert_allclose([b.p_best_count,b.p_max,b.q_45],[.5568888622,.472050559,.5782384352])
    a=csvfile('state_nearest').query("design=='primary' and comparison=='pooled' and rank<=5")
    assert a.year.tolist()==[1994,2007,1996,2025,2019] and a.down.sum()==1
    a=csvfile('jp_coverage','inputs')
    assert len(a)==85 and a.status.eq('dated schedule').sum()==53
    docs=csvfile('jp_documents','inputs')
    assert docs.source_id.nunique()==len(docs)==150 and docs.url.nunique()==100
    ev=csvfile('jp_events','inputs')
    assert ev.date.nunique()==len(ev)==103
    assert ev.kind.value_counts().to_dict()=={'schedule':54,'operation':27,'midquarter':19,'policy':3}
    x=csvfile('jgb_windows')
    small=x[x.near_200bn & x.window.eq('D1')].sort_values('date')
    assert small.date.tolist()==['2026-03-31','2026-06-16','2026-09-30']
    assert small.timing.tolist()==['unknown','at_close','after_close']
    keys=['5y_bp','10y_bp','20y_bp','30y_bp','10s30s_bp']
    np.testing.assert_allclose(small[keys].median(),[-4.8,-4.2,-3,-3.8,-1.1])
    np.testing.assert_allclose(small.iloc[-1][keys].to_numpy(float),[.8,3.5,3.3,2.4,-1.1])
    assert small.usdjpy_pct.gt(0).sum()==3 and small.h10_pct.gt(0).sum()==1
    big=x[x.monthly_peer & x.delta_tn.eq(-.4) & x.window.eq('D1')]
    assert len(big)==6 and big.usdjpy_pct.lt(0).all() and big['10s30s_bp'].gt(0).all()
    current=x[x.date.eq('2026-12-25')]
    assert len(current)==3 and current[keys+['future_points','usdjpy_pct','h10_pct']].isna().all().all()
    q=csvfile('jgb_quarter_ends')
    d=q[q.window.eq('D1')&q.no_cut]
    assert len(d)==35
    np.testing.assert_allclose(d[keys].median(),[.5,.5,.6,.8,.2])
    b=csvfile('jp_maturities','inputs').iloc[-1]
    assert b.incl_linker_bn==2100 and b.nominal_total_bn==2070
    assert b.change_gt1_le3+b.change_gt3_le5+b.change_gt5_le10==-180
    assert b.change_gt10_le25==-20 and b.change_gt25==0
    yearly=csvfile('euraud_years')
    assert len(yearly)==41 and yearly.joint_resid_log_pct.notna().sum()==35
    src=e[e['sample'].isin(['fresh','spent'])].sort_values('year')
    np.testing.assert_allclose(yearly.ret_pct,src.ret_pct)
    reading=csvfile('jgb_notices')
    assert reading.row_type.value_counts().to_dict()=={'observation':103,'missing notice':32,'median':4}
    assert reading[reading.row_type=='missing notice'].filter(regex=r'^D[01]_').isna().all().all()
    obs=reading[reading.row_type=='observation'].set_index('event_id')
    for window in ('D0','D1'):
        linked=x[x.window==window].set_index('event_id').loc[obs.index]
        for field in keys+['usdjpy_pct','h10_pct','future_points']:
            np.testing.assert_allclose(obs[window+'_'+field],linked[field],equal_nan=True)
    print('Verified reading views, headline values and censoring of all current-event outcomes')


if __name__=='__main__':
    check_hashes()
    check_release()
    check_headlines()
