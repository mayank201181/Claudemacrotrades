"""Input checks against tab transforms, clocks and the archive manifest. No market outcomes."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from altdata import core
from alt import SPECS
from alt_inputs import check
from alt_sources import BASE, INDEED_FOLDER, indeed_plan
from snapshots import CACHE, END, ROOT, blob


def audit():
    check()
    inputs = pd.read_csv(CACHE / "alt.csv", parse_dates=["date","available"], float_precision="round_trip")
    links = pd.read_csv(ROOT / "alt_map.csv")
    officials = pd.read_csv(CACHE / "official.csv", parse_dates=["date","available"])
    assert set(inputs.series) == set(links.series) == set(SPECS)
    assert set(officials.series) == set(links.official)
    assert links.loc[links.assignment=="A69","series"].nunique() == 58
    assert links.assignment.eq("A69").sum() == 163
    for frame in (inputs, officials):
        assert frame.notna().all().all()
        assert np.isfinite(frame.value).all()
        assert not frame.duplicated(["series", "date"]).any()
        assert (frame.date <= frame.available).all() and (frame.available <= END).all()
    assert inputs.eligible.eq(1).equals(inputs.vintage.isin(["first", "observed"]))
    assert inputs.available.gt(inputs.date).all()
    for row in links.drop_duplicates("series").itertuples():
        selected = inputs[inputs.series == row.series]
        assert row.n == len(selected) and row.point_in_time_rows == int(selected.eligible.sum())
        if pd.notna(row.launch):
            assert selected.available.min() >= pd.Timestamp(row.launch)
    chart = {v["id"]: v for v in json.loads(blob("alt-data", "alt.json"))["series"]}
    records = []
    for key, f in inputs.groupby("series"):
        spec = SPECS[key]
        v = f.set_index("date").value
        v.index = v.index.date
        tab = pd.DataFrame(chart[key]["hist"]).set_index("d")
        if spec["kind"] == "daily":
            name = "yoy28_adj"
            replay = core.daily(v, holidays=spec.get("params",{}).get("holidays"))
            src = pd.DataFrame(replay["hist"]).set_index("d")[name]
        elif spec["kind"] == "weekly":
            name = "yoy4"
            replay = core.weekly(v, holidays=spec.get("params",{}).get("holidays"))
            src = pd.DataFrame(replay["hist"]).set_index("d")[name]
        else:
            name = "v"
            src = v.set_axis([d.isoformat() for d in v.index])
        match = pd.concat({"source":src,"chart":tab[name]}, axis=1).dropna()
        assert len(match) > 0, key
        same = np.isclose(match.source, match.chart, atol=1e-8, rtol=0)
        # An attribution check. Re-read latest snapshots for the intentionally
        # different vintage series. These never replace the panel observations.
        current = None
        if key.startswith("indeed_"):
            code = spec["country"]
            _, sha = max(indeed_plan(code))
            full = pd.read_csv(INDEED_FOLDER / f"{code}_{sha}.csv")
            current = full[full.variable == "total postings"].set_index("date").indeed_job_postings_index_SA
        elif key in ("claims","wei"):
            code = {"claims":"ICSA", "wei":"WEI"}[key]
            current = pd.read_csv(BASE / f"{code}.csv", na_values=["."]).set_index("observation_date")[code].dropna()
            if key == "claims":
                current.index = pd.to_datetime(current.index).date
                current = pd.DataFrame(core.weekly(current)["hist"]).set_index("d")[name]
        check_n, check_diff = "", ""
        if current is not None:
            aligned = pd.concat({"latest":current,"tab":tab[name]},axis=1).dropna()
            check_n = len(aligned)
            check_diff = int((~np.isclose(aligned.latest,aligned.tab,atol=1e-8,rtol=0)).sum())
        records.append(dict(series=key, tab_field=name, common=len(same), agree=int(same.sum()),
                            differ=int((~same).sum()), revised_common=check_n, revised_differ=check_diff))
    cross = pd.DataFrame(records)
    print(cross[cross.differ > 0].to_string(index=False))
    cross.to_csv(ROOT / "alt_crosscheck.csv", index=False)
    return inputs, links, officials, cross


if __name__ == "__main__":
    audit()
