#!/usr/bin/env python3
"""Print a dated C18 ladder using the committed offline feature panel."""
import argparse
import sys
from pathlib import Path
import os
for k in ["OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"]:
    os.environ[k]="1"

import pandas as pd
from panel import custom_panel, ladder, make
from design import ASSETS, RULES, NBOOT


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target",default="D",help="D, pair, DXY or a CSV with date,close")
    parser.add_argument("--window",default="W1b",help="W1, W1b, W2 or pre:N / post:N for a supplied series")
    parser.add_argument("--date",default="2026-12-24",type=pd.Timestamp,help="completed state close")
    parser.add_argument("--family",choices=["Y","Q","M","any"],default="Y")
    parser.add_argument("--drivers",help="replacement daily driver CSV for an external target")
    parser.add_argument("--invert",action="store_true",help="invert a custom quote before returns")
    parser.add_argument("--draws",default=NBOOT,type=int,help="year resamples, zero for point estimates")
    parser.add_argument("--csv",action="store_true")
    args = parser.parse_args(argv)
    if args.draws<0:
        parser.error("draws must be nonnegative")
    name = args.target.upper()
    if name in ASSETS:
        if args.window not in RULES or args.drivers or args.invert:
            parser.error("Pass a date,close CSV for a custom rule, orientation or extended drivers")
        p = make(args.window,args.date)
    else:
        if not Path(args.target).is_file():
            parser.error("No such target file or saved series")
        name = "custom"
        p = custom_panel(args.target,args.window,args.date,args.drivers,args.invert)
    _,_,mask,_ = p.search()
    t = ladder(p,mask,args.draws,family=args.family,focus=[name])
    if args.csv:
        t.to_csv(sys.stdout,index=False,float_format="%.9g")
        return
    print("Lower means negative target return. First touches use",t.touch_clock.iloc[0],"paths.")
    print("Selection uses annual anchors. The current state is provisional until entry.")
    cols = "stage p p_l p_u delta lo_first hi_first median_pct mean_em dates turns years".split()
    print(t[[k for k in cols if k in t]].to_string(index=False,float_format=lambda x:f"{x:.4f}"))


if __name__ == "__main__":
    main()
