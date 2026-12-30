"""Refresh private inputs, derive outcomes, audit and install one complete publication."""
from __future__ import annotations

import argparse
import csv
from datetime import date, datetime, timezone, timedelta
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import tempfile
import time

from hybrid.daily import completed_date, require_current
from . import cboe, engine, publish


def load_json(path, default=None):
    return json.loads(path.read_text()) if path.is_file() else default


def generation(directory, index, brief):
    h=hashlib.sha256()
    for payload in (index,brief):
        h.update(json.dumps(payload,sort_keys=True,separators=(',',':'),allow_nan=False).encode())
    paths=sorted(directory.rglob('*.json'))
    for path in paths:
        h.update(path.relative_to(directory).as_posix().encode())
        h.update(path.read_bytes())
    key=h.hexdigest()[:20]
    for path in paths:
        doc=load_json(path); doc['build_id']=key
        engine.dump(path,doc)
    for name,payload in [('vol',index),('brief',brief)]:
        engine.dump(directory/(name+'.json'),dict(payload,build_id=key))
    engine.dump(directory/'site/vercel.json',{'git':{'deploymentEnabled':False}})


def optional_fx_options(index, mix):
    """Preflight both public copies. Preserve ATM and all existing rows on failure."""
    try:
        from .fx_options import build, digest
        from .audit import BRIEF_LIMIT, INDEX_LIMIT, catalog
        doc = build(mix, index['universe'], datetime.now(timezone.utc))
        candidate = dict(index, fx_options=doc, brief=dict(index['brief'], fx_options=digest(doc)))
        for item, limit in ((candidate, INDEX_LIMIT), (candidate['brief'], BRIEF_LIMIT)):
            packed = json.dumps(item, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()
            if item is candidate:
                catalog(json.loads(packed))
            if len(packed) + 64 > limit:  # allow the generation stamp and newline
                raise ValueError('Oversize option snapshot')
        index['fx_options'] = doc
        index['brief']['fx_options'] = candidate['brief']['fx_options']
    except Exception as exc:
        print(f"::warning::Vol FX options omitted ({type(exc).__name__})", flush=True)


def optional_attention(stage, samples, previous):
    """Omit the entire sidecar on failure. Never reuse yesterday's as today's."""
    path = stage / 'attention.json'
    try:
        from .attention import build
        from .audit import attention_report
        engine.dump(path, build(stage, samples, previous))
        attention_report(path, load_json(stage / 'vol.json'))
    except Exception as exc:
        path.unlink(missing_ok=True)
        print(f"::warning::Vol attention omitted ({type(exc).__name__})", flush=True)


def optional_maps(stage, private, metadata, fx, known_on, mix):
    """Build after the core audit. A failed map never carries or blocks Vol."""
    for name in ('maps.json', 'maps5.json'):
        path = stage / name
        try:
            from .maps import build
            from .maps_audit import report
            index = load_json(stage / 'vol.json')
            doc = build(private, metadata, fx, index['as_of'], known_on, index['build_id'],
                        mix=mix, five_day=name == 'maps5.json')
            # Audit outside the publication tree, then install atomically.
            candidate = stage.parent / 'candidate' / name
            engine.dump(candidate, doc)
            report(candidate, index)
            candidate.replace(path)
        except Exception as exc:
            path.unlink(missing_ok=True)
            print(f"::warning::Vol {name} omitted ({type(exc).__name__})", flush=True)


def rebuild_hybrid_if_needed(directory, as_of, budget):
    from hybrid.collect import collect
    from .sources import ny_generation_ready
    if ny_generation_ready(directory, as_of):
        return 'restored'
    collect(directory,as_of,deadline=time.monotonic()+budget)
    if not ny_generation_ready(directory, as_of):
        raise ValueError("Hybrid refresh did not complete the matching private NY FX generation")
    return 'refreshed'


def run(cache,hybrid_cache,previous,out,as_of,workers,offline=False,timing=None,audit_path=None):
    from . import sources, dtcc
    from .audit import audit
    from .print_mix import PrintMix
    from .views import write_views
    if previous and (previous/'vol.json').is_file() and load_json(previous/'vol.json')['as_of']>as_of:
        raise ValueError('Previous publication has a later as-of date')
    t0=time.monotonic(); stages={}
    def stamp(label):
        stages[label]=round(time.monotonic()-t0,3)
        print(label,stages[label],flush=True)
    private=cache/'vol'
    private.mkdir(parents=True,exist_ok=True)
    hstatus='offline' if offline else rebuild_hybrid_if_needed(hybrid_cache,as_of,150)
    stamp('hybrid_ready_s')
    if offline:
        metadata=sources.offline_catalog(private, as_of)
    else:
        metadata=sources.refresh(private,as_of,hybrid_cache=hybrid_cache)
        require_current(metadata, as_of, "vol")
        engine.dump(private/'catalog.json',metadata)
    stamp('market_ready_s')
    marks,cb_rows=cboe.fetch(cache,as_of,refresh=not offline)
    state_path=private/'dtcc_status_public.json'
    if offline:
        cvr=load_json(state_path,{})
    else:
        cvr=dtcc.refresh(cache,as_of,budget=210,workers=2)
        cvr={k:cvr[k] for k in ('rows','source_days','expected_days','first_report','last_report',
                                'remaining_backfill','complete','empty_reports','errors') if k in cvr}
        engine.dump(state_path,cvr)
    ivs=publish.cboe_rows(marks,cb_rows)
    fxfile=private/'iv/fx_dtcc.csv'
    routes=dtcc.configure()
    fx=[]
    if fxfile.is_file():
        with fxfile.open(newline='') as f:
            fx=[r for r in csv.DictReader(f) if r['date']<=as_of and dtcc.routable(r['symbol'],routes)]
        ivs.extend(fx)
    long_bucket=[r for r in fx if int(r['tenor'])==252]
    cvr.update(quote_pairs=len({r['symbol'] for r in fx}),pooled_rows=sum(int(r['pool_sessions'])>1 for r in fx),
               first_iv_date=min((r['date'] for r in fx),default=None),last_iv_date=max((r['date'] for r in fx),default=None),
               long_forward_prints=sum(int(r['n_forward']) for r in long_bucket),
               long_prints=sum(int(r['n']) for r in long_bucket))
    stamp('iv_ready_s')
    # An explicit historic as-of only uses reports available by the next morning.
    known_on=min(datetime.now(timezone.utc).date(),date.fromisoformat(as_of)+timedelta(days=1)).isoformat()
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='vol-build-',dir=out.parent) as temp:
        stage=Path(temp)/'publication'
        samples={}
        result=engine.build(private,metadata,ivs,as_of,stage,workers=workers,previous=previous,known_on=known_on,
                            attention_samples=samples)
        stamp('statistics_ready_s')
        mix=PrintMix(private,fx,as_of,known_on,routes)
        universe,coverage,brief=publish.brief_and_coverage(stage,metadata,result,as_of,previous=previous,samples=mix)
        if not coverage['with_outcome']:raise ValueError('No completed window was available for publication')
        extra=write_views(stage,metadata,result)
        idx=dict(schema=1,as_of=as_of,fx_history="ny17-v1",universe=universe,coverage=coverage,cboe=publish.public_cboe(cb_rows),
                 dtcc=cvr,brief=brief,**extra)
        optional_fx_options(idx, mix)
        generation(stage,idx,brief)
        optional_attention(stage,samples,previous)
        stamp('attention_ready_s')
        checked=audit(stage)
        if audit_path: engine.dump(audit_path,checked)
        stamp('audited_s')
        optional_maps(stage, private, metadata, fx, known_on, mix)
        stamp('maps_ready_s')
        # Both renames are on one filesystem. Restore the old output if install fails.
        old=Path(temp)/'old'
        if out.exists(): out.rename(old)
        try: stage.rename(out)
        except OSError:
            if old.exists():old.rename(out)
            raise
    elapsed=round(time.monotonic()-t0,3)
    stats=dict(platform=platform.platform(),python=platform.python_version(),as_of=as_of,
               known_on=known_on,mode='offline' if offline else 'live',hybrid_inputs=hstatus,
               total_s=elapsed,**stages,workers=workers,series=len(universe),fx_iv_rows=len(fx),
               cboe_native_series=len(cb_rows))
    if timing:engine.dump(timing,stats)
    print(json.dumps(stats),flush=True)
    return stats


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cache',type=Path,required=True,help='Private history root. Never place this under --out.')
    p.add_argument('--hybrid-cache',type=Path,required=True)
    p.add_argument('--previous',type=Path)
    p.add_argument('--out',type=Path,default=Path('out'))
    p.add_argument('--as-of',default=completed_date())
    p.add_argument('--workers',type=int,default=3)
    p.add_argument('--offline',action='store_true')
    p.add_argument('--timing',type=Path)
    p.add_argument('--audit-path',type=Path)
    a=p.parse_args()
    for directory in (a.cache,a.hybrid_cache,a.previous):
        if directory and (directory.resolve()==a.out.resolve() or directory.resolve() in a.out.resolve().parents or
                          a.out.resolve() in directory.resolve().parents):
            raise SystemExit('Output, previous publication and private history must occupy separate directories')
    run(a.cache,a.hybrid_cache,a.previous,a.out,a.as_of,max(1,a.workers),a.offline,a.timing,a.audit_path)
