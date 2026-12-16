"""Check index units. Only contract descriptors are printed."""
from pathlib import Path
import sys
import requests
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from snapshot import get

doc = get("cftc","cftc.json")
date = doc["meta"]["report_date"]
for dataset in ("6dca-aqww", "gpe5-46if"):
    url = f"https://publicreporting.cftc.gov/resource/{dataset}.json"
    request = requests.get(url,params={"report_date_as_yyyy_mm_dd":f"{date}T00:00:00.000","$limit":1000},
                           headers={"User-Agent":"MacroDesk/C06"},timeout=50)
    if not request.ok:
        print(dataset,"source_blocked",request.status_code)
        continue
    print(dataset,date)
    for item in request.json():
        if any(word in item["market_and_exchange_names"].upper() for word in ("NIKKEI","CONSOLIDATED","BRENT")):
            print(item["cftc_contract_market_code"],item["market_and_exchange_names"],item.get("contract_units"))
