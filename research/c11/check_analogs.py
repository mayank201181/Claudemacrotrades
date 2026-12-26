"""Recheck displayed matches against native chart searches on prior-week prefixes."""
import argparse
from datetime import date, timedelta
import json
from pathlib import Path

import numpy as np
import pandas as pd

from analogs import packed, paths, publish


def check_history(frame, unit, row, live):
    """Verify the baseline by re-running native matching through each weekly cutoff."""
    key = row["x"]["metric"]
    history, old = [], []
    for w in range(157, -1, -1):
        date_end = frame.index[-1] - pd.Timedelta(weeks=w)
        prefix = frame.loc[:date_end]
        refs = []
        distance = dispersion = turnover = agreement = None
        if len(prefix) > 300 and date_end - prefix.index[-1] < pd.Timedelta(days=7):
            tape = paths.Tape.make(prefix, {row["id"]: unit})
            if not w:
                refs = [p for p, _, _ in live]
                distance = live[0][1]
            else:
                d = tape.distances([120])
                if 120 in d:
                    gap = np.where(tape.headroom(120) >= 60, d[120][:, 0], np.inf)
                    refs = paths.best(gap).tolist()
                    if len(refs) == 5:
                        distance = gap[refs[0]]
            if len(refs) == 5:
                moves = [tape.multiplier[i, 0] * (tape.values[i+1:i+61, 0] - tape.values[i, 0]) for i in refs]
                dispersion = np.sqrt(np.mean(np.var(moves, axis=0)))
                end = np.array([m[-1] for m in moves])
                agreement = abs(end.mean()) / dispersion if dispersion > 1e-9 else None
                if not w and key == "agreement":
                    assert (end > 0).all() if row["x"]["up"] else (end < 0).all()
                if len(old) == 5:
                    turnover = sum(min(abs(i-j) for j in old) >= 30 for i in refs)
        if w < 157:
            history.append(dict(distance=distance, dispersion=dispersion, turnover=turnover, agreement=agreement)[key])
        old = refs
    values = pd.Series(history, dtype=float)
    h, value = values.iloc[:-1], values.iloc[-1]
    assert row["x"]["n"] == h.count()
    assert abs(row["x"]["value"] - value) < 1e-6
    assert abs(row["x"]["median"] - h.median()) < 1e-6
    midrank = 100 * ((h < value).sum() + .5 * (h == value).sum()) / h.count()
    assert abs(row["pctl"] - midrank) < .00501
    for lag, field in [(1, "chg_1w_sd"), (4, "chg_1m_sd")]:
        sd = h.diff(lag).std()
        change = values.diff(lag).iloc[-1]
        if sd > 0 and np.isfinite(change):
            assert abs(row[field] - change / sd) < .000501
        else:
            assert row[field] is None


def check(folder, full):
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
        full_frame = pd.DataFrame({symbol: levels}, index=dates)
        if full:
            check_history(full_frame, unit, row, live)

        # Independent of the weekly shortcut. Run the full original chart
        # engine up to the last session available one calendar week earlier.
        if "prior_date" in x:
            target = date.fromisoformat(row["obs_date"]) - timedelta(days=7)
            frame = full_frame.loc[:str(target)]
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
            spread = x["spread"] if x["metric"] == "agreement" else x["value"]
            np.testing.assert_allclose(rms, spread, rtol=2e-5, atol=1e-6)
            if x["metric"] == "agreement":
                end = np.array([p[-1] for p in paths_ahead])
                assert (end > 0).all() if x["up"] else (end < 0).all()
                np.testing.assert_allclose([abs(end.mean()) / rms, np.median(end)], [x["value"], x["move"]], rtol=4e-5, atol=1e-5)
        print(row["obs_date"], row["label"], row["score"], row["pctl"], row["reason"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edition", required=True, type=Path)
    parser.add_argument("--full", action="store_true", help="Recheck every prior week for each displayed asset")
    args = parser.parse_args()
    check(args.edition, args.full)
