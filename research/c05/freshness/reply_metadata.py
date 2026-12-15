"""Validate Yahoo interval/instrument labels against the public control cache."""

import json
import sys
import urllib.parse as up
from pathlib import Path

if __name__ == "__main__":
    for path in sorted(Path(sys.argv[1]).glob("*.json")):
        url = json.loads(path.read_bytes())["url"]
        if "finance.yahoo.com" not in url:
            continue
        asked = up.unquote(up.urlsplit(url).path.split("/")[-1])
        obj = json.loads(path.with_suffix("").read_bytes())["chart"]["result"][0]["meta"]
        print(asked, obj["symbol"], obj.get("dataGranularity"), obj["exchangeTimezoneName"])
