"""Ex-date cash distributions for equity carry controls. No prices published."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from time import sleep
from urllib.parse import urlencode

import requests

from inputs import OUT, WORK
from book import export

FUNDS = {"SPX": "SPY", "NDX": "QQQ", "SOX": "SOXX", "N225": "EWJ",
         "KOSPI": "EWY", "TAIEX": "EWT", "HSI": "EWH", "HSCEI": "FXI"}


def fetch():
    raw = WORK / "raw" / "distributions"
    raw.mkdir(parents=True, exist_ok=True)
    meta = []
    for s, ticker in FUNDS.items():
        query = urlencode(dict(period1=915148800, period2=1798156800,
                               interval="1d", events="div,splits"))
        url = "https://query1.finance.yahoo.com/v8/finance/chart/" + ticker + "?" + query
        path = raw / f"{s}.json"
        index = raw / f"{s}.receipt"
        if not path.exists():
            r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"},
                             allow_redirects=False, timeout=45)
            r.raise_for_status()
            obj = r.json()["chart"]["result"][0]
            assert obj["meta"]["symbol"] == ticker
            path.write_bytes(r.content)
            index.write_text(json.dumps(dict(market=s, ticker=ticker, url=url,
                fetched=datetime.now(timezone.utc).isoformat(),
                sha256=hashlib.sha256(r.content).hexdigest(),
                distributions=len(obj["events"]["dividends"]))))
            sleep(1.1)
        item = json.loads(index.read_bytes())
        assert item["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
        meta.append(item)
    export(meta, "equity_carry_sources.csv")


if __name__ == "__main__":
    fetch()
