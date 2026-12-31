"""Conditional, ordinary, constituent-matched and regime results for Europe."""
from functools import lru_cache
import pandas as pd
import numpy as np
from t06_inputs import (EXTENDED, OUT, MARKETS, STATES, REGIME, LINKED, CUTS, HORIZONS,
                         information, registry, write, screens)
from t06_paths import basket, ledger, path, OUTCOMES, BINARY

# Name the reference explicitly. Each table is on one FX session per row.
STATS = ['fx','eu_eur','eu_usd','sp_usd','sp_eur','excess_usd','excess_eur',
         'catchup','eur_up','eu_down','eu_usd_down','beat_sp','converged',
         'fx_driven','eq_driven','only_euro','only_equity','both','neither']
DIRECTIONS = ['eur_up','eu_down','beat_sp','converged','fx_driven','eq_driven']
FAMILY = len(CUTS)*len(HORIZONS)*len(DIRECTIONS)*2*2  # both entry clocks and both nulls


def calcs(frame, suffix=''):
    a = frame.loc[frame.complete]
    z = {'n':len(a)}
    for key in OUTCOMES:
        v = a[key+suffix].to_numpy()
        z[key+'_median'] = np.median(v) if len(v) else np.nan
        z[key+'_mean'] = np.mean(v) if len(v) else np.nan
    for key in BINARY:
        x = a[key+suffix].to_numpy()
        z[key+'_k'] = int(x.sum())
        z[key+'_pct'] = x.mean()*100 if len(x) else np.nan
    return z


def row(x, base, spec, suffix=''):
    out = {**spec,'formed':len(x),'unknown_or_pending':int((~x.complete).sum())}
    actual = calcs(x,suffix)
    ref = calcs(base,suffix)
    for k,v in actual.items():
        out[k],out['base_'+k] = v,ref[k]
    out['status'] = 'unobserved' if not actual['n'] else 'THIN' if actual['n']<10 else 'scan'
    return out


@lru_cache(None)
def fixed(rule,members,h):
    return basket(rule,'='+members,h)


def chance(x,base,rule,h):
    """Exact distribution of counts under an independent same-year/basket draw."""
    use = x[x.complete]
    df = base[base.complete]
    matched = []
    for r in use.itertuples():
        source = fixed(rule,r.basket,h)
        yr = source[(source.index.year==r.Index.year)&source.complete]
        assert r.Index in yr.index
        matched.append(yr)
    # Additional year-block diagnostic. All dates in a given formation year
    # receive the same displacement on the FX session circle within the year.
    # Accept only displacements with valid, complete component baskets.
    years = []
    for year,g in use.groupby(use.index.year):
        dates = registry().index[registry().index.year==year]
        shifts = np.arange(len(dates))
        outcomes = []
        for when,r in g.iterrows():
            source = fixed(rule,r.basket,h)
            values = source.loc[source.complete,DIRECTIONS].reindex(dates).to_numpy()
            outcomes.append(values[(shifts+dates.get_loc(when))%len(dates)])
        sums = np.sum(outcomes,axis=0)
        valid = sums[np.isfinite(sums).all(axis=1)]
        assert len(valid)>0
        years.append(valid)
    rows = []
    for ki,k in enumerate(DIRECTIONS):
        event = int(use[k].sum())
        p = np.array([z[k].mean() for z in matched])
        dist = np.array([1.])
        for prob in p:
            dist = np.convolve(dist,[1-prob,prob])
        assert np.isclose(dist.sum(),1)
        lo,hi = dist[:event+1].sum(),dist[event:].sum()
        two = min(1.,2*min(lo,hi))
        block = np.array([1.])
        for values in years:
            density = np.bincount(values[:,ki].astype(int))/len(values)
            block = np.convolve(block,density)
        assert np.isclose(block.sum(),1)
        lower,upper = block[:event+1].sum(),block[event:].sum()
        both = min(1.,2*min(lower,upper))
        rows.append(dict(rule=rule,h=h,measure=k,n=len(use),hits=event,
                         year_blocks=len(years),min_year_shifts=min(map(len,years)),
                         block_expectation=sum(y[:,ki].mean() for y in years),
                         block_p_le=lower,block_p_ge=upper,block_p_two=both,block_p_adj=min(1,FAMILY*both),
                         all_n=len(df),all_hits=int(df[k].sum()),
                         matched_expectation=p.sum(),expected_pct=p.mean()*100,
                         total_draw_support=sum(map(len,matched)),p_le=lo,p_ge=hi,
                         p_two=two,attempts=FAMILY,p_adj=min(1,two*FAMILY)))
    return rows


def splits(z):
    for key in STATES+['vix_prior']+REGIME+LINKED+['majority','linked_majority','regime_n','linked_n']:
        for val in sorted(z[key].dropna().unique()):
            yield key,str(val),z[key].eq(val)
        if z[key].isna().any():
            yield key,'unknown',z[key].isna()
    for link in [0,1]:
        for reg in [0,1]:
            yield 'cross',f'linked{link} regime{reg}',z.linked_majority.eq(link)&z.majority.eq(reg)
    for n,key in enumerate(REGIME,1):
        yield 'joint',str(n)+' through '+key,z[REGIME[:n]].eq(1).all(axis=1)


def local_sample(rule,k,h):
    info = information(rule,k)
    local = path(k,h,'local').loc[info.valid]
    return local[info.own_anchor.reindex(local.index)],local


def run():
    screens()
    cases = ledger()
    basics,tests,groups,layers,legs,matched = [],[],[],[],[],[]
    matched_paths, path_members, exact_time = [], [], []
    for rule in CUTS:
        stable = None
        for h in HORIZONS:
            ev,ctrl = basket(rule,'episode',h),basket(rule,'ordinary',h)
            sets = (ev.index[ev.complete], ctrl.index[ctrl.complete])
            stable = sets if stable is None else tuple(a.intersection(b) for a,b in zip(stable,sets))
        longest = basket(rule,'episode',63)
        keep,prior = [],pd.Timestamp.min
        # Greedy dates based only on the scheduled horizon. Do not promote an
        # excluded overlap because an earlier session eventually lacks data.
        for t,r in longest.iterrows():
            if t>=prior:
                keep.append(t)
                prior = r.end if pd.notna(r.end) else pd.Timestamp.max
            path_members.append(dict(rule=rule,signal=t,basket=r.basket,end63=r.end,
                                     complete_all=t in stable[0],no_overlap=t in keep))
        for h in HORIZONS:
            spec = dict(rule=rule,h=h,clock='SP')
            x = basket(rule,'episode',h)
            base = basket(rule,'ordinary',h)
            basics.append(row(x,base,{**spec,'group':'episode'}))
            tests.extend(chance(x,base,rule,h))
            for kind,xx,bb in [
                    ('same_complete',x.loc[stable[0]],base.loc[stable[1]]),
                    ('no_overlap',x.loc[keep],base),
                    ('same_and_no_overlap',x.loc[stable[0].intersection(keep)],base.loc[stable[1]])]:
                matched_paths.append(row(xx,bb,{**spec,'subset':kind}))
            for when,t in x.iterrows():
                f = fixed(rule,t.basket,h)
                yy = f[f.index.year==when.year]
                exact_time.append(row(x.loc[[when]],yy,{**spec,'signal':when,'basket':t.basket}))
            for g in ['high_only','low_only','all_joint']:
                group = basket(rule,g,h)
                basics.append(row(group,base,{**spec,'group':g}))
            for key in sorted(x.basket.unique()):
                q = fixed(rule,key,h)
                matched.append(row(x[x.basket==key],q,{**spec,'basket':key}))
            for k in MARKETS:
                a,b = basket(rule,'local_'+k,h),basket(rule,'every_'+k,h)
                basics.append(row(a,b,{**spec,'group':k}))
                c,d = local_sample(rule,k,h)
                basics.append(row(c,d,{**spec,'group':k,'clock':'local'}))
            turns = x[x.calendar_turn.notna()&x.end.notna()]
            ordinary = base[base.calendar_turn.notna()&base.end.notna()]
            for leg,suffix in [('through_dec31','_a'),('after_dec31','_b'),('full','')]:
                legs.append(row(turns,ordinary,{**spec,'leg':leg},suffix))
            if rule=='252s':
                continue
            by_key = {(s,b):flag for s,b,flag in splits(x)}
            for split,bucket,flag in splits(base):
                if (split,bucket) in by_key:
                    a = x.loc[by_key[split,bucket]]
                else:
                    a = x.iloc[0:0]
                b = base.loc[flag]
                groups.append(row(a,b,{**spec,'split':split,'bucket':bucket}))
            for (split,bucket),flag in by_key.items():
                if not any(r['rule']==rule and r['h']==h and r['split']==split and r['bucket']==bucket for r in groups):
                    groups.append(row(x[flag],base.iloc[:0],{**spec,'split':split,'bucket':bucket}))
            for era in ['all','pre2010','post2009']:
                for name in ['high_only','low_only','all_joint','episode']:
                    z = basket(rule,name,h) if name!='episode' else x
                    a = z if era=='all' else z[z.era.eq(era)]
                    b = base if era=='all' else base[base.era.eq(era)]
                    layers.append(row(a,b,{**spec,'era':era,'state':name}))
                for split,bucket,f in splits(base):
                    if split not in [*REGIME,*LINKED,'majority','linked_majority','regime_n','linked_n','cross','joint']:
                        continue
                    t = by_key.get((split,bucket),pd.Series(False,index=x.index))
                    a = x[t] if era=='all' else x[t & x.era.eq(era)]
                    b = base[f] if era=='all' else base[f & base.era.eq(era)]
                    layers.append(row(a,b,{**spec,'era':era,'state':split+' '+bucket}))
    for name,data in [('summary',basics),('chance',tests),('splits',groups),
                      ('layers',layers),('turn_summary',legs),('same_basket',matched)]:
        if data:
            write(pd.DataFrame(data),name)
    write(pd.DataFrame(matched_paths),'fixed_sample')
    write(pd.DataFrame(path_members),'membership')
    write(pd.DataFrame(exact_time),'same_year')
    print(pd.DataFrame(basics).query("group=='episode'")[['rule','h','n','base_n','fx_median',
        'eu_eur_median','eu_usd_median','converged_k','base_converged_pct','beat_sp_k','base_beat_sp_pct']].round(3).to_string(index=False))


if __name__=='__main__':
    run()
