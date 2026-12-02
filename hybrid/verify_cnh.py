"""Compare the private Dukascopy USD/CNH series to the desk's A41b dated reference file."""
import argparse
import csv
from pathlib import Path
from .cache import read_prices


def audit(cache,basis):
    prices=read_prices(cache,"USDCNH")
    same=[];utc=[];yahoo=[]
    with Path(basis).open(newline="") as src:
        for r in csv.DictReader(src):
            day=r["reference_date"]
            if day not in prices:continue
            if r["comparison"]=="CNH NY17 / Dukascopy CNH NY17":
                same.append(abs(prices[day]-float(r["right"])))
                yahoo.append(abs(prices[day]/float(r["left"])-1)*10000)
            elif r["comparison"]=="Dukascopy CNH UTC / CNY Fed NY12":
                utc.append(abs(prices[day]/float(r["left"])-1)*10000)
    return [dict(check="A41b same-timestamp Dukascopy bid parity",n=len(same),
                 max_abs_error=max(same,default=None),unit="CNH per USD",
                 status="PASS" if same and max(same)<0.000011 else "FAIL"),
            dict(check="A41b UTC-day vs NY-cut divergence",n=len(utc),
                 max_abs_error=max(utc,default=None),unit="bp",status="DESCRIPTIVE"),
            dict(check="A41b independent Yahoo hourly vs Dukascopy 17NY",n=len(yahoo),
                 max_abs_error=max(yahoo,default=None),unit="bp",status="DESCRIPTIVE")]


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cache",type=Path,required=True)
    cli.add_argument("--a41b-basis",type=Path,required=True)
    cli.add_argument("--out",type=Path,required=True)
    args=cli.parse_args()
    values=audit(args.cache,args.a41b_basis)
    with args.out.open("w",newline="") as f:
        writer=csv.DictWriter(f,values[0].keys(),lineterminator="\n")
        writer.writeheader()
        writer.writerows(values)
    raise SystemExit(1 if values[0]["status"]=="FAIL" else 0)
