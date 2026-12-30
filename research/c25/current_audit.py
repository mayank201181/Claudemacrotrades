"""Source audit of FX hits in today.json, without changing the signal or its sample."""
import json

import pandas as pd

from config import CACHE, FX, OUT, scale_floor
from fx import RAW, Receipts, duka, yahoo


def audit(screen):
    all_fx = pd.read_csv(CACHE / "fx" / "bars.csv.gz", parse_dates=["date"])
    cache = Receipts(offline=True)
    rows = []
    for case in screen["signals"]:
        m, t = case["market"], pd.Timestamp(case["date"])
        if m not in FX:
            continue
        original = all_fx.loc[(all_fx.market == m) & (all_fx.date <= t)].tail(23)
        readings = {"Yahoo hourly": yahoo(cache, m)}
        if (RAW / (m + "_bid_0.json")).exists():
            readings["Dukascopy hourly BID"] = duka(cache, m)
        for name, value in readings.items():
            times = original.date
            x = value.reindex(times)
            rec = dict(quote=case["quote"], date=case["date"], study_z=case["z"], source=name,
                       observations=x.close.count(), first=times.iloc[0].date(),
                       active_hours=x.active_hours.iloc[-1], age_hours=x.age_hours.iloc[-1])
            if x.close.count() == 23:
                change = x.close.diff()
                scale = max(1.2533 * change.iloc[1:-1].abs().mean(), scale_floor(m) * x.close.iloc[-2] / 10000)
                rec["single_feed_z"] = change.iloc[-1] / scale
                rec["same_event"] = rec["single_feed_z"] * (1 if case["z"] > 0 else -1) >= 2.
            rows.append(rec)
    return pd.DataFrame(rows)


if __name__ == "__main__":
    result = audit(json.loads((OUT / "today.json").read_text()))
    result.to_csv(OUT / "current_fx_check.csv", index=False, float_format="%.9g")
    print(result.to_string(index=False))
