"""No market or news inputs. Boundary, timing and inference invariants."""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

import panel
from basket import Basket
from calendar_tests import answers, fatigue, next_dates, usable
from cards import fade_names, late_names, rank_markets, wilson
from hour_fades import extract, paths
from inference import Collector, best_years, bh, grades, point, statistic, tail
from panel import (Tape, control_measures, daily_controls, endstamp_table, fade_controls, forward,
                   hour_matches, increments, observed_index, reverse_by_half, scales, time_grid)
from rules import DAY, DRAWS, HORIZONS, KINDS, MARKETS, NZ, minutes, shifts, sign


def test_conventions():
    assert len(MARKETS)==56
    for k in KINDS:
        for name in MARKETS:
            assert sign(k,name,'Fed') in [-1,1]
            assert sign(k,name,'BoJ',-1)==-sign(k,name,'BoJ',1)
    assert sign(3,'EURUSD')==-1 and sign(3,'USDJPY')==1
    assert sign(5,'USDJPY','BoJ')==-1 and sign(6,'GBPUSD','BoE')==-1
    assert sign(1,'USDNOK')==-1 and sign(2,'WTI')==-1
    assert sign(12,'USDKRW','KRW')==-1 and sign(11,'USDCNH','CN',-1)==1
    assert sign(7,'US30Y')==1 and sign(8,'NDX')==-1 and sign(9,'VIX')==1
    with pytest.raises(ValueError):
        sign(6,'GBPUSD','nonbank')


def test_historical_dst_and_publication():
    dates = pd.to_datetime(['2006-03-20','2006-04-05','2014-03-20','2014-11-03'])
    raw = pd.DataFrame(dict(zone='America/New_York',cut='17:00',lag=1,pub_cut='12:00'),index=dates)
    bell,pub = time_grid(raw)
    assert (bell % DAY//60).tolist()==[22,21,21,22]
    assert (pub//DAY-bell//DAY == 1).all()
    assert (pub%DAY//60).tolist()==[17,16,16,17]
    raw['lag'] = 0
    with pytest.raises(ValueError):
        time_grid(raw)


def test_first_bell_and_staleness():
    b = np.array([0,DAY,2*DAY,11*DAY])
    raw = SimpleNamespace(bell=b,active=b-[0,60,0,0],normal=np.ones(4))
    idx,ok = Tape.at(raw,np.array([1,DAY-30,DAY,DAY+1,2*DAY+1,13*DAY]))
    assert idx.tolist()==[1,1,2,2,3,3]
    assert ok.tolist()==[True,False,False,True,False,False]


def test_prior_normal_uses_exactly_21_published_sessions():
    dx = np.arange(27,dtype=float)
    dx[1]=np.nan
    dx[23]=1e7
    pub = np.arange(len(dx))*DAY+5
    got = scales(dx,pub,np.array([pub[21],pub[22]+1,pub[23],pub[23]+1,pub[-1]+70*DAY]),.2)
    assert np.isnan(got[0]) and np.isnan(got[-1])
    assert got[1]==pytest.approx(NZ*np.mean(dx[2:23]))
    assert got[1]==got[2] and got[3] > 1e4
    assert scales(np.zeros(27),pub,pub[-1:],5)[0]==5
    assert np.isnan(scales(np.full_like(dx,np.nan),pub,pub,1)).all()


def test_roll_replacement_gap_and_negative_oil():
    d = pd.DataFrame(dict(close=[20,31,32,33,-35,-34,9,8],
                          prev_adjust=[0,10,np.nan,0,0,0,0,0],segment=[1,1,1,1,1,1,2,2]),
                     index=pd.to_datetime(['2020-04-'+i for i in ['01','02','03','04','05','06','07','28']]))
    r = increments(d)
    assert r.iloc[1]==pytest.approx(1e4/30)
    assert r.iloc[5]==pytest.approx(1e4/35)
    assert r.iloc[[0,2,6,7]].isna().all()
    assert increments(d,True).iloc[1]==1
    assert np.isnan(forward(r.to_numpy(),2)[1])
    assert forward(np.arange(1.,8.),5)[0]==21


def test_half_fade_overshoot_earliest_missing():
    for side in (-1,1):
        x = np.array([1,-.1,-.4,-.3,.9,.5,.5])*side
        f,day = reverse_by_half(x,np.ones_like(x))
        assert (f[0],day[0])==(1,2)
        assert np.isnan(f[1:]).all()
        x[5]=np.nan
        assert np.isnan(reverse_by_half(x,np.ones_like(x))[0][0])
    assert reverse_by_half(np.array([1.,-3.,0,0,0,0]),np.ones(6))[0][0]==1
    assert reverse_by_half(np.ones(6),np.ones(6))[0][0]==0


def test_daily_matches_are_fully_prior_same_weekday_not_news():
    b = np.arange(300)*DAY+100
    scale = np.ones(300)
    scale[250-42]=2.2
    ctrl,touched = daily_controls(b,scale,np.array([b[250-35]-1]),np.ones(300,bool))
    assert touched[250-35] and ctrl[250].tolist()==[201,194,187]
    y = np.array([0.,1.,-2.,np.nan])
    m,p,n,count,c = control_measures(y,np.array([[0,1,2],[-1,1,2],[-1,3,-1]]),np.ones(4))
    assert m[0]==0 and p[0]==n[0]==1/3 and m[1]==-.5
    assert count.tolist()==[3,2,0] and np.isnan(c[-1])
    z = np.full(300,.65)
    z[274]=-.65
    z[273]=1
    z[272]=.5
    assert fade_controls(z,touched,np.ones(300,bool))[299].tolist()==[271,270,269]


def test_h1_exact_endpoints_45_minutes_and_m5_continuity():
    def quotes(t):
        return pd.DataFrame(dict(minute=t,close=np.asarray(t)+100))
    t,m = endstamp_table(quotes(np.r_[np.arange(45),60]),1,False)
    assert t.tolist()==[0] and m.tolist()==[6000]
    for t in [np.arange(60),np.r_[np.arange(44),60]]:
        assert not len(endstamp_table(quotes(t),1,False)[0])
    assert endstamp_table(quotes(np.arange(0,61,5)),5,True)[1].tolist()==[60]
    assert not len(endstamp_table(quotes(np.r_[np.arange(0,40,5),np.arange(45,66,5)]),5,True)[0])
    assert not len(endstamp_table(quotes([0,59]),60,False)[0])


def test_intraday_controls_same_grid_and_source():
    a = np.ones((300,2))
    source = a.copy()
    source[245,1]=2
    eligible = a.astype(bool)
    eligible[238]=False
    m = hour_matches(a,source,a,eligible)
    assert m[2*280+1].tolist()==[2*i+1 for i in [231,224,217]]
    assert np.all(m[:70]==-1)
    p = extract(np.array([10,20,30]), np.array([5,7,9]), np.array([9,20,21,31]))
    assert p[1]==7 and np.isnan(p[[0,2,3]]).all()
    r = paths(np.ones(4)*10,np.array([12,8,8,8]),np.array([[12,11],[8,9],[8,8],[9,np.nan]]))
    assert r[:3].tolist()==[1,1,0] and np.isnan(r[3])


def test_last_published_is_strict_and_unknown_is_missing(tmp_path,monkeypatch):
    t = np.arange(130)*DAY
    i,v = observed_index(np.array([0,1,DAY,DAY+1,200*DAY]),t,21)
    assert v.tolist()==[False,True,True,True,False]
    assert i[1:4].tolist()==[0,0,1]
    monkeypatch.setattr(panel,'WORK',tmp_path)
    dates = pd.date_range('2005-01-01',periods=106,freq='7D',tz='UTC')
    pd.DataFrame(dict(release=dates,market='EURUSD',net=np.r_[np.arange(105),-1])).to_csv(tmp_path/'cot.csv')
    stamp = minutes(dates)
    pos = panel.positioning('EURUSD',np.array([stamp[104],stamp[105],stamp[105]+1,stamp[105]+22*DAY]))
    assert np.isnan(pos[[0,3]]).all() and pos[1:3].tolist()==[1,-1]
    assert np.isnan(panel.positioning('XYZ',stamp)).all()


def test_rotation_shared_preserving_both_weekdays_and_minutes():
    t = minutes(['2011-03-01T12:30Z','2011-03-01T12:30Z','2011-03-01T16:00Z','2021-02-23T12:30Z'])
    mat,offsets = shifts(pd.DataFrame({'t':t}))
    assert mat.shape==(DRAWS+1,len(t)) and np.array_equal(mat[0],t)
    assert len(set(map(tuple,offsets)))==2000 and offsets.min()==5
    assert np.all((mat-t)%(DAY*7)==0) and np.all(mat[:,0]==mat[:,1])
    assert np.all(mat[:,2]-mat[:,0]==210)


def test_public_only_tired_recomputed_after_rotation():
    base = minutes(['2010-01-01'])[0]
    b = base+np.arange(100)*DAY+900
    t = (base+np.array([[0,1,2,3,4,25],[3,1,4,2,0,25]])*DAY)
    a = pd.DataFrame(dict(kind=3,year=2010,precision=['minute','retrospective']+['minute']*4))
    f = fatigue(a,t,b)
    assert np.allclose(f[0],[0,np.nan,1,1,np.nan,0],equal_nan=True)
    assert np.allclose(f[1],[1,np.nan,np.nan,1,0,0],equal_nan=True)
    assert not usable(a,t)[:,1].any()


def test_recurrence_is_next_date_through_twentieth_close_inclusive():
    b = minutes(['2010-01-01'])[0]+np.arange(80)*DAY+900
    t = b[:2]-1
    value,when = next_dates(t,np.array([b[0],b[19]]),b)
    assert np.all(value==1) and np.all(when==b[19])
    value,_ = next_dates(t,np.array([b[0],b[19]+1]),b)
    assert value.tolist()==[0,1]
    assert np.isnan(next_dates(b[-15:],b,b)[0]).all()
    p = pd.DataFrame(dict(entity=['Fed','BoE','Fed'],change_bp=[25,50,-25],t=[10,11,12]))
    assert answers(3,'US',None,p).tolist()==[10]
    assert answers(5,'Fed',None,p).tolist()==[12]
    assert answers(12,'TWD',None,p) is None


def sample(n=12):
    year = np.arange(2013,2013+n)
    return pd.DataFrame(dict(kind=3,year=year,date=[f'{a}-01-01' for a in year],precision='minute'))


def test_shift_ties_and_bh():
    assert tail(np.array([2.,1.,2.,np.nan,-3]),False)==.6
    assert tail(np.array([2.,1.,2.,np.nan,-3]),True)==.8
    assert np.allclose(bh([.06,.03,.002,.02]),[.06,.04,.008,.04])
    assert np.allclose(bh([.1,.1,.1]),.1)
    with pytest.raises(ValueError):
        bh([1.3])
    assert best_years(np.array([5,4,2,2]),np.zeros(4),np.ones(4,bool),np.array([1,2,3,3]))==[1,3]


@pytest.mark.parametrize('median',[True,False])
def test_vector_and_scalar_interaction_agree(median):
    rng = np.random.default_rng(333)
    a,b,flags = rng.normal(size=(3,12,10))
    flags = (flags>0).astype(float)
    flags[:2]=np.nan
    keep = a>-.75
    stats = statistic(a,b,keep,median,flags)
    for i in range(12):
        known = point(a[i],b[i],keep[i],median,flags[i])
        assert np.allclose(known,[r[i] for r in stats[:7]],equal_nan=True)


def test_grades_and_thin_no_promotion():
    c = Collector()
    samples = sample()
    for name,x in [('EURUSD',[1.]*12),('USDJPY',[1.]*12),('USDCHF',[1.]*6+[-1.]*6),
                   ('USDCAD',[1.]*3+[np.nan]*9),('NZDUSD',[np.nan]*12),('GBPUSD',[-1.]*12)]:
        q = np.zeros((101,12))
        q[0] = x
        if name=='USDJPY':
            q[1:] = 2
        c.evaluate(samples,name,'close','median',q,np.zeros_like(q),q[0],np.full(12,.1))
    tests = grades(c.tests).set_index('market')
    assert tests.grade.to_dict()==dict(EURUSD='A',USDJPY='B',USDCHF='D',USDCAD='C',NZDUSD='C',GBPUSD='D')
    assert tests.at['EURUSD','net_2cost_z']==pytest.approx(.8)
    assert tests.loc[tests.grade.isin(['C','D']),'explanation'].str.len().gt(20).all()
    assert np.isnan(tests.at['USDCAD','q'])
    assert sum(r['n']==3 and r['period']=='all' for r in c.thin)==1
    assert np.isnan(tests['q_without_FX']).all()


def test_state_orientation_is_early_and_thin_arms_logged():
    a = sample()
    c = Collector()
    flag = np.tile([0.,1.],(101,6))
    x = np.zeros_like(flag)
    x[0] = 1-flag[0]
    c.evaluate(a,'USDJPY','extreme','hit',x,np.zeros_like(x),x[0],np.full(12,.2),flag)
    row = grades(c.tests).iloc[0]
    assert row.grade=='A' and row.side==-1 and row.ref_net_z==pytest.approx(.8)
    assert row.n==6 and row.ref_n==6 and len(c.thin)==6


def test_basket_weights_date_once():
    c = Collector()
    records = sample()
    a = np.ones((11,12))
    b = Basket(a.shape)
    for _ in range(3):
        b.add('close',a,-a,a,0*a,.2,.1)
    one = a.copy()
    one[:,1:]=np.nan
    for _ in range(30):
        b.add('close',-one,-one,0*one,0*one,.2,.1)
    b.evaluate(records,c,a,a)
    test = next(r for r in c.tests if r['test']=='close' and r['measure']=='median')
    assert test['n']==12 and test['event']==1 and test['control']==-1


def test_selection_is_early_only_and_fallback_explicit():
    assert wilson(1.,5) < wilson(.8,50)
    t = pd.DataFrame([dict(market=m,test=w,measure='hit',early_n=0,early_event=np.nan,early_edge=np.nan)
                      for m in MARKETS for w in ['h1','close']])
    p,w = rank_markets(3,t)
    assert p[0][0]=='US2Y' and all('fallback' in a[2] for a in p)
    t.loc[t.market=='NZDUSD',['early_n','early_event','early_edge']] = [6,1,.7]
    p,_ = rank_markets(3,t)
    assert p[0][:2]==('NZDUSD','h1')
    with pytest.raises(AssertionError):
        rank_markets(3,t.assign(late_event=.1))
    o = pd.DataFrame(dict(market=['USDJPY','EURUSD'],n=[5,4],mean_d5=.2,aggregate_share=.5,
                          median_late=.25,late_hit=.8,matched_hit=.3))
    assert late_names(o)==['USDJPY']
    assert fade_names(o.assign(early_event=.5,early_n=o.n,early_edge=.1))==['USDJPY']


def test_end_to_end_synthetic_with_all_kinds(tmp_path,monkeypatch):
    """Prove the on-disk clock, matching, test and export wiring on synthetic data only."""
    import calendar_tests
    import hour_fades
    import study
    import rules
    for mod in (panel,hour_fades,calendar_tests):
        for name in ('WORK','DATA','ROOT'):
            monkeypatch.setattr(mod,name,tmp_path,raising=False)
    monkeypatch.setattr(study,'STUDY',tmp_path)
    (tmp_path/'bars').mkdir()
    (tmp_path/'minute').mkdir()
    (tmp_path/'sources').mkdir()
    d = pd.bdate_range('2014-01-01','2019-12-31')
    # Deterministic prices are arbitrary, with no relationship to the news input.
    base = pd.DataFrame(dict(date=d,zone='America/New_York',cut='17:00',pub_cut='17:00',lag=0,age_hours=0,
                             roll=0,prev_adjust=0.,segment=1,close=100+.3*np.sin(np.arange(len(d)))))
    for f in ['USDJPY','SPX','US10Y']:
        base.to_csv(tmp_path/f'bars/{f}.csv',index=False)
    monkeypatch.setattr(panel,'specs',lambda:pd.DataFrame(dict(market=['USDJPY'],floor=1,round_trip=4)).set_index('market'))
    pd.DataFrame(columns=['market','release','net']).to_csv(tmp_path/'cot.csv',index=False)
    pd.DataFrame(columns=['date','time_utc','change_bp','entity']).to_csv(tmp_path/'policy.csv',index=False)
    pd.DataFrame(columns=['entity','first','last']).to_csv(tmp_path/'sources/asia_policy_coverage.csv',index=False)
    pd.DataFrame(dict(market=['USDJPY'],series=['mock'],minutes=[60],file=['mock.parquet'])).to_csv(
        tmp_path/'intraday_coverage.csv',index=False)
    t = minutes(d)+810
    pd.DataFrame(dict(minute=np.column_stack([t,t+60]).ravel(),close=np.tile([100,101],len(t)))).to_parquet(
        tmp_path/'minute/mock.parquet')
    data=[]
    for k in KINDS:
        for i,y in enumerate(d[300::66][:15]):
            data.append(dict(kind=k,date=str(y.date()),time_utc='13:30',entity={5:'Fed',6:'Fed',7:'US',12:'JPY'}.get(k,'X'),
                             scheduled='no',polarity=1,consensus='0',unit='bp',precision='minute' if i else 'retrospective',
                             source='https://example.com',expectedness='unknown',evidence='fixture',description='fixture'))
    path=tmp_path/'synthetic.csv'
    pd.DataFrame(data).to_csv(path,index=False)
    e=rules.event_frame(path)
    tm,_=shifts(e,draws=6)
    tired=fatigue(e,tm,calendar_tests.spx_calendar()[0])
    monkeypatch.setattr(study,'inputs',lambda:(tm,tired,panel.stock_bond(tm)))
    monkeypatch.setattr(study,'event_frame',lambda:e)
    book=Basket(tm.shape)
    study.run_market('USDJPY',book)
    frame = pd.read_parquet(tmp_path/'USDJPY.parquet')
    assert len(frame)==180
    assert frame.loc[frame.precision=='retrospective','close_z'].isna().all()
    assert frame.h1_z.count()==168
    estimates = pd.read_parquet(tmp_path/'USDJPY_tests.parquet')
    assert len(estimates)==19*12
    assert len(study.late_share(frame))==36
    assert len(study.class_stress(pd.concat([frame]*3)))>0
    c = Collector()
    follow = calendar_tests.recurrence(e,tm,c)
    assert len(follow)==len(frame) and len(c.tests)==36
