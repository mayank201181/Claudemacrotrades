"""Generate tapes with individually missing ranges and adversarial near-channel prices."""

from collections import Counter
import json

import numpy as np
import pandas as pd

from e2_anomalies import SEED, xframe, flip_distances

RNG = np.random.default_rng(SEED)

records = Counter()
issues = []
for n in (20, 55):
    for missing in (n + 1, n, n - 1, 1, None):
        for yld, signed in ((False, False), (False, True), (True, False)):
            for variant in range(8):
                nobs = 255
                base = (
                    (np.exp(np.cumsum(RNG.normal(scale=0.02, size=nobs))))
                    if not (yld or signed)
                    else np.cumsum(RNG.normal(size=nobs))
                )
                width = np.abs(base) * RNG.uniform(0.01, 0.1, size=nobs)
                panel = xframe(base, width)
                if missing:
                    panel.loc[len(panel) - missing, ["high", "low"]] = np.nan
                else:
                    panel.loc[RNG.random(nobs) < 0.12, ["high", "low"]] = np.nan
                kwargs = dict(signed=signed, yield_rate=yld)
                result = flip_distances(panel, **kwargs)
                model = f"donchian{n}"
                state = next(r["sign"] for r in result["states"] if r["model"] == model)
                h, l, c = (panel[k].to_numpy() for k in ("high", "low", "close"))
                # Reconstruct each direction from its own point-in-time observations.
                d = 0
                for j in range(n, nobs + 1):
                    u, v = h[j - n : j], l[j - n : j]
                    if np.isnan(u + v).any():
                        u = v = c[j - n : j]
                    hi, lo = max(u), min(v)
                    if j < nobs:
                        d = 1 if c[j] > hi else -1 if c[j] < lo else d
                if state != d:
                    issues.append(("current", n, missing, variant))
                for side, edge in ((-1, lo), (1, hi)):
                    for scale in (-1, 0, 1):
                        close = edge + scale * max(abs(edge), 0.1) * 1.0e-5
                        y = pd.concat(
                            [panel, xframe(np.array([close]), np.array([abs(close) * 0.01]))],
                            ignore_index=True,
                        )
                        future = flip_distances(y, **kwargs)
                        actual = next(r["sign"] for r in future["states"] if r["model"] == model)
                        expect = 1 if close > hi else -1 if close < lo else d
                        records["channel"] += 1
                        if actual != expect:
                            issues.append(("append", n, missing, variant, scale, actual, expect))
                        if bool(yld or signed) and c[-1] <= 0:
                            records["nonpositive_yield_or_spread"] += 1
                            assert all(
                                item["pct"] is None
                                for q in ("up", "down")
                                for item in future[q]
                                if close <= 0
                            )
for data in (np.zeros(255), RNG.normal(size=255), np.arange(-254, 1, dtype=float)):
    p = xframe(data, 0.01)
    result = flip_distances(p, yield_rate=True)
    for row in [result["tsmom_12_1"], *result["up"], *result["down"]]:
        if data[-1] <= 0:
            assert row["pct"] is None
        else:
            assert row["pct"] is not None
assert not issues, issues[:4]
print(json.dumps(dict(seed=SEED, sample=records, errors=len(issues)), indent=2))
