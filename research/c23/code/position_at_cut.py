"""Distinguish relative rank from outright signed net contracts on 24 December."""
from hashlib import sha256
import json
import pandas as pd

from panel import ROOT, WORK, ASOF
from positioning import parse, DATE, CODE, LONG, SHORT, CACHE


def snapshot():
    inputs = pd.read_csv(ROOT/"cftc_sources.csv", dtype={"contract": str})
    raw = CACHE.read_bytes()
    assert (inputs.sha256 == sha256(raw).hexdigest()).all()
    data = parse(raw).set_index([CODE, DATE])
    latest = json.loads((WORK/"latest.json").read_text())
    out = []
    for rec in inputs.itertuples():
        x = latest.get(rec.market)
        if not x or x["cftc_rank"] is None:
            continue
        assert x["date"] == ASOF and x["cftc_position_date"] < x["cftc_release"] <= ASOF
        row = data.loc[rec.contract, x["cftc_position_date"]]
        net = int(row[LONG] - row[SHORT])
        out.append(dict(market=rec.market, source="CFTC Legacy futures only", start_year=rec.first_position[:4],
                        contract=rec.contract, as_of=ASOF, position=x["cftc_position_date"], release=x["cftc_release"],
                        net_noncommercial_contracts=net, quote_sign=rec.sign,
                        quote_rank=x["cftc_rank"], weeks=x["cftc_weeks"], timing=x["cftc_timing"]))
    pd.DataFrame(out).to_csv(ROOT/"position_at_cut.csv", index=False, float_format="%.9g")


if __name__ == "__main__":
    snapshot()
