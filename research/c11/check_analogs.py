"""Recheck displayed matches against native chart searches on prior-week prefixes."""
import argparse
from datetime import date, timedelta
import json
from pathlib import Path

import numpy as np
import pandas as pd

from analogs import packed, paths, publish


def check(folder):
    publish.verify(folder)
    doc = json.loads((folder / "attention.json").read_bytes())
    print(doc["built_at"], doc["count"], "flagged")
    for row in doc["rows"]:
        symbol, x = row["id"], row["x"]
        book = json.loads((folder / "assets" / (symbol + ".json")).read_bytes())["data"]
        unit, = book["units"]
        dates = publish.dates(book["dates"])
        levels = packed.decode(book["history"], symbol, unit, len(dates))
        live = book["groups"]["120"]["vol"]["60"]["refs"]
        current = [p for p, _, _ in live]
        assert str(dates[-1]) == row["obs_date"]
        assert max(current) + 60 < len(dates) - 1 - 120

        # Independent of the weekly shortcut. Run the full original chart
        # engine up to the last session available one calendar week earlier.
        if "prior_date" in x:
            target = date.fromisoformat(row["obs_date"]) - timedelta(days=7)
            frame = pd.DataFrame({symbol: levels}, index=dates).loc[:str(target)]
            assert str(frame.index[-1].date()) == x["prior_date"]
            old = paths.daily(frame, {symbol: unit})["groups"]["120"]["vol"]["60"]["refs"]
            prior = [p for p, _, _ in old]
            assert len(set(current) - set(prior)) == x["changed_dates"]
            added = [str(dates[p]) for p in current if min(abs(p - j) for j in prior) >= 30]
            assert added == x["new_dates"]
        if x["metric"] == "turnover":
            assert x["value"] == len(x["new_dates"])
        elif x["metric"] == "distance":
            assert x["value"] == round(live[0][1], 6)
        else:
            paths_ahead = []
            for p in current:
                line = levels[p + 1:p + 61] - levels[p]
                if unit == "%":
                    line *= 100 / abs(levels[p])
                paths_ahead.append(line / book["traces"][str(p)]["legs"][0]["sigma"])
            rms = np.sqrt(np.mean(np.var(paths_ahead, axis=0)))
            # Chart sigma is stored before quantisation of the rebased histories.
            np.testing.assert_allclose(rms, x["value"], rtol=2e-5, atol=1e-6)
        print(row["obs_date"], row["label"], row["score"], row["pctl"], row["reason"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edition", required=True, type=Path)
    check(parser.parse_args().edition)
