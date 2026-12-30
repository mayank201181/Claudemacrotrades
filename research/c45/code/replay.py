"""Recompute the published C45 analyses in a scratch copy and check every output byte.

No download, repository write outside research/c45 or dependency on a local bar cache.
Pass --in-place only when explicitly regenerating the derived reports.
"""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]
STEPS=[
    ("euro_validate",),("score",),("cascade",),("triggers",),("evidence",),("denominator",),
    ("robust",),("survey_risk",),("scorecard",),("markets",),("market_checks","--report"),("pricing",),
    ("brief",),("figures",),("check",)
]


def bundle(base):
    for p in base.iterdir():
        if p.name.startswith("."):continue
        if p.is_file():yield p.relative_to(base)
        elif p.name in {"code","tables","inputs","figures"}:
            for f in p.iterdir():
                if f.is_file() and not f.name.startswith("."):yield f.relative_to(base)


def run(base,partial):
    env={**os.environ,"PYTHONDONTWRITEBYTECODE":"1","OPENBLAS_NUM_THREADS":"1","PYTHONHASHSEED":"28"}
    for step,*args in STEPS:
        print(f"Replaying {step}",flush=True)
        if partial and step=="check":args.append("--data-only")
        subprocess.run([sys.executable,"-B","-u",str(base/"code"/(step+".py")),*args],
                       cwd=base,env=env,check=True)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--in-place",action="store_true",help="regenerate in the source directory")
    ap.add_argument("--data-only",action="store_true",help="skip document link checks")
    args=ap.parse_args()
    if args.in_place:
        run(ROOT,args.data_only)
        return
    (ROOT/".cache").mkdir(exist_ok=True)
    # Load neither the user's untracked scratch files nor cached raw downloads.
    picks={p for p in bundle(ROOT) if p.suffix in (".py",".md",".json",".csv",".svg",".txt")}
    with TemporaryDirectory(dir=ROOT/".cache",prefix="offline-") as temp:
        dest=Path(temp)/"research"/"c45"
        for p in picks:
            (dest/p).parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(ROOT/p,dest/p)
        for label in ("astra_tasks/C45_europe_asia_leans_2026-12-27.md",
                      "astra_tasks/C19_ism_surprise_lean_2026-12-26.md",
                      "astra_tasks/C20_week_ahead_leans_2026-12-26.md",
                      "countries/calendar.csv","seasonality/moves_feeds.py"):
            src=ROOT.parents[1]/label
            if src.exists():
                out=dest.parents[1]/label
                out.parent.mkdir(exist_ok=True)
                shutil.copyfile(src,out)
        run(dest,args.data_only)
        compared=set(bundle(dest))
        changed=[str(p) for p in sorted(picks|compared)
                 if p not in picks or p not in compared or digest(ROOT/p)!=digest(dest/p)]
        if changed:raise SystemExit("Byte differences in "+" ".join(changed))
        print(f"Offline build matches the supplied bundle ({len(compared)} files, including source inputs).")


if __name__=="__main__":
    main()
