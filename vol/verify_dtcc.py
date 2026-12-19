"""Independent Black inversion directly from CFTC public dissemination CSVs.

For the three liquid USD pairs, reconstruct same-report/execution-day forwards,
standalone European premiums, completed-hour spot and forward delta. Compare
daily one-month ATM medians and counts with the production private IV table.
This verifier does not import the production parser, pricer or aggregation.
"""
from __future__ import annotations
import argparse, bisect, csv, gzip, io, json, math, re, zipfile
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from statistics import median
from scipy.optimize import brentq
from scipy.special import ndtr

PAIRS=("EURUSD","USDJPY","AUDUSD")
EMPTY={"","N/A","NA","NULL","NOT AVAILABLE"}


def number(text):
    try:x=float(text.replace(",",""))
    except (ValueError,AttributeError):return None
    return x if x>0 and math.isfinite(x) else None


def currencies(s):
    s=re.sub(r"[\s/-]","",s.upper())
    return (s[:3],s[3:]) if len(s)==6 and s.isalpha() else ()


def package_field(x, notation,spread=False):
    if x.upper() in EMPTY|{"NONE","NOT APPLICABLE"}:return False
    x=x.replace(",","")
    invalid={"1":{"99999.9999999999999"},"3":{"9.9999999999"},"4":{"99999"} if spread else set()}
    return x not in invalid.get(notation,{"99999.9999999999999","9.9999999999"})


def orient(raw,basis,pair,amounts,spot,forward):
    k=number(raw)
    if k is None:return None
    if k==1:return 1.
    rev=1/k
    orientation="".join(currencies(basis))
    value=k if orientation==pair else rev if orientation==pair[3:]+pair[:3] else None
    by_ccy={}
    for currency,n in amounts:
        if n:by_ccy.setdefault(currency,n)
    if pair[:3] in by_ccy and pair[3:] in by_ccy:
        ratio=by_ccy[pair[3:]]/by_ccy[pair[:3]]
        match=[v for v in (k,rev) if abs(math.log(v/ratio))<=.02]
        if len(match)==1:return match[0]
    if forward and value and abs(math.log(value/spot))>1 and abs(math.log(1/(value*spot)))<=.10:return None
    return value


def private_bars(path):
    def read_one(filename):
        with gzip.open(filename,"rt") if str(filename).endswith("gz") else open(filename) as f:
            return json.load(f)
    path=Path(path)
    if path.is_dir():
        table={p:read_one(path/(p+".json.gz")) for p in PAIRS}
    else:
        table=read_one(path)
    return {p:sorted((int(k),v) for k,v in table[p].items()) for p in PAIRS}



def invert(option,forward):
    k,dt,sgn,cost=option
    if forward<=0 or cost<=max(0.,sgn*(forward-k)):return None
    root=math.sqrt(dt/365.)
    def metrics(sigma):
        width=sigma*root
        d1=math.log(forward/k)/width+width/2
        d2=d1-width
        return sgn*(forward*ndtr(sgn*d1)-k*ndtr(sgn*d2)),ndtr(sgn*d1)
    lo=.005;hi=1.5
    if not (metrics(lo)[0]<=cost<=metrics(hi)[0]):return None
    iv=brentq(lambda v:metrics(v)[0]-cost,lo,hi,xtol=2e-13)
    return iv,metrics(iv)[1]


def from_report(archive,bars,*,wing_samples=None):
    cutoff=date.fromisoformat(re.search(r"(\d{4}_\d\d_\d\d)",Path(archive).name)[1].replace("_","-"))
    points=defaultdict(list);options=[];seen=set()
    clock={pair:[int(ts) for ts,v in seq] for pair,seq in bars.items()}
    with zipfile.ZipFile(archive) as z:
        name=next(n for n in z.namelist() if n.lower().endswith(".csv"))
        with io.TextIOWrapper(z.open(name),encoding="utf-8-sig",newline="") as f:
            reader=csv.reader(f)
            header=[x.lower().strip() for x in next(reader)]
            for raw in reader:
                if len(raw)!=len(header) or raw[2] not in ("NEWT","NEW") or raw[3] not in ("TRAD","TRADE"):continue
                row=dict(zip(header,raw))
                def field(k):return row.get(k,"").strip()
                ts=field('execution timestamp')
                if ts[:10]!=str(cutoff):continue
                sideccy=[field(k).upper() for k in ('call currency','put currency','notional currency-leg 1','notional currency-leg 2')]
                all_ccy={c for c in sideccy if c not in EMPTY}
                for label in ('strike price currency/currency pair','exchange rate basis','upi underlier name'):
                    all_ccy.update(currencies(field(label)))
                pair=next((p for p in PAIRS if all_ccy=={p[:3],p[3:]}),None)
                if not pair:continue
                uid=raw[0]
                if not uid or uid in seen:continue
                product=(field('product name')+" "+field('upi fisn')).upper().replace("_"," ").replace("-"," ")
                if re.search(r'BARRIER|DIGITAL|BINARY|BASKET|PACKAGE|STRADDLE|STRANGLE|COLLAR|KNOCK|TOUCH|ACCU|TAR[NF]|NSTD|NON STANDARD|VARIANCE|VOLATILITY|SWAP',product):continue
                is_ndo=bool(re.search(r'\bNDO\b|ND OPT|NON DELIVERABLE (?:FX )?OPT',product))
                option=is_ndo or bool(re.search(r'\bVANILLA\b|\bO VAN\b',product))
                forward=not option and bool(re.search(r'\b(?:FORWARD|FWD|NDF)\b',product)) and 'OPTION' not in product and '/O ' not in product
                if not option and not forward:continue
                if field('package indicator').upper() not in ("","N","NO","FALSE","0"):continue
                if (field('package identifier') or field('package transaction identifier')).upper() not in EMPTY:continue
                if any(package_field(field('package transaction '+k),field('package transaction '+k+' notation'),k=='spread')
                       for k in ('price','spread')):continue
                try: expiry=date.fromisoformat(field('expiration date')[:10]);timestamp=datetime.fromisoformat(ts.replace("Z","+00:00")).timestamp()
                except ValueError:continue
                days=(expiry-cutoff).days
                if option and not 20<=days<=40 or forward and not 0<=days<=215:continue
                labels=('call amount','put amount','notional amount-leg 1','notional amount-leg 2')
                nums=[field(k) for k in labels]
                amounts=list(zip(sideccy,map(number,nums)))
                if option:
                    if any(v.endswith("+") for v in nums):continue
                    style=field('option style').upper();ex=field('first exercise date')[:10]
                    if style not in ('EURO','EUROPEAN') and not (style in EMPTY and
                        (ex==str(expiry) or is_ndo and not ex)):continue
                i=bisect.bisect_right(clock[pair],timestamp)-1
                if i<0 or timestamp-clock[pair][i]>7200:continue
                s=bars[pair][i][1]
                if forward:
                    raw_px=field('exchange rate')
                    if raw_px.replace(",","") in ('99999.9999999999999','999999999999.99999'):continue
                    fwd=orient(raw_px,field('exchange rate basis'),pair,amounts,s,True)
                    if fwd:points[(pair,days)].append((timestamp,fwd-s));seen.add(uid)
                    continue
                basis=field('strike price currency/currency pair')
                if not currencies(basis):basis=field("exchange rate basis")
                k=orient(field('strike price'),basis,pair,amounts,s,False)
                if not k or abs(math.log(k/s))>.10:continue
                call,put=sideccy[:2];lhs,rhs=pair[:3],pair[3:]
                if call in (lhs,'') and put in (rhs,'') and (call or put):sgn=1
                elif call in (rhs,'') and put in (lhs,'') and (call or put):sgn=-1
                else:continue
                denom=next((v for cc,v in amounts if cc==lhs and v),None)
                if not denom:denom=next((v/k for cc,v in amounts if cc==rhs and v),None)
                prem=number(field('option premium amount')); denom_ccy=field('option premium currency')
                if not prem or not denom or denom_ccy not in (lhs,rhs):continue
                cost=prem/denom*(s if denom_ccy==lhs else 1.)
                seen.add(uid);options.append((pair,s,timestamp,(k,days,sgn,cost),uid))
    samples=defaultdict(list)
    for p,s,ts,desc,uid in options:
        pts=[v for d in range(desc[1]-5,desc[1]+6) for when,v in points[p,d] if when<=ts]
        res=invert(desc,s+(median(pts) if len(pts)>=3 else 0.))
        if res is not None and .35<=res[1]<=.65:samples[p].append((res[0],uid))
        if wing_samples is not None and res is not None and .20<=round(res[1],6)<=.30:
            # Private, independent Brent-solver sample. Never include in the CSV.
            wing_samples.append((p, desc[1], len(pts)>=3, res[0]*100, desc[2]*res[1]))
    return {p:dict(pair=p,date=str(cutoff),count=len(values),iv=median(v for v,i in values),
                   file=Path(archive).name) for p,values in samples.items()}


def main():
    import concurrent.futures
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archives",type=Path,required=True);cli.add_argument("--bars",type=Path,required=True)
    cli.add_argument("--out",type=Path,required=True)
    args=cli.parse_args()
    bars=private_bars(args.bars)
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        results=list(pool.map(lambda f:from_report(f,bars),sorted(args.archives.glob("*FOREX*.zip"))))
    with args.out.open("w",newline="") as out:
        w=csv.DictWriter(out,("pair","date","count","iv","file"),lineterminator="\n");w.writeheader()
        w.writerows(r for bundle in results for r in bundle.values())

if __name__=="__main__": main()
