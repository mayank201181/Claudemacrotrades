"""Compare independently parsed events and every daily line. Bridge desk conventions."""
from model import *
from freeze import digest
def verify(d):
    b=read('independent_operations.csv')
    p=read('work/independent_line.csv')
    observed=d.loc[d.buy.eq(1)|d.sell.eq(1)]
    assert p.index.equals(d.index) and b.index.equals(observed.index)
    comp=[]
    for tag,lhs,rhs in [('yen bought',observed.buy_100m,b.buy_100m_jpy),('yen sold',observed.sell_100m,b.sell_100m_jpy),
                         ('episode starts',observed.episode,b.first_day),('prior close',d.close.shift().reindex(b.index),b.prior_close),
                         ('close',d.close,p.close),('regime',d.regime,p.regime),('line',d.line,p.level),('distance %',d.gap_pct,p.distance_pct),
                         ('distance sd',d.gap_sd,p.distance_sd)]:
        assert lhs.index.equals(rhs.index)
        fail=~np.isclose(lhs,rhs,rtol=0,atol=1e-10,equal_nan=True)
        comp.append(dict(field=tag,sessions=len(lhs),comparable=lhs.notna().sum(),missing=lhs.isna().sum(),max_abs_error=(lhs-rhs).abs().max(),
                         mismatches=fail.sum(),n_episodes=d.episode.sum(),inference='deterministic comparison, episode unit'))
        if fail.any():print(tag,lhs[fail],rhs[fail])
    pd.DataFrame(comp).to_csv(ROOT/'reconciliation.csv',index=False)
    assert not any(r['mismatches'] for r in comp)
    assert digest(ROOT/'work/independent_line.csv')==json.loads((ROOT/'independent_summary.json').read_text())['line_file_sha256']
def bridge(d):
    seq=[]
    desk=(ROOT/'../../astra_tasks/C10_mof_yen_intervention_odds.md').read_text()
    targets=re.findall(r'([\d.]+)% \((\d+)/(\d+)\)',desk.split('Reported:')[1].split('also')[0])
    names=['all','near','near_fast','near_slow','fast_far']
    truth={k:(int(hit),int(n)) for k,(_,hit,n) in zip(names,targets)}
    days=d.index[d.buy.eq(1)&(d.index.year>=2022)]
    for clock,px in [('NY',d.close),('Yahoo',yahoo().close),('H10',h10())]:
        for full in [False,True]:
            idx=pd.bdate_range(start='2021-01-01',end=LAST) if full else px.loc['2021':].index
            price=px.reindex(idx).ffill()
            evt=pd.Series(idx.isin(days),index=idx)
            forward=evt.rolling(5).max().shift(-5)
            s=trailing(price,days.intersection(idx))
            signals=s.near.eq(1)
            for label,base in [('certified',idx.to_series().shift(-5)<=boundaries()[1]),('price_complete',forward.notna()),('quiet_end',pd.Series(True,index=idx))]:
                for omit in [False,True]:
                    univ=base&(idx.year>=2022)&s.regime.eq(1)&(~evt if omit else True)
                    for div in [1.,np.sqrt(5.)]:
                        fast=(s.move5_pct>=2)|(s.move5_sd>=1.5*div)
                        masks=[univ,univ&signals,univ&signals&fast,univ&signals&~fast,univ&~signals&fast]
                        for key,m in zip(names,masks):
                            nh=int(forward[m].sum())
                            n=int(m.sum())
                            hits=forward[m&forward.eq(1)].index
                            next_buys=days[days.searchsorted(hits,side='right')]
                            ep=d.episode.cumsum().reindex(next_buys).nunique()
                            seq.append(dict(source=clock,weekday_carry=full,tail=label,exclude_buys=omit,sd_multiplier=div,bucket=key,
                              hits=nh,origins=n,rate=nh/n if n else None,desk_hits=truth[key][0],desk_origins=truth[key][1],
                              delta_hits=nh-truth[key][0],delta_origins=n-truth[key][1],n_hit_episodes=ep,unit='episode'))
    table=pd.DataFrame(seq)
    table.to_csv(ROOT/'desk_bridge.csv',index=False)
    print(table.query('weekday_carry and tail=="quiet_end" and exclude_buys and sd_multiplier>1')[['source','bucket','hits','origins','desk_hits','desk_origins']].to_string(index=False))
if __name__=='__main__':
    d=read('daily.csv')
    verify(d)
    bridge(d)
