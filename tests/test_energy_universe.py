"""Live energy instruments use separate futures identifiers from the old EIA fixings."""
from datetime import date, datetime, timezone
import json

import numpy as np
import pandas as pd

from hybrid import collect, market_sources, mechanical, scanner
from technicals import feeds
from vol import source_bars, sources


def test_live_energy_contract_identity_and_old_spot_cache_exclusion():
    hybrid = collect.inventory()
    technical = feeds.assets()
    for spot in market_sources.ENERGY:
        future = spot + "_FUT"
        assert spot not in hybrid and spot not in sources.MARKETS
        assert hybrid[future]["asset_class"] == sources.spec(future)["asset_class"] == "commodities"
        assert sources.MARKETS[future][1] == feeds.FUTURES[spot]
        assert future not in technical and spot + "_SPOT" not in technical
        assert technical[spot][0] == "Commodities" and "front future" in technical[spot][1]
    assert mechanical._underlyings(hybrid)["USO"] == "WTI_FUT"


def test_futures_keep_observed_negative_close_and_isolate_percentage_windows(monkeypatch):
    date0 = date(2020, 4, 20)
    stamp = int(datetime(2020, 4, 20, 18, tzinfo=timezone.utc).timestamp())
    raw = {"chart":{"result":[{"timestamp":[stamp], "meta":{"symbol":"CL=F", "exchangeTimezoneName":"America/New_York"},
                             "indicators":{"quote":[{"open":[1.], "low":[-2.], "high":[1.5], "close":[-1.]}]}}]}}
    monkeypatch.setattr(source_bars, "get_bytes", lambda *a, **k: json.dumps(raw).encode())
    bars, meta = source_bars.yahoo("WTI_FUT","CL=F",date0,date0)
    assert bars[str(date0)] == (1.,1.5,-2.,-1.) and "front future" in meta["fixing"]
    idx = pd.to_datetime(["2020-04-17","2020-04-20","2020-04-21"])
    breaks = scanner._coverage_breaks(pd.Series([2.,-1.,2.], index=idx), {"symbol":"WTI_FUT"})
    assert breaks == list(idx[1:].to_numpy("datetime64[D]").astype(np.int64))
