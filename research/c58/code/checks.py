"""Independent invariants for controls, publication times, scale, cost and family arithmetic."""
from study import *
from scipy.stats import false_discovery_control
from hashlib import sha256
from pathlib import Path
import csv
import re


def vintage():
    with (T/'district_prices.csv').open() as fp:
        cells=defaultdict(list)
        for q,code,p,stamp,v in list(csv.reader(fp))[1:]:
            cells[q].append([q,code,p,stamp,float(v) if v else ''])
    for r in read('district_queries').itertuples(index=False,name=None):
        name,n,found,expected,url=r
        data=cells[name]
        assert len(data)==n and sum(row[-1]!='' for row in data)==found
        assert sha256(repr(data).encode()).hexdigest()==expected,name
    assert len(cells)==70
    d=read('district_inputs')
    ok=d[d.available]
    assert (utc(ok.time_utc)<utc(ok.release_utc)).all() and (utc(ok.time_utc)<=CUT).all()
    q=d[d.change.notna()]
    assert (utc(q.prior_stamp)<utc(q.time_utc)).all()
    assert np.allclose(q.change,q.actual-q.prior_first)
    c=read('C_dates')
    a=c[c.announced.notna()]
    assert (utc(a.announced)<utc(a.time_utc)).all()
    assert c[c.right.notna()].surprise.notna().all()
    assert not c.duplicated(['period','release','rule']).any()
    print('70 vintage digests and regional clocks OK')


def macro():
    events=read('events')
    assert not events.duplicated(['release','period']).any()
    assert np.allclose(events.actual-events.consensus,events.surprise,equal_nan=True,atol=1e-6)
    assert not events[events.release.str.startswith('state_')].consensus.notna().any()
    for _,a in events.groupby('release'):
        past=[]
        for r in a.itertuples():
            if len(past)>=12:
                assert np.isclose(r.sd,np.std(past[-60:],ddof=1),atol=1e-6)
            else:
                assert pd.isna(r.sd)
            if pd.notna(r.surprise):
                past.append(r.surprise)
    q=read('A_pairs')
    assert (utc(q.start)<utc(q.end)).all() and (utc(q.end)<utc(q.time_utc)).all()
    assert q.selected.all() and not q.duplicated(['release','period','comparison']).any()
    assert q.hours.gt(0).all()
    assert (q.hours+q.age_final<=np.where(q.comparison.eq('carry'),168,336)+1e-6).all()
    a=read('A_proof').set_index('release')
    for k in ('NFP','AHE','ADP','M','JOLTS'):
        assert pd.isna(a.at[k,'TE_consensus'])
        assert float(a.at[k,'TE_forecast'].rstrip('KM%'))==a.at[k,'MFB28']
        assert a.at[k,'TV26']==a.at[k,'TV28']
    c=read('C_dates').query('release=="M_prices" and rule=="commodities" and year>=2010 and right==right')
    assert len(c)==169 and (c.right>0).sum()==109
    b=read('B2_dates').dropna(subset='actual')
    assert len(b)==20 and (b.surprise<0).sum()==14
    assert (b.tx_orders_change>0).all() and (b.tx_production_change>0).all()
    assert ((b.activity_change<0)|(b.activity_error<0)).all()
    u=read('D1_wages').query('year>=2010 and year<=2026 and short')
    assert len(u)==88 and (u.surprise<0).sum()==53 and not u.disagree.any()
    for poll,n,miss in [(.2,47,29),(.3,30,16)]:
        g=u[u.consensus==poll]
        assert (len(g),(g.surprise<0).sum(),g.created.sum())==(n,miss,0)
    for r in read('D2_thresholds').itertuples():
        exact=np.arange(-500,500)
        vals=np.floor((r.base_k+exact)*1000/r.labour_k+.5)/10
        which=exact[vals==r.bin]
        assert (min(which),max(which))==(r.first_integer_k,r.last_integer_k)
    data=read('D2_distribution')
    assert (data[['lt40','at40','at41','at42','gt42']].sum(axis=1)==data.n).all()
    assert np.allclose(data[['p_below','p_exact','p_above']].sum(axis=1),1)
    p=read('D3_dates')
    assert ((p['range']>p.median_before)==(p.archived_range>p.median_before)).all()
    flags=read('E2_pairs')
    assert len(flags)==15 and (flags.ordinary<flags.day).all()
    assert (utc(flags.leaders_utc)<utc(flags.time_utc)).all()
    print('First prints, quotes, scales, counts and rounding OK')


def returns():
    c=read('clocks')
    for k in ('US10','SPX','DXY'):
        assert (c[k+'_day']<c.time_utc.str[:10]).all()
    assert (utc(c.fomc_utc)<utc(c.time_utc)).all()
    ok=c.control.notna()
    assert (utc(c.control[ok])<utc(c.time_utc[ok])).all()
    assert c[c.packet.eq('ASOF')].joint.item()
    assert c[c.packet.ne('ASOF')].joint.sum()==42
    m=read('market_events')
    assert not m.duplicated(['release','time_utc','asset']).any()
    assert (utc(m.time_utc)<CUT).all() and m.surprise.notna().all()
    for h in ['close','next']:
        for pref in ['','c_']:
            a=m[pref+'follow_'+h]
            b=m[pref+'fade_'+h]
            assert not (a.notna()&b.gt(0)&a.gt(0)).any()
            assert np.allclose((a+b).dropna(),-2*m.cost[(a+b).notna()],atol=1e-6)
            move=m[pref+'m15']
            valid=move.ne(0)&move.notna()
            theory=(np.sign(move)*m[pref+'after_'+h]-m.cost).where(valid)
            assert np.allclose(theory,a,equal_nan=True,atol=1e-6)
    dates=read('F2_pairs')
    assert dates.gap.max()<=.25000001 and dates.miss_z.lt(0).all() and dates.beat_z.gt(0).all()
    for _,q in dates.groupby(['release','span','state']):
        assert pd.concat([q.miss,q.beat]).is_unique
    v=read('C_price_windows')
    assert not v.duplicated(['period','asset']).any()
    assert np.allclose(v.net,v.vote*v.polarity*v.m60-v.cost,equal_nan=True)
    assert np.allclose(v.ordinary,v.vote*v.polarity*v.c_m60-v.cost,equal_nan=True)
    a=v[(v.asset=='TY')&(v.aligned=='disagree')]
    assert (len(a),a.net.gt(0).sum(),a.right.gt(0).sum())==(45,17,22)
    assert np.isclose(a.net.mean(),-78/45)
    assert np.isclose(v[v.asset.eq('TY')].net.mean(),
        read('reference_market').query("asset=='TY' and release=='M_prices' and reference=='commodities' and span=='all'").after_cost.item())
    assert read('clock_check').absdiff.max()<1e-6
    assert read('chart_sources').same_as_C21.all()
    print('Packet clocks, price reconciliation, matching and costs OK')


def inference():
    f=read('family').iloc[0]
    t=read('tests')
    assert t.id.is_unique and int(f.tests)==len(t)
    assert (t.wins+t.losses+t.ties==t.N).all()
    assert np.allclose(t.q,false_discovery_control(t.p,method='bh'),rtol=1e-7)
    assert (t.pass10==t.q.le(.10)).all() and t.pass10.sum()==f.passes
    assert np.isclose(f.union_upper,f.tests*f.best,atol=0)
    raw=t[t['tail']!='Fisher']
    n=raw.wins+raw.losses
    exact=binomtest_values(n,raw.wins,raw.losses,raw['tail'].eq('both'))
    assert np.allclose(exact,raw.p,rtol=1e-7,atol=0)
    a=read('D1_deletions')
    assert np.allclose(t.set_index('id').loc[a.id,'p'],a.worst_drop0)
    assert len(a)==len(t)-len(raw)
    assert len(read('discoveries'))==f.passes
    print('Verified',len(t),'test IDs, p and BH q values')


def binomtest_values(n,w,l,two):
    return np.minimum(1,binom.cdf(np.where(two,np.minimum(w,l),l),n,.5)*np.where(two,2,1))


def docs():
    for path in [*ROOT.glob('*.md'),*(ROOT/'code').glob('README.md')]:
        for href in re.findall(r'\]\(([^)]+)\)',path.read_text()):
            if '://' in href or href.startswith('#'):
                continue
            assert (path.parent/href.split('#')[0]).is_file(),(path,href)
    for p in [ROOT/'brief.md',ROOT/'reaction.md',ROOT/'leans.json',ROOT/'codex_research.json']:
        assert p.stat().st_size>500
    for p in ROOT.glob('*.json'):
        json.loads(p.read_text(),parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))
    for file in ('leans.json','codex_research.json'):
        old=json.loads((BASE/'c21'/file).read_text())
        current=json.loads((ROOT/file).read_text())
        assert all(set(old[0]).issubset(row) for row in current)
    for group in (ROOT/'reaction.md').read_text().split('\n\n'):
        if group.startswith('|'):
            assert len(group.splitlines())<=12
    print('Reports and links OK')


if __name__=='__main__':
    vintage()
    macro()
    returns()
    inference()
    docs()
