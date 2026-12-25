"""In-memory challenge fixtures only. The test never reads prices or real split summaries."""
from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from redteam import Audit, HERE, KEY, TERMS, SPLITS, write_detail


def main():
    audit = Audit(HERE, HERE)
    audit.coverage()
    # Exercise every registered key with unavailable values except the toy
    # cases below. A single positive member of a class cannot confirm itself.
    d = audit.grid.copy()
    cases = ["SPX", "@Equities"]
    chosen = d.asset.isin(cases) & d.variant.eq("ts21") & d.h.eq(5)
    controls = chosen & d.regime.eq("all")
    test = chosen & d.regime.eq("growth_us") & d.bucket.eq("up")
    live = controls | test
    d["n"] = np.where(live, 60, 0)
    d["members"] = live.astype(int)
    for key in TERMS + ["pct_a", "pct_b", "dsr_z", "sr", "n_eff"]:
        d[key] = np.where(live, .5, np.nan)
    d["spa_p"] = d["p_raw"] = d["q"] = d["rw_p"] = 1.
    d["t_stat"] = 0.
    d.loc[live, "ev_gross"] = .55
    d.loc[live, ["delta_atr", "delta_ev", "delta_unit"]] = 0.
    d.loc[live, ["pct_a", "pct_b"]] = 50.
    d.loc[live, "n_eff"] = d.loc[live, "n"]
    d.loc[test, ["pct_a", "pct_b"]] = 99.
    d.loc[test, "atr_mean"] = 1.
    d.loc[test, "delta_atr"] = .5
    data = {s:d.copy() for s in SPLITS}
    labels = audit.grid.copy()
    labels["label"] = np.select([labels.regime.eq("all"), test],
                                ["BASELINE", "WATCH"], default="NO EDGE")
    with TemporaryDirectory() as folder:
        dest = Path(folder)
        labels.to_csv(dest / "labels.csv")
        d.loc[test, KEY].to_csv(dest / "candidates.csv")
        toy = SPLITS[0]
        audit.limits[toy, "SPX", 5] = 60
        d.to_csv(dest / f"cells_{toy}.csv.gz")
        audit.table(dest, toy)
        screen = audit.screening(dest, data)
        report = audit.label_gate(dest, data, screen)
        assert len(report) == 2 and report.gate_match.all()
        write_detail(report, dest / "fixture.csv.gz")
        assert len(pd.read_csv(dest / "fixture.csv.gz")) == 2
        bad = [t for t in audit.checks if t["status"] != "PASS"]
        assert not bad, bad
        # Deliberately break the label. The signal and threshold inputs are
        # unchanged. A count of zero would mean this challenge was vacuous.
        labels.loc[test, "label"] = "PASS"
        labels.to_csv(dest / "labels.csv")
        tamper = audit.label_gate(dest, data, screen)
        assert not tamper.gate_match.any()
        assert any(t["status"] == "FAIL" for t in audit.checks)
        print("Synthetic WATCH cases reproduced, corrupt PASS labels rejected.")


if __name__ == "__main__":
    main()
