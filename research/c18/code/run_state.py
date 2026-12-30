#!/usr/bin/env python3
"""Print a dated C18 ladder using the committed offline feature panel."""
import argparse
import re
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
    parser.add_argument("--window",default="W1b",help="W1, W1b, W2, pre:N / post:N or a window schedule CSV")
    parser.add_argument("--sessions",type=int,help="query length for an external schedule")
    parser.add_argument("--units",choices=["percent","change"],default="percent",
                        help="use change for signed level series such as yields")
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
        if args.window not in RULES or args.drivers or args.invert or args.sessions is not None or args.units!="percent":
            parser.error("Pass a date,close CSV for a custom rule, orientation or extended drivers")
        from panel import drivers
        if args.date not in drivers().index or args.date.year<=2005:
            parser.error("Use a supplied driver close from 2006 onwards, or extend with a custom target and --drivers")
        if not drivers().at[args.date,"rv_"+name]>0:
            parser.error("The requested target lacks entry risk on this date")
        p = make(args.window,args.date)
    else:
        if not Path(args.target).is_file():
            parser.error("No such target file or saved series")
        name = "custom"
        if (args.window not in RULES and not Path(args.window).is_file()
                and not re.fullmatch(r"(pre|post):([1-9]|1[0-5])",args.window)):
            parser.error("Use a named rule, pre:N or post:N (1–15), or a schedule CSV")
        try:
            p = custom_panel(args.target,args.window,args.date,args.drivers,args.invert,args.units,args.sessions)
        except (KeyError,ValueError,FileNotFoundError,AssertionError) as exc:
            parser.error(str(exc))
    _,_,mask,_ = p.search()
    t = ladder(p,mask,args.draws,family=args.family,focus=[name])
    if args.units=="change":
        t.rename(columns=lambda k:k.replace("_pct","_change"),inplace=True)
    if args.csv:
        t.to_csv(sys.stdout,index=False,float_format="%.9g")
        return
    target = name if name!="custom" else Path(args.target).name
    direction = "USD weaker" if name!="custom" else "negative target move after any inversion"
    print(target,args.window,args.family,"as of",args.date.date(),"/",p.h,"sessions")
    print("Lower means",direction+". First touches use",t.touch_clock.iloc[0],"paths.")
    print("Selection uses annual anchors. The current state is provisional until entry.")
    cols = "stage p p_l p_u delta lo_first hi_first median_pct median_change mean_em dates turns years".split()
    print(t[[k for k in cols if k in t]].to_string(index=False,float_format=lambda x:f"{x:.4f}"))


if __name__ == "__main__":
    main()
