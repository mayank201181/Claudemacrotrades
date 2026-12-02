"""Run the dashboard against local market data, including arbitrary private closes."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys
import pandas as pd

from .dashboard import dumps, scan, scan_source
from .dashboard_options import DashboardOptions
from .legacy import Leg
from .sources import DirectorySource, asset_catalog


def read_wide(path: Path) -> pd.DataFrame:
    df=pd.read_parquet(path) if path.suffix.lower() in {".parquet",".pq"} else pd.read_csv(path)
    if "date" in df:
        df=df.set_index("date")
    if df.index.name!="date" and not isinstance(df.index,pd.DatetimeIndex):
        raise ValueError(f"{path} must contain a date column or date index")
    df.index=pd.to_datetime(df.index)
    return df.sort_index()


def main(argv: list[str]|None=None) -> int:
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--prices","--source-dir",dest="prices",required=True,type=Path,
                   help="Directory of per-series CSV/Parquet or wide date-indexed price file")
    p.add_argument("--anchor",required=True)
    p.add_argument("--direction",choices=["above","below"],required=True)
    p.add_argument("--move",type=float,required=True,help="Nonnegative percent or bp strike")
    p.add_argument("--tenor",type=int,required=True,help="Number of common trading sessions")
    p.add_argument("--years","--lookback",dest="years",type=int,default=5)
    p.add_argument("--as-of",help="Last INCLUDED observation date; default latest supplied date")
    p.add_argument("--target",type=float,help="Optional target marginal HR as fraction")
    p.add_argument("--scanner",choices=["both","conditional","comovers"],default="both")
    p.add_argument("--candidates",help="Comma-separated asset IDs; default complete source universe")
    p.add_argument("--rate-assets",help="Comma-separated yield/curve IDs in percent levels, additive to metadata")
    p.add_argument("--metadata",type=Path,help="Optional metadata.csv override when reading a wide price file")
    p.add_argument("--rates",type=Path,help="Wide annual funding-rate percentages by currency and availability date")
    p.add_argument("--fixings",type=Path,help="Wide daily FX quotes at one stated common fixing")
    p.add_argument("--quote-mode",choices=["provided","snapshot"],default="provided")
    p.add_argument("--calibration",choices=["legacy","walk_forward"],default="legacy")
    p.add_argument("--strike",choices=["spot","forward"],default="spot")
    p.add_argument("--clocks",choices=["date","matched"],default="date")
    p.add_argument("--inference",choices=["wilson","block","nonoverlap"],default="wilson")
    p.add_argument("--bh",action="store_true")
    p.add_argument("--placebo",action="store_true")
    p.add_argument("--draws",type=int,default=500)
    p.add_argument("--seed",type=int,default=20261202)
    p.add_argument("--include-years",action="store_true",help="Add calendar-year detail to every row")
    p.add_argument("--json",action="store_true",help="Emit compact JSON (default output format)")
    p.add_argument("--compact",action="store_true",help="Emit a dashboard projection with one active estimate per candidate and table")
    p.add_argument("--output","-o",type=Path,help="Write JSON to file; default stdout")
    args=p.parse_args(argv)
    def split_arg(value):
        return [s.strip() for s in value.split(",") if s.strip()] if value is not None else None
    rates=set(split_arg(args.rate_assets) or [])
    try:
        options=DashboardOptions(calibration=args.calibration,strike=args.strike,clocks=args.clocks,
                                 inference=args.inference,bh=args.bh,placebo=args.placebo,
                                 seed=args.seed,draws=args.draws)
        extra=dict(scanner=args.scanner,candidates=split_arg(args.candidates),target=args.target,
                   rate_assets=rates,options=options,rate_panel=read_wide(args.rates) if args.rates else None,
                   fixing_panel=read_wide(args.fixings) if args.fixings else None,quote_mode=args.quote_mode,
                   include_years=args.include_years)
        anchor=Leg(args.anchor,args.direction,args.move,args.anchor in rates)
        if args.prices.is_dir():
            if args.metadata:
                raise ValueError("Put directory metadata in metadata.csv or metadata.parquet")
            result=scan_source(DirectorySource(args.prices),anchor,args.tenor,args.years,args.as_of,**extra)
        else:
            wide=read_wide(args.prices)
            if args.metadata:
                meta=pd.read_csv(args.metadata,keep_default_na=False).set_index("asset")
            else:
                meta=asset_catalog().set_index("id")[["asset_class"]].reindex(wide.columns)
            result=scan(wide,anchor,args.tenor,args.years,args.as_of,metadata=meta,**extra)
        if args.compact:
            from .compact import compact
            result=compact(result)
        payload=dumps(result)+"\n"
        if args.output:
            args.output.write_text(payload,encoding="utf8")
        else:
            sys.stdout.write(payload)
    except (ValueError,OSError,KeyError) as exc:
        p.exit(2,f"hps: {exc}\n")
    return 0


if __name__=="__main__":
    sys.exit(main())
