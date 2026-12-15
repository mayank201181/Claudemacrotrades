"""Identify official credit series and inspect supplied public-history inventories."""
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile
from datetime import datetime, timezone
import argparse
import hashlib
import json
import re
import requests
import pandas as pd

FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id="
H15 = "https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip"
FED = "https://www.federalreserve.gov/"
ALTERNATIVES = {
    "feds_hy": FED+"econresdata/notes/feds-notes/2014/financial-stability-monitoring-accessible-20140804.html",
    "feds_hy_text": FED+"econresdata/notes/feds-notes/2014/financial-stability-monitoring-20140804.html",
    "feds_license": FED+"disclaimer.htm",
    "h15_qa": FED+"Releases/h15/h15_technical_qa.htm",
    "ebp": FED+"econres/notes/feds-notes/files/ebp_csv.csv",
}
IDS = ["BAMLC0A0CM", "BAMLH0A0HYM2", "DBAA", "DAAA", "BAA10Y", "BAA10YM", "BAA", "AAA"]


def archive(folder):
    folder.mkdir(parents=True, exist_ok=True)
    for name,url in [(i,FRED+i) for i in IDS]+[("h15",H15)]+list(ALTERNATIVES.items()):
        p = folder / name
        if not p.with_suffix(".json").is_file():
            r = requests.get(url, timeout=40, allow_redirects=False)
            p.write_bytes(r.content)
            rec=dict(url=url,sha256=hashlib.sha256(r.content).hexdigest(),status=r.status_code,
                     fetched_utc=datetime.now(timezone.utc).isoformat())
            p.with_suffix(".json").write_text(json.dumps(rec,sort_keys=True))
        rec=json.loads(p.with_suffix(".json").read_text())
        assert rec["url"]==url and rec["sha256"]==hashlib.sha256(p.read_bytes()).hexdigest()
        print(name,rec["status"],p.stat().st_size,repr(p.read_bytes()[:70]),flush=True)
        if rec["status"] in (401,403,429):
            break


def inspect(folder,stage):
    with ZipFile(folder/'h15') as z, z.open("H15_data.xml") as source:
        for _,node in ET.iterparse(source):
            if not node.tag.endswith("}Series"):
                continue
            sid = node.get("SERIES_NAME")
            if any(term in sid for term in ("BAA","AAA","RIFLGFCY10","RIFLGFCY20","RIFLGFCY30","RIFLGFY10")):
                dates=[x.get('TIME_PERIOD') for x in node.findall('{*}Obs') if x.get('OBS_STATUS')=='A']
                print(sid,dates[0],dates[-1],len(dates))
            node.clear()
    for path in stage.iterdir():
        if path.suffix==".dta":
            print(path.name,pd.read_stata(path,convert_categoricals=False).columns.tolist())
        elif path.suffix in (".xls",".xlsx"):
            print(path.name,pd.ExcelFile(path).sheet_names[:75])
        else:
            print(path.name)


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("raw",type=Path)
    p.add_argument("stage",type=Path)
    p.add_argument("--fetch",action="store_true")
    args=p.parse_args()
    if args.fetch:
        archive(args.raw/"probe")
    inspect(args.raw/"probe",args.stage)
