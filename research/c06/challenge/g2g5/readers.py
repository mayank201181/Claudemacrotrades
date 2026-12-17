"""Offline desk-pack and input bundle checks. Pass BASE, then G5 or G5 DIGEST to combine in RAM.
Run against the pinned aggregate files from snapshot.py, g2/check.py and g5/check.py.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from statistics import median
from types import ModuleType, SimpleNamespace
from unittest.mock import mock_open, patch

BASE = Path(sys.argv[1]).resolve()
CHECKOUT = Path(sys.argv[2]).resolve() if len(sys.argv)>2 else BASE
CACHE = Path(os.environ["C06_CACHE"])


def module(name):
    path = Path("scripts")/name/(name+".py")
    if len(sys.argv)>3:
        # Independent worktrees edit distinct regions of both readers.
        source = subprocess.check_output(["git","merge-file","-p",CHECKOUT/path,BASE/path,Path(sys.argv[3])/path])
    else:
        source = (CHECKOUT/path).read_bytes()
    mod = ModuleType(name)
    mod.__file__ = str(CHECKOUT/path)
    exec(compile(source,mod.__file__,"exec"),vars(mod))
    return mod


dp, bundle = module("deskpack"), module("bundle")
files = {f"{k}-data/{p}.json":json.loads((CACHE/k/(p+".json")).read_bytes())
         for k,p in [("hybrid","brief"),("hybrid","evolving/corr_shift"),("vol","brief"),("seasonality","meta")]}
vol = files["vol-data/brief.json"]
corr = files["hybrid-data/evolving/corr_shift.json"]
meta = files["seasonality-data/meta.json"]
raw = (CACHE/"seasonality"/"upcoming.json").read_bytes()
meta.setdefault("sha256",{"upcoming.json":hashlib.sha256(raw).hexdigest()})
files["seasonality-data/upcoming.json"] = raw.decode()
cut = date.fromisoformat(vol["as_of"])
today = cut+timedelta(days=1)


def fake(path,**kw):
    if path not in files:
        raise OSError("unavailable in public fixture")
    return files[path]


dp.sgt_today,dp.get,bundle.get = lambda:today,fake,fake


def vol_check():
    info = {"deskpack":Counter(),"bundle":Counter()}
    for mode,counts in info.items():
        # Isolate a synthetic eligibility boundary and force both per-category caps.
        probe = {"as_of":vol["as_of"], "iv_high":[], "travelling_more":[]}
        for i in range(12):
            sym = f"TEST{i:02d}"
            probe["iv_high"].append(dict(vol["iv_high"][0],symbol=sym,n=59+i,reading=sym))
            probe["travelling_more"].append(dict(vol["travelling_more"][0],symbol=f"PATH{i:02d}",sig=i>0))
        with patch.dict(files,{"vol-data/brief.json":probe}):
            cap = []
            if mode=="deskpack":
                dp.vol(today,cap,[])
            else:
                cap = bundle.vol(today)
            for stem in ("TEST","PATH"):
                got = re.findall(stem+r"(\d\d)", "\n".join(cap))
                assert list(map(int,got))==list(range(1,5) if mode=="deskpack" else range(10)), got
            counts["tested_row_cap"] = len(got)
        for k in ("iv_high","iv_low","iv_rv_high","iv_rv_low","travelling_more","travelling_less"):
            travel = k.startswith("travelling")
            chosen = vol[k][:10] if mode=="bundle" else [r for r in vol[k] if (r["sig"] if travel else r["n"]>=60)][:4]
            for row in chosen:
                # Isolate each reading to avoid accidentally matching another row's date or unit.
                doc = {"as_of":vol["as_of"],k:[row]}
                stamp = row["end" if travel else "date"]
                with patch.dict(files,{"vol-data/brief.json":doc}):
                    if mode=="deskpack":
                        lines = []
                        dp.vol(today,lines,[])
                    else:
                        lines = bundle.vol(today)[1:]
                line = next(s for s in lines if row["symbol"] in s)
                counts["selected"] += 1
                counts["own_date_visible"] += stamp in line
                counts["not_file_cut"] += stamp!=vol["as_of"]
                counts["different_cut_undated"] += stamp!=vol["as_of"] and stamp not in line
                counts["older_without_warning"] += stamp<vol["as_of"] and "STALE" not in line
                if travel:
                    counts["ranges"] += 1
                    counts["unit_visible"] += bool(re.search(r"\d\s*(?:%|bp)\s*(?:vs|/|usual)",line))
                    unit = re.escape(row["unit"])
                    counts["unit_on_both_sides"] += bool(re.search(r"\d\s*"+unit+r"\s+vs\s+[\d.]+\s*"+unit,line))
                elif k.startswith("iv_rv_"):
                    counts["ratios"] += 1
                    dates = re.findall(r"\b\d{4}-\d\d-\d\d\b",row["reading"])
                    if dates:
                        assert len(dates)==2 and dates[0]<dates[1]==stamp
                        counts["older_iv"] += 1
                        counts["both_dates_visible"] += all(d in line for d in dates)
                        counts["older_iv_without_warning"] += "STALE" not in line
                        counts["older_iv_by_week"] += (cut-date.fromisoformat(dates[0])).days>=7
    header = next(ln for ln in bundle.hybrid(today) if ln.startswith("### 2e"))
    info["correlation_denominator"] = dict(all_pairs=corr["pairs"],unrelated_significant=corr["significant"],
        mixed_denominator=f"{corr['significant']} significant of {corr['pairs']} pairs" in header,
        explicit_unrelated="unrelated" in header.lower())
    return info


def section_s():
    raw_data = json.loads(raw)
    groups = Counter((s["group"],s["unit"]) for s in meta["series"])
    units = Counter(s["unit"] for s in meta["series"])
    point_hits = 0
    for s in meta["series"]:
        x = raw_data[s["id"]][0][meta["horizons"].index(5)][:3]
        if s["unit"]=="pts" and None not in x and (min(x)>0 or max(x)<0) and abs(median(x))>=.2*s["scale"]:
            point_hits += 1
    stats = []
    for offset in range(3):
        t = date.fromisoformat(meta["entries"][offset])
        caption,rows = dp.seasonality(t+timedelta(days=1))
        if offset==2:
            assert "STALE" in caption and not rows
            continue
        ids = []
        n = 0
        for s in meta["series"]:
            if s["last"]!=meta["asof"] or s["stale"] or s["status"]!="ok":
                continue
            sample = raw_data[s["id"]][offset][meta["horizons"].index(5)]
            block = sample[:5]
            if len(block)<5 or None in block:
                continue
            n += 1
            threshold = 4 if s["unit"]=="bp" else .4
            if not (max(block)<0 or min(block)>0) or abs(sorted(block)[2])/s["scale"]<threshold:
                continue
            prior = [x for x in sample[5:10] if x is not None]
            same = sum(x*block[0]>0 for x in prior)
            ids.append((-len(prior),s["id"],f"{median(block)/s['scale']:+.2f} {s['unit']}",
                        f"{same}/{len(prior)}" if prior else "n/a"))
        assert str(t) in rows[0] and f"{len(ids)}/{n} eligible" in rows[0] and bool(offset)==("STALE" in caption)
        for (_,ident,mid,same),line in zip(sorted(ids)[:6],rows[1:],strict=True):
            assert all(x in line for x in (ident,mid,same,meta["asof"]))
        stats.append(dict(weekday_lag=offset,eligible=n,qualifying=len(ids),printed=len(rows)-1))
    # Check the actual 2g skip logic without accessing a project-files copy.
    spec = SimpleNamespace(loader=SimpleNamespace(exec_module=lambda mod:None))
    with patch.object(bundle.importlib.util,"spec_from_file_location",return_value=spec), \
         patch.object(bundle.importlib.util,"module_from_spec",return_value=dp),patch("builtins.open",mock_open()):
        body = "\n".join(bundle.deskpack())
    assert body.count("S SEASONALITY")==1 and body.index("A ALT DATA")<body.index("S SEASONALITY")<body.index("R DESK")
    assert "2 VOL: see section 2c" in body and "RANGES WIDER THAN USUAL" not in body
    return dict(calendar=stats,withheld_after_one_weekday=True,section_2g_once=True,duplicate_vol_suppressed=True,
                units=units,percent_in_rates_group=groups["Rates","%"],points_in_commodities=groups["Commodities","pts"],
                point_hits_3y_5d_at_02=point_hits)


if __name__=="__main__":
    checks = vol_check()
    if hasattr(dp,"seasonality"):
        checks["seasonality"] = section_s()
    print(json.dumps(checks,sort_keys=True,indent=2))
