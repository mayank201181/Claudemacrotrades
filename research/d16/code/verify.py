"""Offline checks of the committed tables, dates, figures, references and scope."""
from pathlib import Path
from hashlib import sha256
import ast
import csv
import json
import re
from xml.etree import ElementTree
import subprocess

import numpy as np
import pandas as pd
from PIL import Image

D=Path(__file__).resolve().parents[1]
ROOT=D.parents[1]
BASE="9db1f4c47caffe9928053b5cda4a5f7975409471"
BRIEF="astra_tasks/D16_daily_2026-12-30.md"
HASH="aa3ee5268b680becc91008f80bca25c5eab89ec0cc0e6ef2d7187a5d618b3bdd"


def frame(name):
    return pd.read_csv(D/"details"/(name+".csv"),low_memory=False)


def priority():
    a=frame("t01_events")
    assert len(a)==203 and a.period.is_unique and a.private_forecast.isna().sum()==33
    i=a[a.eligibility=="pair"]
    assert len(i)==136 and i.lead_min.gt(0).all()
    assert (i.official_surprise*i.private_surprise>0).sum()==69 and i.private_surprise.gt(0).sum()==70
    dec=i[i.official_utc.str[:4].ne(i.private_utc.str[:4])]
    assert len(dec)==7 and (dec.official_surprise*dec.private_surprise>0).sum()==5
    b=frame("t02_events")
    assert len(b)==240 and b.date.is_unique and b.employment_poll.count()==113
    assert b.market_ok.sum()==238 and (b.discord & b.market_ok).sum()==87
    for k in ["headline","prices","employment"]:
        assert np.allclose(b[k],b[k+"_actual"]-b[k+"_poll"],equal_nan=True)
    p=frame("t02_reactions")
    assert p.groupby("asset").size().eq(238).all() and not p.duplicated(["asset","date"]).any()
    gold=p[p.asset=="Gold"]
    m=gold.loc[gold.cell=="beat_miss","m30"]
    assert ((m<0).sum(),m.count(),(gold.m30<0).sum(),gold.m30.count())==(20,24,60,113)
    ea=frame("t03_events")
    assert len(ea)==168 and ea.period.is_unique and ea.ec_gap.notna().sum()==160
    assert (ea.ea_gap*ea.ec_gap<0).sum()==7
    x=frame("t03_windows")
    for leg,want in [("m60",(1,3,8,39)),("close",(3,3,11,38))]:
        q=x[x.asset.isin(["FGBS","FGBL","EURUSD","ER"])].pivot(index="date",columns="asset",values=leg)
        q=q.loc[q.index.isin(ea[ea.ec_gap.notna()].date)].dropna()
        hit=(q.EURUSD<0)&(q.ER>0)&(q.FGBS>0)&(q.FGBL>0)
        focus=hit[hit.index.isin(ea[ea.packet=="+-"].date)]
        assert (focus.sum(),len(focus),hit.sum(),len(hit))==want
    tail=frame("t03_recent_ny")
    assert len(tail)==12 and tail.prior_overlap_n.eq(707).all() and tail.abs_p95_bp.max()<4.34
    assert frame("t03_nearest").groupby("sample").size().tolist()==[5]*4
    state=frame('t03_state')
    t=state[(state.date=='2026-12-30')&state.asset.isin(['ECB','EURUSD'])].set_index('asset')
    assert t.pos.eq(-80125).all() and t.pctile.lt(1).all() and t.at['EURUSD','rv']>1>t.at['ECB','rv']
    jobs=frame("t04_roster")
    assert len(jobs)==239 and jobs.date.is_unique and jobs.jobs_actual.iloc[-1]==-6
    for k in ["jobs","jobless","pay"]:
        assert np.allclose(jobs[k],jobs[k+"_actual"]-jobs[k+"_survey"])
    future=frame('t04_future')
    assert len(future)==12 and pd.to_datetime(future.release_utc,format='mixed',utc=True).eq(pd.Timestamp('2027-01-08T13:30Z')).all()
    assert sorted(future.loc[future.field=='payrolls_k','calendar_forecast'].dropna())==[25,67]
    neg=jobs[jobs.following_negative]
    assert (len(neg),neg.jobs.lt(0).sum(),neg.prior_revision_k.lt(0).sum(),neg.prior_revision_k.median())==(37,21,21,-5)
    r=frame("t04_paths")
    assert not r.duplicated(["asset","date"]).any() and r.pre.lt(r.date).all()
    t=r[(r.asset=="TU") & r.jobs.ne(0)]
    small=t[t.jobs.abs()<50]
    dual=small[(small.jobs*small.jobless>0)&(small.jobs*small.pay<0)]
    for subset,expected in [(dual,(12,13)),(small,(41,112)),(t,(75,231))]:
        v=subset.m60*subset.jobs
        assert (v.gt(0).sum(),v.count())==expected
    assert (dual.next*dual.jobs>0).sum()==7
    assert frame("t04_gold_clock").difference_abs_bp.max()<10
    assert len(frame("t04_audit"))==64
    print("Release rosters, joint signs, independent reaction counts and revisions verified.")


def credit():
    p=frame('t05_recent').set_index('date')
    assert np.allclose(p.loc['2026-12-29',['HY','VIX','VVIX','rank_lo']].astype(float),[3.51,15.55,81,.905423],atol=1e-5)
    assert p.at['2026-12-28','HY']==3.52 and p.at['2026-12-28','VVIX']==78.61
    cases=frame('t05_cases')
    j=cases[cases.joint_start]
    assert len(j)==12 and j.date.max()=='2026-12-18'
    assert list(cases[cases.jointLow_start].date)==['2008-04-18','2026-12-23']
    paths=frame('t05_paths')
    x=paths[(paths.layer=='joint')&paths.h.eq(5)]
    assert list(x.signal)==list(j.date)
    assert ((x.RUT>0).sum(),(x.HY<0).sum(),(x.VIX>0).sum())==(10,9,5)
    assert np.isclose(x.RUT.median(),1,atol=.005)
    c=frame('t05_layers')
    r=c.query("layer=='joint' and asset=='RUT' and era=='all' and regime=='all' and h==5").iloc[0]
    assert (r.hits,r.n,r.all_hits,r.all_n)==(10,12,3575,6565)
    print('Credit episode counts, timing, rank and market outcomes verified.')


def reset():
    f=frame('t06_rank').set_index('asset')
    assert f.index.is_unique and len(f)==27 and f.oi.count()==20
    assert np.allclose(f.lots,f.b_lots.fillna(0)+f.g_lots.fillna(0),atol=.001)
    assert np.allclose(f.pct_oi,100*f.lots/f.oi,equal_nan=True)
    for name,share in [('b',.68),('g',.32)]:
        a=f[name+'_old']
        b=f[name+'_new']
        assert np.allclose([a.sum(),b.sum(),f[name+'_target'].sum()],[1,1,1])
        lots=(b/f[name+'p1']-a/f[name+'p0'])*.55*share*f.aum_bn*1e9/f['size']
        assert np.allclose(lots,f[name+'_lots'],atol=.005,equal_nan=True)
    assert list(f.pct_oi.nlargest(3).index)==['SI','HE','NG']
    assert list(f.pct_oi.nsmallest(3).index)==['HO','CT','SB']
    assert f.pct_oi_B50.idxmax()=='HE'
    assert np.allclose(f.loc[['SI','HE','NG'],'pct_oi'],[5.93,5.69,3.20],atol=.005)
    a=frame('t06_calendar')
    assert len(a)==36 and a.groupby('year').size().eq(2).all()
    assert a[a.year==2027].set_index('index').d0.to_dict()=={'BCOM':'2027-01-11','GSCI':'2027-01-08'}
    assert len(frame('t06_oi'))==360 and len(frame('t06_annual'))==27*18
    x=frame('t06_windows')
    assert x.loc[x.year.eq(2027),'roll5'].isna().all()
    assert x.groupby('clock').roll5.count().eq(340).all()
    assert x.groupby('clock').roll5_curve.count().eq(204).all()
    legs=100*((1+x.lead_dec/100)*(1+x.lead_jan/100)-1)
    assert np.allclose(legs,x.lead10,equal_nan=True,atol=.00003)
    z=x.query("clock=='BCOM' and year<2027 and ag_before_lead_lots==ag_before_lead_lots")
    for h,expected in [('lead10_sector',(59,96,105,196)),('roll5_sector',(42,97,99,199))]:
        v=z.loc[z.ag_before_lead_lots>0,h]
        assert (v.gt(0).sum(),v.count(),z[h].gt(0).sum(),z[h].count())==expected
    assert (z.ag_before_lead_lots*z.ag_observed_pct_oi>0).sum()==140
    near=frame('t06_nearest')
    assert near.groupby(['clock','asset']).size().eq(5).all() and len(near)==200
    print('Reset weights, lot and OI arithmetic, split returns and farm proxy bases verified.')


def funding():
    roster=D/'details/t08_calendar.csv'
    assert sha256(roster.read_bytes()).hexdigest()=='87bd8d7a7348a9c59fb933cb1e35358ed805f3cd15132200adf8e5035c5ae515'
    d=frame('t08_daily').set_index('effective')
    assert np.allclose((d.SOFR-d.reserve_rate)*100,d.gap_bp,equal_nan=True)
    assert len(d)==2183 and d.SOFR.count()==2182
    assert d.index[-1]=='2026-12-29' and pd.isna(d.SOFR.iloc[-1])
    euro=frame('t03_recent_ny').set_index('date')
    assert np.allclose(d.loc[euro.index,'EURUSD_NY'],euro.close,atol=1e-7,rtol=0)
    assert frame('t08_nearest').groupby(['asset','sample']).size().tolist()==[5]*14
    assert d.gap_bp.iloc[-2]==7 and d.published_bp.iloc[-1]==7
    assert np.allclose(d.gap_bp.shift(),d.published_bp,equal_nan=True)
    p=frame('t08_turns')
    assert len(p)==105 and p.period.is_unique and p.complete.sum()==104
    assert p.iloc[-1][['week_eff_bp','week_known_bp','minus5_bp','minus3_bp']].tolist()==[7,4,4,7]
    x=p[p.complete]
    assert x.groupby('group').size().to_dict()==dict(month=70,quarter=26,year=8)
    assert (x.last_bp>5).sum()==22 and x.week_eff_high.sum()==4
    assert x.loc[x.week_eff_high,'period'].tolist()==['2019-04','2019-07','2019-10','2025-10']
    assert x.loc[x.week_eff_high,'last_bp'].tolist()==[36,20,21,32]
    assert (x[x.week_eff_high].reserves_move_bn>0).sum()==4
    assert (x[x.week_eff_high].credit_move_bn>0).sum()==1
    assert (x[x.week_eff_high].tga_move_bn<0).sum()==4
    assert x.standing_end.count()==65 and (x.standing_end>1).sum()==8
    assert (x.reserves_move_bn>0).sum()==52 and x.reserves_move_bn.count()==103
    assert (x.credit_move_bn>0).sum()==40
    assert x.censored.sum()==2 and (x.last_bp>x.anchor_bp).sum()==62
    for r in x.itertuples():
        k=d.index.get_loc(r.day)
        assert d.index[k-10]==r.start and d.gap_bp.iloc[k-10]==r.anchor_bp
        assert d.gap_bp.iloc[k]==r.last_bp and d.gap_bp.iloc[k+2]==r.gap_after2
        hit=np.flatnonzero(d.gap_bp.iloc[k:]<=r.anchor_bp)
        assert (hit[0]==r.back_sessions if len(hit) else r.censored)
        assert sum(int(y.split('=')[1]) for y in r.wait_by_year.split(' / '))==(r.observed_after if r.censored else r.back_sessions)
    assert frame('t08_weekly').iloc[-1].reserves==3006.153
    assert np.isclose(frame('t08_outstanding').iloc[-1].bills_bn,7608.574841)
    print('Calendar, SOFR publication cut, elevated turns, waits, repo, stocks and bills verified.')


def asia():
    notices=frame('t10_dates')
    assert notices.category.eq('core').sum()==32 and len(notices)==51
    peak=frame('t10_peak')
    assert np.isclose(100*(peak.CSI300.iloc[-1]/peak.CSI300.max()-1),-22.682383,atol=.0001)
    assert peak.iloc[peak.CSI300.argmax(),0]=='2026-06-22'
    w=frame('t10_windows')
    j=w.query("asset=='CSI300' and method=='core'")
    assert j.r0.count()==21 and not j[j.pre=='2026-12-29'].r0.notna().any()
    event=j[(j.segment=='fall')&j.r1.notna()]
    assert len(event)==17 and (event.r1>0).sum()==13
    assert ((event.r1>0)&(event.rv>1)).sum()==11 and (event.rv>1).sum()==12
    assert ((event.r1>0)&(event.rv<=1)).sum()==2
    a=frame('t11_auctions')
    assert len(a)==478 and not a.duplicated(['tenor','date']).any()
    assert np.allclose(a.cover,a.bids_bn/a.accepted_bn)
    assert np.allclose(a.tail_sen,(a.avg_price-a.low_price)*100,equal_nan=True,atol=.0001)
    assert a.tail_sen.count()==469
    assert (a.tail_sen.isna()==(a.tenor.eq(30)&a.date.lt('2007-04-01'))).all()
    check=frame('t11_crosscheck')
    assert check.difference_bp.count()==18 and check[check.status=='stale'].naver_pct.isna().all()
    ref=check.pivot(index='session',columns='tenor',values='naver_pct')
    assert np.allclose(100*ref.diff().loc['2026-12-29',['2Y','10Y','30Y']],[2,5.8,5.8])
    assert np.allclose(100*(ref['30Y']-ref['10Y']).iloc[-2:],130.2)
    w=frame('t11_windows')
    for tenor,expected in [(10,(264,149,137,16,14,9)),(30,(214,92,92,13,4,6))]:
        z=w[(w.tenor==tenor)&w.market.eq('yield')]
        h=z[z.hike_2m.eq(1)]
        assert (len(z),z.D0.gt(0).sum(),z.through_D2.gt(0).sum(),len(h),h.D0.gt(0).sum(),h.through_D2.gt(0).sum())==expected
    assert frame('t11_schedule').date.tolist()==['2027-01-05','2027-01-07']
    print('China peak, state and announcement alignment, MOF tails, cover and prior-hike outcomes verified.')


def components():
    path=D/'details/t01_events.csv'
    assert sha256(path.read_bytes()).hexdigest()=='4f59205795bf62385f93e44e799cb5ac27b8a9a6f1e98ef5eb24a641dcc04d2a'
    col=frame('t01_component_audit')
    e=frame('t01_events').set_index('period')
    for row in col.itertuples():
        old=e.at[row.period,row.field]
        assert pd.isna(old) if row.action=='filled' else old==row.level
        e.at[row.period,row.field]=row.level
    p=e[e.eligibility=='pair']
    for key,exp in [('new_orders',(45,81,19,45)),('export_orders',(16,33,48,92))]:
        hit=p.official_surprise*p.private_surprise>0
        assert (hit[p[key]>50].sum(),p[key].gt(50).sum(),hit[p[key]<50].sum(),p[key].lt(50).sum())==exp
        assert (p[key].count(),hit[p[key].notna()].sum(),(p.loc[p[key].notna(),'private_surprise']>0).sum())==(127,65,68)
    print('Supplementary NBS observations, eligibility and matched bases verified.')


def issuance():
    c=frame('t07_calendar')
    assert len(c)==378 and c.event.eq('month').sum()==349
    assert tuple(c.iloc[-1][['start','S5','S10','status']])==('2026-12-31','2027-01-08','2027-01-15','pending')
    paths=frame('t07_paths')
    a=paths[(paths.kind!='Labor')&(paths.status=='complete')]
    j=a[a.kind=='Jan']
    for asset,expected in [('Y10',(16,29,184,348,13,186)),('Y30',(17,29,192,348,15,192)),
                           ('Curve',(17,29,184,348,19,178)),('Swap10',(6,26,133,310,11,118)),
                           ('Swap30',(7,26,135,310,9,118)),('IG',(4,8,37,101,3,40))]:
        m=a[a.asset==asset]
        r=j[j.asset==asset]
        assert ((r.bp5>0).sum(),r.bp5.count(),(m.bp5>0).sum(),m.bp5.count(),
                (r.bp10>0).sum(),(m.bp10>0).sum())==expected,asset
    for asset,expected in [('Swap10',(1,11,56,125)),('OIS10',(1,2,16,37))]:
        s=a[(a.asset==asset)&a.jobs_5&a.distance_10y_MA50_bp.gt(0)]
        t=s[s.kind=='Jan']
        assert ((t.bp5>0).sum(),t.bp5.count(),(s.bp5>0).sum(),s.bp5.count())==expected
    plans=frame('t09_roster')
    assert len(plans)==68 and plans.annual.sum()==45 and len(frame('t09_grid'))==119
    k=frame('t09_korea').iloc[-1]
    assert (k.date,k.gross,k.net,k.long_pct,k.prior_long_pct)==('2026-12-29',219.8,91.3,30,35)
    assert np.allclose([k.net-k.prior_net,k.net-k.implicit_prior_net,k.net-k.outturn_prior_net],[-18.1,-17.1,-12.4])
    p=frame('t09_windows')
    z=p[(p.country=='KR')&(p.date==k.date)&(p.market=='10s30s')].iloc[0]
    assert z.previous==k.date and pd.isna(z.D0) and z.before10==11.7
    j=p[(p.country=='JP')&(p.market=='10s30s')]
    cuts=j[j.share=='cut']
    assert len(cuts)==5
    for window,expected in [('before10',(5,12,16)),('D0',(1,6,17)),('D1',(2,9,16)),('D2',(5,9,16)),('january',(4,7,14))]:
        assert ((cuts[window]<0).sum(),(j[window]<0).sum(),j[window].count())==expected
    assert (cuts.D0+cuts.D1+cuts.D2<0).sum()==3 and cuts.held_to_jan.sum()==4
    print('January curves, swap benchmarks, Korean plan comparators and Japanese share cuts verified.')


def hongkong():
    h=frame('t12_hk')
    assert list(h.hkd_m)==[20059,10919,13400,5500,7660,35300]
    assert (h.hkd_m.iloc[:4]+h.reversal_hkd_m.iloc[:4]).eq(0).all()
    b=frame('t12_snapshot').set_index('date')
    assert list(b.loc[['2026-12-24','2026-12-28','2026-12-29'],'aggregate_balance_HKD_m'])==[54208,89516,54208]
    assert len(frame('t12_analogues'))==13
    p=frame('t12_paths')
    f=p[p.asset=='1M']
    assert np.allclose(f.r1,f.r0+f.post1) and np.isclose(f.post1.iloc[-1],-5.607)
    assert f.r2.count()==5 and pd.isna(f.r2.iloc[-1])
    assert ((f.r0*f.post1>0)&(f.r0*f.post2>0)).sum()==5
    assert ((f.r0*f.post1>0)&(f.r0*(f.post2-f.post1)>0)).sum()==3
    z=frame('t12_stats')
    z=z[(z.split=='all')&(z.window=='+2')&(z.metric=='beyond D0')].set_index('asset')
    for asset,expected in [('1M',(5,5,2301,4856)),('USDHKD',(1,5,1994,5621))]:
        assert tuple(z.loc[asset,['up','n','all_up','all_n']])==expected
    print('Hong Kong drawings, balance reversal, HIBOR persistence, FX and controls verified.')


def files(n=12):
    topics=list(range(1,n+1))
    assert sha256(subprocess.check_output(["git","show",BASE+":"+BRIEF],cwd=ROOT)).hexdigest()==HASH
    docs=json.loads((D/"codex_research.json").read_text())
    assert [int(x["topic"]) for x in docs]==topics
    for x in docs:
        assert set(x)==set("topic headline n base_rate caveat assets as_of why_rejected".split()),x
        assert isinstance(x["n"],int) and x["n"]>=0 and x["as_of"]=="2026-12-29"
        assert isinstance(x["assets"],list) and isinstance(x["why_rejected"],str)
    report=(D/"stands_out.md").read_text()
    assert [int(x) for x in re.findall(r"^## (\d+)\.",report,re.M)]==topics
    assert 0<len(re.findall(r"^- ",report.split("\n## ")[0],re.M))<=8
    assert len(re.findall(r"!\[.*?\]\(charts/.*?\)",report))==n
    checklist=(D/"completeness.md").read_text()
    for i in topics:
        rows=[r for r in checklist.splitlines() if r.startswith(f"| {i} |")]
        assert len(rows)>=6,(i,len(rows))
        for row in rows:
            fields=[f.strip() for f in row.strip("|").split("|")]
            assert len(fields)==4 and fields[2] in {"done","partial","not done"} and fields[3],row
    docs=[*D.glob("*.md"),*D.glob("details/*.md"),D/"code/README.md"]
    for path in docs:
        body=path.read_text()
        for ref in re.findall(r"\]\(([^) ]+)\)",body):
            dest=ref.partition("#")[0]
            if dest and not dest.startswith(("http:","https:","mailto:")):
                assert (path.parent/dest).is_file(),(path,ref)
    for chart in (D/"charts").iterdir():
        if chart.suffix==".png":
            with Image.open(chart) as im:
                assert min(im.size)>=240
                im.verify()
        else:
            assert chart.suffix==".svg" and ElementTree.parse(chart).getroot().tag.endswith("svg")
    for p in (D/"code").glob("*.py"):
        ast.parse(p.read_text(),filename=str(p))
    for p in (D/"details").glob("*.csv"):
        with p.open(newline="",encoding="utf-8-sig") as handle:
            it=csv.reader(handle)
            width=len(next(it))
            assert width>0 and all(len(row)==width for row in it if row),p
    print(f"{n} topics, digest, ledger, local links, charts and table shapes checked.")


if __name__=="__main__":
    priority()
    components()
    credit()
    reset()
    funding()
    asia()
    issuance()
    hongkong()
    files()
