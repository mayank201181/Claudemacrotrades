"""Offline audit using the published UK ledgers. No network or D07b import."""
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm, t as student

ROOT = Path(__file__).resolve().parents[2]
DIR = ROOT/'uk'


def read(name):
    return pd.read_csv(DIR/(name+'.csv'+('.gz' if (DIR/(name+'.csv.gz')).is_file() else '')))


def close(a,b):
    np.testing.assert_allclose(a,b,rtol=2e-9,atol=2e-10,equal_nan=True)


def release_checks():
    cal = read('calendar_history')
    assert len(cal)==79 and cal.date.is_unique and cal.date.is_monotonic_increasing
    assert cal.quarter.tolist()==list(map(str,pd.period_range('2006Q4','2026Q2',freq='Q')))
    assert (cal.pre<cal.date).all() and (cal.rv20>0).all()
    close((cal.final_qoq-cal.prior_qoq).round(1),cal.revision_pp)
    close((cal.final_qoq-cal.archived_fc).round(1),cal.surprise_pp)
    assert cal.loc[~cal.current_account_row,'date'].tolist()==['2011-10-05']
    for r in cal.itertuples():
        london = pd.Timestamp(f'{r.date} {r.clock_sgt}',tz='Asia/Singapore').tz_convert('Europe/London')
        assert london.strftime('%H:%M')==('09:30' if r.date<'2020-03-31' else '07:00')
        assert r.weekday_end == (london+pd.offsets.BQuarterEnd(0)==london)
    q = read('marks')
    control = q[q.role.eq('control') & q.failure.isna()]
    assert len(control)==1200 and not control.date.isin(cal.date).any()
    assert not control.date.duplicated().any()
    assert q.loc[q.role.eq('event') & q.failure.notna(),'date'].tolist()==['2010-07-12']
    assert q.loc[q.failure.isna(),'exit_bar_age'].between(1,5).all()
    p = read('finals')
    assert len(p)==78 and len(p[p.era=='main'])==74
    assert p.date.is_unique and set(cal.date)-set(p.date)=={'2010-07-12'}
    close(1e4*(p.end_mark-p.spot),p.gross_pips)
    close(p.net_pips,-p.gross_pips-1.2)
    close(100*(p.end_mark/p.spot-1),p.gross)
    close(p.net,-p.gross-.012/p.spot)
    x = read('events')
    assert x.date.tolist()==p.loc[p.revision_pp.gt(0),'date'].tolist()
    assert x['sample'].tolist()==['is']*16+['holdout']*7
    assert np.array_equal(np.sign(x.net),np.sign(x.proxy_net))
    assert x.current_account_row.all() and x.tail(7).weekday_end.all()
    assert x.tail(7).stratum.eq('07:00').all()
    for r in read('summary').itertuples():
        y = x if r.sample=='main' else x[x['sample'].eq(r.sample)]
        assert (len(y),y.net.gt(0).sum())==(r.n,r.hits)
        if r.n:
            close([r.mean,r.median,r.se,r.t],[y.net.mean(),y.net.median(),y.net.sem(),y.net.mean()/y.net.sem()])
            close(r.p,student.sf(r.t,r.n-1))
            for k in ['matched','shuffle']:
                b = getattr(r,k+'_below')
                same = getattr(r,k+'_tied')
                assert getattr(r,k+'_draws')==1000
                close(getattr(r,k+'_rank'),(b+.5*same)/10)
                close(getattr(r,k+'_p'),(1001-b)/1001)
    return cal,x


def matched():
    pool = read('held_pool')
    pool['month'] = pd.to_datetime(pool.date).dt.month
    pool['day'] = pd.to_datetime(pool.date).dt.weekday
    actual = pool[pool.actual]
    assert len(actual)==7 and len(pool)==367 and not pool.date.duplicated().any()
    assert pool.stratum.eq('07:00').all()
    sums = np.array([0.])
    for row in actual.itertuples():
        z = pool.loc[(pool.month==row.month)&(pool.day==row.day)&~pool.actual]
        assert len(z)==6
        sums = np.concatenate([sums+v for v in z.net])
    exact = read('exact_matched').iloc[0]
    assert len(sums)==exact.sets and int((sums>=actual.net.sum()-1e-10).sum())==exact['ge']
    close(exact.expected,sums.mean()/7)
    close(exact.p,exact['ge']/len(sums))
    # Recreate the actual D07b random streams, including the shuffle without replacement.
    def stream(label):
        token = f'20261221|eurgbp_up|holdout|{label}'.encode()
        return np.random.default_rng(int.from_bytes(sha256(token).digest()[:8],'big'))
    rng = stream('matched')
    null = np.zeros(1000)
    for row in actual.sort_values(['month','day']).itertuples():
        choices = pool.loc[(pool.month==row.month)&(pool.day==row.day)&~pool.actual,'net']
        null += rng.choice(choices,1000)
    s = read('summary').set_index('sample').loc['holdout']
    assert s.matched_below==int((null<actual.net.sum()-1e-10).sum())
    rng = stream('shuffle')
    pool_order = pd.concat([pool.loc[~pool.actual,'net'],actual.net]).to_numpy()
    null = np.array([rng.choice(pool_order,7,replace=False).sum() for _ in range(1000)])
    assert s.shuffle_below==int((null<actual.net.sum()-1e-10).sum())


def risk(x):
    trail = read('trajectories')
    assert set(trail.date)==set(x.date)
    for r in read('paths').itertuples():
        p = trail[trail.date.eq(r.date)]
        assert p.minute.is_monotonic_increasing and p.minute.is_unique
        assert p.minute.min()==0 and p.minute.max()<=r.minutes and len(p)==r.bars_after_entry+1
        assert r.missing_minutes==r.minutes-len(p)+1
        close(-p.short_gross_pips.min(),r.mae_pips)
        close(p.short_gross_pips.max(),r.mfe_pips)
        close(p.short_gross_pips.iloc[-1]-1.2,r.trade_net_pips)
        assert r.high_stress_pips+1e-8>=r.mae_pips
        trough = p.loc[p.short_gross_pips.idxmin(),'minute']
        assert trough==r.trough_after_entry_min
        healed = p[(p.minute>trough)&(p.short_gross_pips>=0)]
        if r.status=='no dip':
            assert r.mae_pips==0
        elif r.status=='unhealed':
            assert healed.empty
        else:
            assert r.status=='recovered' and healed.minute.min()-trough==r.minutes_from_trough
    z = read('options')
    assert len(z)==len(x)*6 and not z.duplicated(['date','mult','cut']).any()
    assert (z.vol_date<z.date).all() and z.mult.isin([1,1.2,1.5]).all()
    close(z.vol_pct,z.mult*z.rv20_pct)
    sdev=z.vol_pct/100*np.sqrt(z.minutes/1440/252)
    # Check the capped put by the call-spread parity identity instead of the generator's put formula.
    def call(k):
        d1=np.log(z.spot/k)/sdev+sdev/2
        return z.spot*norm.cdf(d1)-k*norm.cdf(d1-sdev)
    close(z.debit_pips,1e4*(z.spot-z.low_strike+call(z.spot)-call(z.low_strike))+1.2)
    close(z.intrinsic_pips,1e4*(z.spot-np.maximum(z.low_strike,np.minimum(z.end_mark,z.spot))))
    close(z.net_pips,z.intrinsic_pips-z.debit_pips)
    close(z.multiple_R,z.net_pips/z.debit_pips)
    close(z.net,z.net_pips/(z.spot*100))
    assert (z.multiple_R>=-1-1e-10).all() and (z.net_pips<=z.max_gain_pips+1e-9).all()
    return z


def sweep(cal,x,opts):
    win = read('windows')
    menu = read('variants')
    dates = cal[cal.era.eq('main')].set_index('date')
    assert len(win)==9900 and not win.duplicated(['date','delay','cut']).any()
    priced = win[win.failure.isna()]
    assert priced.exit_bar_age.between(1,5).all()
    close(priced.net,100*(priced.spot-priced.end_mark-.00012)/priced.spot)
    assert not priced.loc[priced.gross_pips.eq(-1.2),'net'].ne(0).any()
    assert menu.variant.is_unique and len(menu)==7933 and menu.primary.sum()==1
    assert not menu.loc[menu.primary,'neighbor'].any() and menu.neighbor.sum()==62
    prices = {(delay,cut): t.set_index('date').net.to_dict() for (delay,cut),t in priced.groupby(['delay','cut'])}
    lookups = {(cut,mult): t.set_index('date').net.to_dict() for (cut,mult),t in opts.groupby(['cut','mult'])}
    proxy = x.set_index('date').proxy_net.to_dict()
    allowed = {}
    for d,r in dates.iterrows():
        rev = r.revision_pp
        groups = dict(up=rev>0,up1=rev==.1,up2=rev>=.2,up4=rev>=.4,flat=rev==0,down=rev<0)
        screen = dict(all=True,beat=r.surprise_pp>0,no_beat=r.surprise_pp<=0,qe=r.weekday_end,
                      off_qe=not r.weekday_end,dec=d[5:7]=='12',prior_up=r.w>0,prior_other=r.w<=0,
                      above=r.ma50==1 and r.ma200==1,below=r.ma50==0 and r.ma200==0)
        for k,l in product(groups,screen):
            allowed.setdefault((k,l),[])
            if groups[k] and screen[l]:
                allowed[k,l].append(d)
    counts=Counter()
    summary=[]
    for r in menu.itertuples():
        if r.instrument=='EURGBP':
            price=prices[r.delay,r.cut]
            local=(r.delay in [15,20,25,30,35,40,45] and r.cut in ['ny1600','ny1630','ny1700']
                   and r.bucket in ['up','up1','up2'] and r.screen=='all' and not r.primary)
            assert local==r.neighbor
        elif r.instrument=='D07_proxy':
            price=proxy
        else:
            assert r.instrument=='put_spread'
            price=lookups[r.cut,r.mult]
        full=[d for d in allowed[r.bucket,r.screen] if d in price]
        n=(len(full)*3+9)//10
        tail=full[-n:]
        assert len(full)==r.n_all and n==r.n
        counts[r.instrument]+=1
        if not n:
            assert r.p_for_bh==1 and np.isnan(r.mean)
            continue
        assert '|'.join(full)==r.all_dates and '|'.join(tail)==r.held_dates
        values=np.array([price[d] for d in tail])
        assert sum(values>0)==r.hits
        t=values.mean()/values.std(ddof=1)*np.sqrt(n) if n>1 and np.ptp(values)>0 else np.nan
        summary.append([r.mean,r.median,r.t,r.mean_all,values.mean(),np.median(values),t,np.mean([price[d] for d in full])])
    z=np.array(summary)
    close(z[:,:4],z[:,4:])
    assert counts==dict(EURGBP=7920,put_spread=12,D07_proxy=1)
    expected=np.ones(len(menu))
    ok=menu.n.ge(3)&menu.t.notna()
    expected[ok]=student.sf(menu.loc[ok,'t'],menu.loc[ok,'n']-1)
    close(expected,menu.p_for_bh)
    near=menu[menu.neighbor&menu.n.ge(3)]
    assert len(near)==41 and near['mean'].gt(0).all() and near.held_dates.nunique()==3
    assert near.ex_best.gt(0).sum()==35


if __name__=='__main__':
    assert __debug__
    ledger,events=release_checks()
    matched()
    contracts=risk(events)
    sweep(ledger,events,contracts)
    print('UK verified • 79 releases, two nulls, 23 intraday paths, 138 put spreads, 7,933 trials')
