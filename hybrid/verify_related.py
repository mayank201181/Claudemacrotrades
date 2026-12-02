"""Independently reconstruct the predecessor's rankings and verify the related-pair exclusions.

Only aggregate counts, correlations, ranks and identifiers leave the private input folder.
Run from the overlay using python -m hybrid.verify_related --help.
"""
from __future__ import annotations

import argparse
import base64
import csv
from datetime import date
from fractions import Fraction
import gzip
from itertools import combinations, pairwise
import json
from pathlib import Path
import re

import numpy as np

ANCHORS = [('USDCNH','up'), ('USDCNH','down'), ('USDINR','up'), ('USDKRW','up'),
           ('AUDUSD','down'), ('USDJPY','down'), ('EURUSD','up'), ('XAUUSD','up')]
FAMILIES = ('co', 'cond', 'directional')
COLUMNS = ('test','status','view','anchor','direction','partner','partner_direction','prior_rank','prior_hits','prior_n','prior_score',
           'paired_daily_intervals','rho','independent_reasons','published_reasons',
           'appears_in_default','appears_with_related','details')


def read(path):
    return json.loads(path.read_bytes())


def snapshot_rankings(path):
    """The deployed A43 tab default is 63 sessions, 5 percent/25bp, matching marginal target."""
    table={}
    directional={anchor:[] for anchor in ANCHORS}
    for anchor,direction in ANCHORS:
        shard=read(path/'anchors'/f'{anchor}_{direction}.json')
        grid=(shard['tenors'].index(63),shard['thresholds'].index(25 if shard['unit']=='bp' else 5),shard['targets'].index('match'))
        rr=[dict(zip(shard['columns'],row,strict=True)) for row in json.loads(gzip.decompress(base64.b64decode(shard['data'])))]
        rr=[row for row in rr if (row['ti'],row['ki'],row['hi'])==grid and row['n']>=50]
        for family,den,minimum in [('co','n',50),('cond','a',10)]:
            candidates=[(shard['candidates'][row['ci']],row['j'],row[den],'up' if row['side']==1 else 'down') for row in rr if row[den]>=minimum]
            table[(family,anchor,direction)]=sorted(candidates,key=lambda x:(-Fraction(x[1],x[2]),x[0]))
    for file in (path/'pairs').glob('*.json'):
        for row in read(file).get('candidates',[]):
            key=(row['anchor'],row['anchor_direction'])
            if key in directional and row['n_full']:
                directional[key].append((row['partner'],row['hits_full'],row['n_full'],row['partner_direction']))
    for (a,d),rows in directional.items():
        table[('directional',a,d)]=sorted(rows,key=lambda x:(-Fraction(x[1],x[2]),x[0]))
    return table


def interval_series(raw,symbol,meta,last):
    file=raw/'series'/f'{symbol}.csv'
    if not file.exists() or meta.get('input_invalid'):
        return {}
    with file.open() as f:
        prices={row['date']:float(row['close']) for row in csv.DictReader(f) if '2005-01-01'<=row['date']<=last}
    days=sorted(prices); gap=meta.get('backfill_gap')
    declared=set()
    if isinstance(gap,list) and len(gap)==2:
        after=next((x for x in days if x>gap[1]),None)
        if after and after!=days[0]: declared.add(after)
    incomplete=meta.get('incomplete_history') or meta.get('missing_source_blocks') or meta.get('unfetched_months') or (
        meta.get('upstream_stale') and 'incomplete' in str(meta.get('error','')).lower())
    result={}
    for d0,d1 in pairwise(days):
        if d1 in declared or (incomplete and (date.fromisoformat(d1)-date.fromisoformat(d0)).days>25):
            continue
        x,y=prices[d0],prices[d1]
        if meta.get('unit') in ('bp','bps') or meta.get('asset_class')=='rates':
            value=y-x
        elif x>0 and y>0:
            value=y/x-1
        else:
            continue
        if np.isfinite(value): result[(d0,d1)]=value
    return result


def all_correlations(cache,metadata,as_of):
    symbols=sorted(metadata)
    series={}
    for sym in symbols:
        fp=cache/'metadata'/f'{sym}.json'
        private=read(fp) if fp.exists() else {}
        series[sym]=interval_series(cache,sym,{**private,**metadata[sym]},as_of)
    dates={pair for s in series.values() for pair in s}
    index={p:i for i,p in enumerate(sorted(dates))}
    values=np.zeros((len(dates),len(symbols)))
    masks=np.zeros_like(values)
    for j,sym in enumerate(symbols):
        for d,v in series[sym].items():
            values[index[d],j]=v
            masks[index[d],j]=1
    # Six pairwise sums give Pearson r on the joint mask. This is independent of
    # the production implementation's Pandas correlation routine and alignment.
    n=masks.T@masks; sums=values.T@masks; squares=(values**2).T@masks
    with np.errstate(divide='ignore',invalid='ignore'):
        covariance=values.T@values-sums*sums.T/n
        ss=squares-sums**2/n
        rho=covariance/np.sqrt(ss*ss.T)
    return {(a,b):(int(n[i,j]),float(rho[i,j]) if np.isfinite(rho[i,j]) and n[i,j]>=2 else None)
            for (i,a),(j,b) in combinations(enumerate(symbols),2)}


def tags(a,b,cols,curve,n,rho):
    pair={a,b}; reasons=set()
    # Metadata excludes metal symbols and the DXY index from currency decomposition.
    if all(cols[x]['asset_class'].lower()=='fx' and len(x)==6 for x in pair):
        x,y=(a[:3],a[3:]),(b[:3],b[3:])
        if x[0]==y[0] or x[1]==y[1]: reasons.add('FX_SHARED_SIDE')
        normalize=lambda leg:set('RMB' if c in ('CNY','CNH') else c for c in leg)
        if {'CNY','CNH'}<=set(x+y) and normalize(x)==normalize(y): reasons.add('CNY_CNH_EQUIVALENT')
    if pair in ({'GLD','XAUUSD'},{'USO','WTI'}): reasons.add('ETF_FUTURE_UNDERLYING')
    if 'DXY' in pair and bool(pair & {'EURUSD','USDEUR'}): reasons.add('DXY_MAJORITY_COMPONENT')
    if rho is not None:
        if abs(rho)>.8: reasons.add('ABS_DAILY_CORR_GT_080')
        if a in curve and b in curve and curve[a][0]==curve[b][0] and abs(curve[a][1]-curve[b][1])==2 and rho>.9:
            reasons.add('SAME_CURVE_2_STEPS')
    return reasons


def curve_positions(cols):
    curves={}
    for s,r in cols.items():
        m=re.fullmatch(r'([A-Z]{2})([1-9]\d*)Y',s)
        if m and r['unit']=='bp': curves.setdefault(m[1],[]).append((int(m[2]),s))
    return {s:(country,i) for country,tenors in curves.items() for i,(_,s) in enumerate(sorted(tenors))}


def unpack_codes(newidx):
    related=newidx['related']['pairs']
    return {tuple(k.split('__')):set(v) for k,v in related.items()}


def verify(old,new,cache,ui):
    prev,current=read(old/'hybrid.json'),read(new/'hybrid.json')
    cols={r['symbol']:r for r in current['universe']}; curve=curve_positions(cols)
    known=unpack_codes(current); relations=all_correlations(cache,cols,current['as_of']); expected={}
    prior=prev.get('related',{}).get('pairs',{})
    # On days without enough returns, the live policy retains prior measured correlation flags.
    for (a,b),(n,rho) in relations.items():
        checks=tags(a,b,cols,curve,n,rho)
        if rho is None: checks.update(set(prior.get(f'{a}__{b}',[])) & {'ABS_DAILY_CORR_GT_080','SAME_CURVE_2_STEPS'})
        expected[a,b]=checks
    rows=[]
    def emit(test,good,**kw): rows.append(dict(test=test,status='PASS' if good else 'FAIL',**kw))
    mismatches=[key for key in sorted(expected.keys() | known.keys()) if expected.get(key,set())!=known.get(key,set()) or key not in expected]
    emit('mechanical_map_validator',not mismatches,details=f'All {len(expected)} unordered pairs checked from private history and instrument identity. {len(known)} excluded, {len(mismatches)} code mismatches.')
    for pair in mismatches:
        emit('map_code_mismatch',False,anchor=pair[0],partner=pair[1],independent_reasons='|'.join(sorted(expected.get(pair,set()))),published_reasons='|'.join(sorted(known.get(pair,set()))))
    ranked=snapshot_rankings(old)
    showed=read(ui)
    if 'rankings' in showed: showed=showed['rankings']
    audited=0; hidden=0
    for (view,a,d),old_rows in ranked.items():
        selected=old_rows[:20]
        assert len(selected)==20, f'A43 {view} supplied fewer than 20 ranks for {a}/{d}'
        if view=='directional':
            published_top=[row['partner'] for row in prev['best_partners'] if row['anchor']==a and row['anchor_direction']==d]
            reconstructed_top=[row[0] for row in selected[:len(published_top)]]
            emit('prior_directional_reconstruction',reconstructed_top==published_top and len(published_top)>0,
                 view=view,anchor=a,direction=d,details=f'{len(published_top)} published A43 ranks cross-checked against pinned individual pair shards before extension to rank 20.')
            current_rows={r['partner'] for r in current['best_partners'] if r['anchor']==a and r['anchor_direction']==d}
            all_rows={r['partner'] for r in current['best_partners_related'] if r['anchor']==a and r['anchor_direction']==d}
        else:
            screen=showed[f'{a}_{d}_{view}']
            current_rows=set(screen['visible'])
            all_rows=set(screen['shown_related'])
            if not current_rows or not all_rows:
                raise ValueError(f'The DOM did not supply complete {view} default and related results for {a}/{d}.')
            flagged_visible={b for b in current_rows if expected[tuple(sorted((a,b)))]}
            expected_visible={b for b in all_rows if not expected[tuple(sorted((a,b)))]}
            unexpected=(current_rows ^ expected_visible) | flagged_visible
            emit('scanner_all_rendered_rows',not unexpected,view=view,anchor=a,direction=d,
                 details=f'{len(all_rows)} candidates with Show related, {len(current_rows)} visible with filter active, {len(flagged_visible)} flagged survivors and {len(unexpected)} membership mismatches.')
        found=0; leaked=0
        for i,(b,hits,denom,partner_direction) in enumerate(selected,1):
            key=tuple(sorted((a,b))); codes=expected[key]; published=known.get(key,set()); n,rho=relations[key]
            is_visible=b in current_rows
            is_shown=b in all_rows
            good=codes==published and not (codes and is_visible)
            found+=bool(codes);leaked+=bool(codes and is_visible)
            emit('legacy_top20_membership',good,view=view,anchor=a,direction=d,partner=b,partner_direction=partner_direction,prior_rank=i,prior_hits=hits,prior_n=denom,prior_score=round(hits/denom,8),
                 paired_daily_intervals=n,rho=round(rho,8) if rho is not None else '',
                 independent_reasons='|'.join(sorted(codes)),published_reasons='|'.join(sorted(published)),
                 appears_in_default=is_visible,appears_with_related=is_shown,
                 details='Cash-move scanner with historical window denominator.' if view=='co' else 'Conditional scanner with anchor-hit denominator.' if view=='cond' else 'Volatility-strike A43 table, reconstructed beyond its displayed top 15.')
        emit('legacy_top20_group',leaked==0,view=view,anchor=a,direction=d,details=f'{found} mechanical among 20 former ranks. {leaked} leaked into default.')
        audited+=len(selected); hidden+=found
    # All available public non-mechanical summaries: each published pair must be unrelated.
    outputs=[('directional_best',current['best_partners']),('directional_unusual',current['unusual_now'])]
    if (new/'evolving.json').is_file():
        ev=read(new/'evolving.json'); outputs.extend((f'evolving_{k}',ev[k]) for k in ('strengthening','breaking_down'))
        for f in (new/'evolving/ranks').glob('*.json'):
            rr=read(f)['unrelated']; outputs.extend((f'{f.stem}_{k}',vv) for k,vv in rr.items())
    if (new/'implied.json').is_file():
        implied=read(new/'implied.json')
        outputs.extend((f'implied_{key}',implied[key]) for key in ('top','top_abs'))
    for name,records in outputs:
        listed_pairs=[(row.get('a',row.get('anchor')),row.get('b',row.get('partner'))) for row in records]
        leaks=[(a,b) for a,b in listed_pairs if expected[tuple(sorted((a,b)))]]
        emit('publication_list_exclusions',not leaks,view=name,details=f'{len(records)} visible rows, {len(leaks)} flagged by independent formulas.')
    emit('legacy_top20_totals',not any(r['status']=='FAIL' for r in rows),details=f'{audited} old rank entries across {len(ANCHORS)} directional anchors and {len(FAMILIES)} tables; {hidden} mechanical entries (rank entries, not unique pairs).')
    return rows


def summary(rows):
    members=[row for row in rows if row['test']=='legacy_top20_membership']
    removed=[row for row in members if row['independent_reasons']]
    unique={tuple(sorted((row['anchor'],row['partner']))) for row in removed}
    totals=[]
    for code,label in (('co','Co-Movers'),('cond','Conditional'),('directional','directional strike table')):
        subset=[row for row in members if row['view']==code]
        mechanical=sum(bool(row['independent_reasons']) for row in subset)
        totals.append(f'{label} {mechanical}/{len(subset)}')
    leaked=sum(bool(row['appears_in_default']) for row in removed)
    rendered=sum(row['test']=='scanner_all_rendered_rows' for row in rows)
    lists=sum(row['test']=='publication_list_exclusions' for row in rows)
    map_check=next(row['details'] for row in rows if row['test']=='mechanical_map_validator')
    return (
        f"{map_check}\n\n"
        f"Among the {len(members)} former top-twenty entries, {len(removed)} represent a mechanical "
        f"pair ({len(unique)} distinct unordered pairs). By screen, {', '.join(totals)}. "
        f"{leaked} flagged entries survive the corresponding default filter. "
        f"The check also compared all eligible scanner candidates in {rendered} actual rendered tables "
        f"with and without Show related, and audited {lists} published ranking lists.\n"
    )


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--previous',type=Path,required=True,help='Pinned A43 branch root')
    p.add_argument('--current',type=Path,required=True,help='New A44 branch root')
    p.add_argument('--cache',type=Path,required=True,help='Matching private date/close and metadata cache')
    p.add_argument('--ui',type=Path,required=True,help='Actual rendered eight-anchor visible/show-related sets from integration test')
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--summary',type=Path,help='Optional human-readable summary')
    args=p.parse_args();rows=verify(args.previous,args.current,args.cache,args.ui)
    with args.output.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=COLUMNS,lineterminator='\n');w.writeheader();w.writerows(rows)
    if args.summary:
        args.summary.write_text(summary(rows))
    print(rows[-1]['details']);print(f"{sum(r['status']=='FAIL' for r in rows)} failed checks.")
    if any(r['status']=='FAIL' for r in rows):raise SystemExit(1)

if __name__=='__main__':main()
