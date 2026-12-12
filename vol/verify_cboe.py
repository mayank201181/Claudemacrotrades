"""Independently read official history CSVs and compare publisher closes with the released coverage."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import datetime
from decimal import Decimal
import io
import json
from pathlib import Path
from urllib.request import Request, urlopen

FIELDS = ("section","test","status","index","symbol","field","expected","actual","source","details",
          "source_date","actual_date","difference","tolerance")
BASE = "https://cdn-api.cboe.com/api/global/us_indices/daily_prices/{}_History.csv"


def verify(row, as_of, percent):
    ticker=row["index"]
    url=BASE.format(ticker)
    check=dict(section="c",test="official_cboe_history_last_close",status="UNAVAILABLE",index=ticker,
               symbol=row["symbol"],field="closing annual volatility (%)",source=url,
               actual_date=row.get("last_date"),tolerance="0.000001")
    actual=Decimal(str(row["last_iv"]))*(1 if percent else 100) if row.get("last_iv") is not None else None
    check["actual"]=f"{actual:.6f}" if actual is not None else ""
    for attempt in range(2):
        try:
            req=Request(url, headers={"User-Agent":"Mozilla/5.0", "Cache-Control":"no-cache"})
            with urlopen(req, timeout=25) as response:
                records=csv.reader(io.StringIO(response.read(5_000_000).decode("utf-8-sig")))
                header=[col.upper().strip() for col in next(records)]
                date_column=header.index("DATE")
                close_column=header.index("CLOSE" if "CLOSE" in header else ticker)
                latest=None
                for values in records:
                    stamp=datetime.strptime(values[date_column],"%m/%d/%Y").date().isoformat()
                    cell=values[close_column].strip()
                    if stamp>as_of or not cell or cell.upper() in {"NAN","N/A","NA","."}:
                        continue
                    close=Decimal(cell)
                    if not close.is_finite() or close<=0:continue
                    if latest is None or stamp>latest[0]:latest=stamp,close
                if latest is None:raise ValueError("missing observations")
            stamp,close=latest
            delta=actual-close if actual is not None else None
            good=row.get("last_date")==stamp and delta is not None and abs(delta)<=Decimal(check["tolerance"])
            check.update(status="PASS" if good else "FAIL",source_date=stamp,expected=str(close),
                         difference=f"{delta:.8f}" if delta is not None else "",
                         details=f"Independent live retrieval from Cboe’s historical download service, separate host and Decimal parser. Native {row['calendar_days']}-calendar-day {ticker}.")
            break
        except (OSError,ValueError,UnicodeError,ArithmeticError) as exc:
            check["details"]=f"Independent public download did not produce a usable record ({type(exc).__name__})."
    return check


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--publication",required=True,type=Path,help="vol.json, or fractional pre-publication coverage list")
    ap.add_argument("--as-of",required=True)
    ap.add_argument("--output",required=True,type=Path)
    args=ap.parse_args()
    doc=json.loads(args.publication.read_bytes())
    rows=doc["cboe"] if isinstance(doc,dict) else doc
    if isinstance(rows,dict):rows=rows.get("indices",rows.get("rows",rows.get("series")))
    if not rows:
        raise SystemExit("No Cboe series supplied for verification")
    if isinstance(doc, dict):
        # Full releases must enumerate every contract. Explicit pre-publication
        # lists can still request an independent check of just a subset.
        if not __package__:
            import sys
            sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from vol.cboe import INDICES
        if sorted(r["index"] for r in rows) != sorted(spec.ticker for spec in INDICES):
            raise SystemExit("Incomplete or duplicate Cboe index set")
    with ThreadPoolExecutor(max_workers=10) as pool:
        result=list(pool.map(lambda r:verify(r,args.as_of,isinstance(doc,dict)),rows))
    with args.output.open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=FIELDS,lineterminator="\n");writer.writeheader();writer.writerows(result)
    print(f"{sum(r['status']=='PASS' for r in result)}/{len(result)} publisher last dates and closing values matched.")
    if any(r['status']!='PASS' for r in result):raise SystemExit(1)

if __name__=="__main__":
    main()
