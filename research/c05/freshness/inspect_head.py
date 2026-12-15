"""Read public Yahoo cadence, exchange and contract month metadata only."""

import gzip
import json
import sys
from pathlib import Path

if __name__ == "__main__":
    for directory in sorted((Path(sys.argv[1]) / "raw" / "yahoo_overnight").glob("*")):
        file = max(directory.glob("*.gz"))
        result = json.loads(gzip.decompress(file.read_bytes()))["chart"]["result"][0]
        fields = ("exchangeName", "fullExchangeName", "symbol", "dataGranularity", "shortName", "longName")
        print({k: result["meta"].get(k) for k in fields})
