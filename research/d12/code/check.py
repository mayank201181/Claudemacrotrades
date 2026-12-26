"""Offline audit of saved D12 events, counts, clocks, front-page statistics and links."""
import ast
import csv
from datetime import date
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

import numpy as np
import pandas as pd
from PIL import Image

R=Path(__file__).resolve().parents[1]
T=R/'tables'
HASH='a283db3283d3bbbcf9f9cbb7eca1a94162acf15d4072ed34babedc3d37d75f88'


def table(name):
    return pd.read_csv(T/(name+'.csv'))


def equal(a,b,atol=.00002):
    assert np.allclose(a,b,equal_nan=True,rtol=2e-6,atol=atol),(a,b)


def report():
    assert hashlib.sha256((R.parents[1]/'astra_tasks/D12_daily_2026-12-26.md').read_bytes()).hexdigest()==HASH
    note=(R/'stands_out.md').read_text()
    head,*topics=re.split(r'^## [1-8]\. ',note,flags=re.M)
    assert len(topics)==8 and head.count('\n- **')==8 and '## Sources wanted' in note
    for i,body in enumerate(topics,1):
        assert body.count(f'](charts/t{i}.png)')==1 and '\n|---' in body
        assert f'tables/t{i}_nearest.csv' in body
    files=sorted((R/'charts').glob('*.png'))
    assert len(files)==8
    for p in files:
        with Image.open(p) as im:
            assert im.width>=1400 and im.height>=800
            im.verify()
    dig=json.loads((R/'codex_research.json').read_text())
    assert len(dig)==8 and len({d['topic'] for d in dig})==8
    assert [d['n'] for d in dig]==[6,19,19,16,7,11,9,21]
    for d in dig:
        assert set(d)==set('topic headline n base_rate caveat assets as_of why_rejected'.split())
        assert d['assets'] and isinstance(d['assets'],list) and type(d['n'])==int
        assert all(isinstance(d[k],str) and (d[k] or k=='why_rejected')
                   for k in d.keys()-{'assets','n'})
        assert date.fromisoformat(d['as_of']) in [date(2026,12,24),date(2026,12,25)]
    matrix=(R/'completeness.md').read_text()
    rows=[s for s in matrix.splitlines() if re.search(r'\| (done|partial|not done) \|',s)]
    assert all(len(r.split('|'))==5 and r.split('|')[3].strip() for r in rows)
    assert all(sum(r.startswith(f'| {i} ·') for r in rows)>=10 for i in range(1,9))
    assert len(re.findall(r'^## \d+\.',(R/'confirm_candidates.md').read_text(),flags=re.M))==3
    links=0
    for p in [*R.glob('*.md'),*T.glob('*.md'),*R.joinpath('code').glob('*.md')]:
        body=p.read_text()
        for ref in re.findall(r'\]\(([^)]+)\)',body):
            url=urlsplit(ref)
            if url.scheme:
                assert url.scheme=='https' and url.hostname and not url.username
                continue
            f=(p.parent/url.path).resolve()
            assert f.is_relative_to(R) and f.is_file(),(p,ref)
            links+=1
        # A missed delimiter would make GitHub silently truncate table cells.
        pipes=None
        for line in body.splitlines():
            if not line.startswith('|'):
                pipes=None
                continue
            count=line.replace('\\|','').count('|')
            assert pipes in (None,count),(p,line)
            pipes=count
    for p in (R/'code').glob('*.py'):
        ast.parse(p.read_text(),filename=p.name)
    for p in [*T.glob('*.csv'),*R.joinpath('code').glob('*.csv')]:
        with p.open() as f:
            data=csv.reader(f)
            header=next(data)
            assert len(set(header))==len(header),p
            for j,row in enumerate(data,2):
                assert len(row)==len(header),(p,j)
    print('8 topics and charts, 8 digest records, 3 frozen rules,',len(rows),'coverage rows,',links,'local links')


def inputs():
    marks=table('market_checks').set_index('series')
    assert len(marks)==37 and marks.index.is_unique
    for s in ['22','23','24']:
        assert pd.to_numeric(marks['2026-12-'+s]).notna().all()
    assert marks.loc['JGB 30Y','2026-12-25']=='unknown'
    assert marks.loc['USDTHB','2026-12-25']=='frozen'
    assert marks.loc['USDCNH','2026-12-25']=='unavailable'
    assert marks.loc['CSI300','through']=='2026-12-25'
    pools=[T/f't{i}_sources.csv' for i in (2,4,6,7)]
    pools.extend([R/f'code/t{i}_sources.csv' for i in (1,3,5)])
    pools.append(T/'market_sources.csv')
    authors={'api.github.com','raw.githubusercontent.com','github.com','www.bis.org','www.mof.go.jp',
             'www.federalreserve.gov','home.treasury.gov','query1.finance.yahoo.com',
             'www.cftc.gov','data-api.ecb.europa.eu'}
    urls=set()
    for p in pools:
        x=pd.read_csv(p)
        assert x.sha256.str.fullmatch('[a-f0-9]{64}').all(),p
        assert pd.to_datetime(x.fetched_utc,utc=True,format='mixed').notna().all()
        for url in x.url:
            r=urlsplit(url)
            assert r.hostname in authors and r.scheme=='https' and not r.username,r.hostname
            urls.add(url)
    print(len(urls),'unique public input URLs with retrieval timestamps and SHA-256, plus dated Fed pages')


def sessions():
    x=table('t1_reactions').query("group!='Target'")
    assert len(x)==24 and x[['D0','D+1','D+2']].notna().all().all()
    for r in table('t1_summary').itertuples():
        q=x[x.asset==r.asset]
        z=(q if r.group=='All' else q[q.group==r.group])[r.horizon]
        equal([z.count(),z.gt(0).sum(),z.median()],[r.n,r.up_n,r.median])
    y=x.loc[x.asset=='CGB10','D+2']
    assert (y>0).sum()==5 and round(y.median(),2)==.56
    assert table('t1_lows').within_60.sum()==12
    assert table('t2_calendar').date_evidence.str.startswith('Cabinet').sum()==9
    y=table('t2_events').query("family=='December' and asset=='30Y'")
    assert y.pre_to_D2.count()==18 and y.YE_to_D2.count()==1
    assert y.YE_to_Jan15.gt(0).sum()==14 and y.YE_to_Jan15.median()==1.8
    all_t=table('t2_summary').query("family=='December' and asset=='30Y' and split=='all' and horizon=='YE_to_Jan15'").iloc[0]
    equal([all_t.base_n,all_t.base_up_pct,all_t.base_median_bp],[21,1500/21,1.8])
    fy=table('t2_fy27').set_index('category')
    equal(fy.loc[['Calendar base','Total'],'FY27_initial'],[168.5,189.027])
    q=table('t4_events')
    assert q.current.sum()==1 and q.loc[q.current,'weekdays'].item()==1
    q=q[q.eligible]
    assert len(q)==65 and q.late_dec.sum()==16
    for w,n,j in [(q,51,27),(q[q.late_dec],12,6)]:
        match=np.sign(w.FXI)*w.gap>0
        assert match.sum()==n and (match&(np.sign(w.FXI)*(w.D0-w.gap)>=0)).sum()==j
    c=table('t5_windows').query('january<=2026')
    assert len(c)==25 and c.flow_cr.count()==21 and (c.flow_cr<0).sum()==6
    for a in ['Nifty','USDINR']:
        for n in (5,10,20):
            equal(100*(c[f'{a}_S{n}']/c[a+'_pre']-1),c[f'{a}_S{n}_pct'])
    loss=c[c.brent_pct<=-5].Nifty_S5_pct
    assert len(loss)==7 and (loss<0).all() and round(loss.median(),2)==-1.31
    assert c.Nifty_S5_pct.lt(0).sum()==12
    jan=table('t6_windows')
    assert len(jan)==2*7*19 and not jan.duplicated(['index','year','asset']).any()
    for a,b,k in [('prior_px','dec_px','prior_year_pct'),('dec_px','pre_px','lead_pct'),
                  ('pre_px','end_px','roll_pct')]:
        equal(100*(jan[b]/jan[a]-1),jan[k],atol=.0002)
    for i,med,base in [('GSCI',-.94,-.35),('BCOM',1.99,1)]:
        w=jan[(jan['index']==i)&jan.asset.eq('WTI')]
        q=w[w.prior_year_pct>0].roll_pct
        assert len(q)==11 and round(q.median(),2)==med and round(w.roll_pct.median(),2)==base
    print('China, Japan, Hong Kong, India and commodity counts and paths verified')


def releases():
    th=table('t3_events')
    ism=table('t7_calendar')
    assert len(th)==132 and len(ism)==240
    for frame,errors in [(th,th.actual_bn-th.consensus_bn),(ism,ism.actual-ism.forecast)]:
        sd=errors.shift().expanding(min_periods=2).std()
        equal(errors/sd,frame.z)
        assert frame.z.iloc[:2].isna().all()
    for r in table('t3_summary').itertuples():
        v=(th if r.group=='All' else th[th.group==r.group])[r.horizon].dropna()
        equal([v.size,v.gt(0).sum(),v.median(),v.abs().median()],[r.n,r.up,r.median_pct,r.median_abs_pct])
    assert th.spot_1h.count()==131 and th.spot_d1.count()==130 and round(th.z.iloc[-1],2)==-2.20
    rec=table('t3_records')
    assert len(rec)==10 and rec.narrowed.count()==9 and rec.narrowed.sum()==8
    ix=table('t7_reactions')
    assert len(ix)==960 and ix.early_Jan.sum()==80
    for r in table('t7_groups').itertuples():
        sample=ix[ix.asset.eq(r.asset)]
        if r.scope!='All months':
            sample=sample[sample.early_Jan]
        v=(sample if r.group=='All' else sample[sample.group.eq(r.group)])[r.horizon].dropna()
        equal([len(v),v.gt(0).sum(),v.lt(0).sum(),v.median(),v.abs().median()],
              [r.n,r.up,r.down,r.median,r.med_abs])
    assert table('t7_schedule').query('selected').date_ny.item().startswith('2027-01-05 10:00')
    ff=ix.query("asset=='10y' and group=='Miss'").pre10_to_11.dropna()
    assert len(ff)==9 and ff.lt(0).all() and round(ff.median(),2)==-3.30
    fc=pd.read_csv(R/'code/t8_calendar.csv')
    assert len(fc)==185 and fc[fc.scheduled_only].release.item()=='2026-12-30'
    minutes=table('t8_releases')
    assert len(minutes)==736 and minutes.pre_date.notna().all()
    assert minutes.loc[minutes.pre14_to_D0.isna(),'pre14_to_D1'].isna().all()
    assert ix.loc[ix.pre10_to_D0.isna(),'pre10_to_D1'].isna().all()
    assert th.loc[th.net_d0.isna(),'net_d1'].isna().all()
    assert th.loc[th.net_day_d0.isna(),'net_day_d1'].isna().all()
    m=table('t8_groups').query("asset=='10y' and group=='hiking' and window=='pre14_to_D1'").iloc[0]
    assert m.ordinary_n==1792 and round(m.ordinary_n*m.ordinary_up_pct/100)==899
    assert '899/1,792' in (R/'stands_out.md').read_text()
    for r in table('t8_groups').itertuples():
        panel=minutes[minutes.asset==r.asset]
        keep={'all minutes':panel.index.notna(),'hiking':panel.hiking,'other regime':~panel.hiking,
              '26 Dec–8 Jan':panel.turn,'outside turn':~panel.turn,'dissent':panel.dissent,'unanimous':~panel.dissent}
        v=panel.loc[keep[r.group],r.window].dropna()
        equal([v.size,100*(v>0).mean(),v.median(),v.abs().median()],[r.n,r.up_pct,r.median,r.med_abs])
    u=minutes.query("asset=='10y' and turn")
    assert len(u)==21 and u.prior_close_to_D0.abs().median()==5 and u.prior_close_to_D0.median()==0
    assert u.release.str[5:7].eq('12').sum()==1
    print('Thai and ISM surprises and all three release studies reconciled against individual observations')


def states():
    sizes=[]
    for i in range(1,9):
        n=table(f't{i}_nearest')
        by={1:['asset'],2:['asset'],3:[],4:[],5:['asset'],6:['index','asset'],
            7:['scope','asset'],8:['asset']}[i]
        groups=n.groupby(by) if by else [(None,n)]
        for name,q in groups:
            assert len(q)==5 and q.distance.is_monotonic_increasing and q.blocks.ge(3).all(),(i,name)
        sizes.append(len(n))
        label='pre' if i in (1,6) else 'splits'
        s=table(f't{i}_{label}')
        assert {'w','m','ma50','ma200','rv','y2w','y2m'}<=set(s.feature)
        if i in (7,8):
            assert {'lev','levpct','levchg'}<=set(s.feature)
        assert (s.n<=s.base_n).all()
        assert s.loc[s.n.eq(0),'up_pct'].isna().all()
        assert s.loc[s.n.gt(0),'up_pct'].between(0,100).all()
    assert sizes==[20,15,5,5,10,70,40,20]
    print('State splits in all topics and',sum(sizes),'ranked matches verified')


if __name__=='__main__':
    report()
    inputs()
    sessions()
    releases()
    states()
