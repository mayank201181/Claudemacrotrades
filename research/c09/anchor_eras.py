"""Split the three predeclared discovery event clocks for retrospective grading."""
from __future__ import annotations

import pandas as pd

from protocol import HERE, SPEC
from detail import definition, profile, rate_summary, ERAS


def build():
    anchors = pd.read_csv(HERE / "anchor_neighbours.csv").query("dimension == 'anchor'")
    rows = []
    for r in anchors.sort_values("lead").itertuples():
        d = definition(int(r.value))
        source, iso, _, market, event, sign = SPEC[r.lead]
        assert (d.signal.name, d.side, d.confirm, d.window, d.state) == (source, sign, None, 1, "all")
        assert (d.target.economy, d.target.mode, d.target.instrument, d.target.event) == (
            iso, "event", market, event)
        p = profile(d)
        for era in ("all", *ERAS):
            rates = rate_summary(p, era)
            if era == "all":
                assert abs(rates["lift_pp"] - r.measured_median) < 1e-7
            rows.append(dict(lead=r.lead, cell=d.cell, start=d.start.date(), era=era, **rates))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    build().to_csv(HERE / "anchor_eras.csv", index=False, float_format="%.15g")
