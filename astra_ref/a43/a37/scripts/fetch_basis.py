"""Download comparison histories. Re-run from package root with PYTHONPATH=."""
from __future__ import annotations
import io
import zipfile
import concurrent.futures
import urllib.request
from pathlib import Path
import pandas as pd
from hps.basis import CURRENCIES

START = "2005-01-01"
END = "2026-12-01"
BASE = Path(__file__).resolve().parents[1]
DATA = BASE / "data"
CACHE = BASE.parent / ".a37_basis_cache"
ECB = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip"
BOE = ("https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?"
       "csv.x=yes&Datefrom=01/Jan/2015&Dateto=01/Dec/2026&"
       "SeriesCodes=XUDLJYD,XUDLSFD,XUDLADD,XUDLCDD,XUDLUSS&CSVF=TN&UsingCodes=Y&VPD=Y&VFD=N")
BOE_CROSS_CODES = "XUDLJYS,XUDLSFS,XUDLADS,XUDLCDS,XUDLNDS,XUDLNDD"
BOE_CROSS = BOE.replace("XUDLJYD,XUDLSFD,XUDLADD,XUDLCDD,XUDLUSS", BOE_CROSS_CODES)
BOE_EUR = BOE.replace("XUDLJYD,XUDLSFD,XUDLADD,XUDLCDD,XUDLUSS","XUDLERD,XUDLERS")
B_INFO = "https://www.bankofengland.co.uk/statistics/details/further-details-about-spot-exchange-rates-data"
E_INFO = "https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html"
CODES = {"USD":"US","EUR":"EZ","JPY":"JP","CHF":"CH","CAD":"CA","NOK":"NO","SEK":"SE","GBP":"GB","AUD":"AU","NZD":"NZ","MXN":"MX","BRL":"BR","ZAR":"ZA","SGD":"SG","THB":"TH","INR":"IN","KRW":"KR","PHP":"PH","IDR":"ID","TWD":"TW","TRY":"TR","HUF":"HU"}
DAILY = {"USD":"DFF","GBP":"IUDSOIA","EUR":"ECBDFR"}
FX = "EURUSD GBPUSD AUDUSD NZDUSD USDCAD USDJPY USDCHF USDSEK USDNOK USDCNH USDMXN USDBRL USDZAR USDSGD USDTHB USDINR USDKRW USDPHP USDIDR USDTWD USDTRY USDHUF EURJPY EURGBP EURAUD EURNZD EURCHF EURCAD EURSEK EURNOK GBPJPY GBPAUD GBPNZD GBPCHF GBPCAD AUDJPY AUDNZD AUDCAD AUDCHF NZDJPY NZDCAD NZDCHF CADJPY CADCHF CHFJPY NOKJPY SEKJPY NOKSEK EURCNH EURMXN EURBRL EURZAR EURSGD EURKRW EURINR GBPSGD GBPZAR AUDSGD AUDCNH SGDJPY SGDCNH EURHUF".split()

def get(url: str, filename: str) -> bytes:
    path = CACHE / filename
    if not path.exists():
        err = None
        for _ in range(2):
            try:
                req = urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0 (compatible; macro research)"})
                with urllib.request.urlopen(req, timeout=25) as resp:
                    raw = resp.read()
                path.write_bytes(raw)
                break
            except (OSError, ValueError) as exc:
                err = exc
        else:
            raise RuntimeError(str(err))
    return path.read_bytes()

def fetch_rate(ccy):
    geography = CODES[ccy]
    options = []
    if ccy in DAILY:
        desc = "ECB deposit facility policy rate" if ccy == "EUR" else "daily realized overnight rate"
        options.append((DAILY[ccy],desc,"daily"))
    for code, desc in [(f"IRSTCI01{geography}M156N","OECD monthly average overnight call/interbank rate"),
                       (f"IR3TIB01{geography}M156N","OECD monthly average three-month interbank rate"),
                       (f"INTMMR{geography}M193N","IMF monthly money market rate")]:
        options.append((code,desc,"monthly"))
    # Select one source for each currency. Do not splice in a superior vintage after the audit.
    log = []
    calendar = pd.date_range(START,END)
    best = None
    for code, desc, freq in options:
        url = "https://fred.stlouisfed.org/graph/fredgraph.csv?id="+code
        try:
            fr = pd.read_csv(io.BytesIO(get(url,code+".csv")),index_col=0,parse_dates=True)[code].dropna()
            fr = pd.to_numeric(fr, errors="coerce").dropna().sort_index()
            fr = fr.loc["2004":END]
            if fr.empty:
                raise ValueError("no usable dates")
            available = fr.copy()
            if freq=="daily":
                available.index += pd.offsets.BDay(2)
                max_age = "7D"
                embargo = "two business days after observation; seven-day availability-age ceiling"
            else:
                available.index = available.index.to_period('M').to_timestamp() + pd.DateOffset(months=3)
                max_age = "45D"
                embargo = "first day three months after reference month start; 45-day availability-age ceiling"
            available = available[~available.index.duplicated(keep="last")]
            daily = available.reindex(calendar,method="ffill",tolerance=pd.Timedelta(max_age))
            rec = dict(asset=ccy,component="funding",series=code,url=url,provider="FRED",status="CANDIDATE",detail=desc+"; "+embargo,first=fr.index.min().date(),last=fr.index.max().date(),rows=len(fr))
            log.append(rec)
            if best is None or daily.loc["2015":].count() > best[0]:
                best = (daily.loc["2015":].count(),daily,rec)
            if fr.index.max() >= pd.Timestamp(END)-pd.Timedelta(days=180) and fr.index.min()<=pd.Timestamp("2015-01-01"):
                break
        except Exception as exc:
            log.append(dict(asset=ccy,component="funding",series=code,url=url,provider="FRED",status="FAILED",detail=str(exc),first="",last="",rows=0))
    if best is None:
        return ccy,pd.Series(index=calendar,dtype=float),log
    best[2]["status"]="USED"
    return ccy,best[1],log

def write(table, path):
    table.to_csv(path,index_label="date",date_format="%Y-%m-%d",float_format="%.12g")

def main():
    DATA.mkdir(exist_ok=True); CACHE.mkdir(exist_ok=True)
    log = []
    from zipfile import ZipFile
    with ZipFile(io.BytesIO(get(ECB,"eur.zip"))) as z:
        raw = pd.read_csv(z.open("eurofxref-hist.csv"),index_col="Date",parse_dates=True).sort_index()
    raw = raw.loc[START:END]
    raw.columns = raw.columns.str.strip()
    raw["EUR"] = 1.0
    ecb_cols = {p:raw[p[3:]] / raw[p[:3]] for p in FX if p[3:] in raw.columns and p[:3] in raw.columns}
    frame = pd.DataFrame(ecb_cols)
    write(frame,DATA/"ecb_aligned.csv")
    native = sorted((set(raw.columns) & CURRENCIES)-{"EUR"})
    write(raw[native],DATA/"ecb_rates_by_currency.csv")
    for pair in sorted(ecb_cols):
        s=ecb_cols[pair].dropna()
        log.append(dict(asset=pair,component="same_time_fx",series=pair,url=ECB,provider="ECB",status="USED",detail="Directly published pair reference level when base EUR; otherwise triangulated from common ECB observation procedure. "+E_INFO,first=s.index.min().date(),last=s.index.max().date(),rows=len(s)))
    try:
        raw_boe = pd.read_csv(io.BytesIO(get(BOE,"london.csv")),index_col="DATE",parse_dates=True)
        raw_eur = pd.read_csv(io.BytesIO(get(BOE_EUR,"london_eur.csv")),index_col="DATE",parse_dates=True)
        frame = pd.DataFrame({"USDJPY":raw_boe.XUDLJYD,"USDCHF":raw_boe.XUDLSFD,"AUDUSD":1/raw_boe.XUDLADD,"EURUSD":1/raw_eur.XUDLERD,"GBPUSD":raw_boe.XUDLUSS})
        write(frame,DATA/"boe_london.csv")
        log.append(dict(asset="EURUSD,EURGBP",component="alternate_fx_fix",series="XUDLERD,XUDLERS",url=BOE_EUR,provider="BoE",status="USED",detail="Invert EUR per USD and EUR per GBP. UK Parliament 2016 reports approx 4pm for historic observations (https://researchbriefings.files.parliament.uk/documents/LLN-2016-0058/LLN-2016-0058.pdf); contemporary row-by-row exact time unverified. "+B_INFO,first=raw_eur.index.min().date(),last=raw_eur.index.max().date(),rows=len(raw_eur)))
        log.append(dict(asset="USDJPY,USDCHF,AUDUSD,GBPUSD",component="alternate_fx_fix",series="XUDLJYD,XUDLSFD,XUDLADD,XUDLUSS",url=BOE,provider="BoE",status="USED",detail="London late afternoon, exact timestamp unverified; XUDLADD inverted. "+B_INFO,first=frame.index.min().date(),last=frame.index.max().date(),rows=len(frame)))
    except Exception as exc:
        log.append(dict(asset="5 London pairs",component="alternate_fx_fix",series="",url=BOE,provider="BoE",status="FAILED",detail=str(exc),first="",last="",rows=0))
    try:
        raw_cross = pd.read_csv(io.BytesIO(get(BOE_CROSS,"london_cross.csv")),index_col="DATE",parse_dates=True)
        component = pd.DataFrame({
            "GBPJPY":raw_cross["XUDLJYS"], "GBPAUD":raw_cross["XUDLADS"],
            "GBPCHF":raw_cross["XUDLSFS"], "EURGBP":1/raw_eur["XUDLERS"], "GBPNZD":raw_cross["XUDLNDS"]})
        synthetic = pd.DataFrame({
            "GBPJPY":raw_boe["XUDLJYD"], "GBPAUD":raw_boe["XUDLADD"],
            "GBPCHF":raw_boe["XUDLSFD"], "GBPNZD":raw_cross["XUDLNDD"]
        }).multiply(raw_boe["XUDLUSS"],axis=0)
        synthetic["EURGBP"] = 1/(raw_eur["XUDLERD"]*raw_boe["XUDLUSS"])
        write(component,DATA/"boe_direct.csv")
        write(synthetic,DATA/"boe_triangle.csv")
        log.append(dict(asset="GBPJPY,GBPAUD,GBPCHF,EURGBP,GBPNZD",component="same_source_direct_cross",series=BOE_CROSS_CODES,url=BOE_CROSS,provider="BoE",status="USED",detail="Five published sterling pairs vs same-date BoE USD legs. Per-pair vendor construction may be triangular; no tick-level provenance. "+B_INFO,first=component.index.min().date(),last=component.index.max().date(),rows=len(component)))
    except Exception as exc:
        log.append(dict(asset="5 London crosses",component="same_source_direct_cross",series=BOE_CROSS_CODES,url=BOE_CROSS,provider="BoE",status="FAILED",detail=str(exc),first="",last="",rows=0))
    calendar = pd.date_range(START,END)
    rates = pd.DataFrame(index=calendar)
    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
        for currency,s,items in pool.map(fetch_rate,CODES):
            rates[currency]=s; log.extend(items)
    rates["CNH"] = float("nan")
    log.append(dict(asset="CNH",component="funding",series="",url="https://fred.stlouisfed.org/",provider="FRED",status="UNAVAILABLE",detail="Offshore CNH term funding unavailable; onshore CNY explicitly excluded",first="",last="",rows=0))
    write(rates,DATA/"rates.csv")
    pd.DataFrame(log).to_csv(BASE/"basis_sources.csv",index=False)
    print(rates.loc["2015":].count().to_string())
    print(pd.DataFrame(log).query("component=='funding' and status=='USED'")[["asset","series","first","last"]].to_string(index=False))

if __name__=="__main__":
    main()
