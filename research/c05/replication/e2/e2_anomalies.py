"""Red-team exact next-close and signed-basis edge cases."""

import json
import numpy as np
import pandas as pd
from scripts.trendlabels.flip_distances import flip_distances


SEED = 20261215


def xframe(close, width):
    return pd.DataFrame(dict(close=close, high=close + width, low=close - width))


def show(frm, name, seen, signed=False):
    r = flip_distances(frm, signed=signed)
    seen[name] = [{s["model"]: s["sign"] for s in r["states"]}]
    for key in ("up", "down", "nonpositive", "roll_through", "entries"):
        if r[key]:
            seen[name].append((key, [(i.get("models", i.get("model")), i["atr"]) for i in r[key]]))
    return r


def main():
    seen = {}
    u = np.ones(255)
    x = u.copy()
    x[:-4] *= 0.5
    x[-35] *= 40
    f = xframe(x, 0.05)
    show(f, "nonpositive_roll_today", seen)
    show(xframe(np.r_[x, x[-1]], 0.05), "nonpositive_roll_tomorrow", seen)
    g = u.copy()
    g[-10:] += 1
    for n in (20, 55):
        f = xframe(g, 0.05)
        f.loc[len(f) - n, ["high", "low"]] = np.nan
        r = show(f, f"donchian{n}_today", seen)
        assert any(f"donchian{n}" in q["models"] for q in r["down"])
        later = pd.concat([f, xframe(u[:1] * 0.8, 0.05)], ignore_index=True)
        show(later, f"donchian{n}_tomorrow", seen)
    for y in (0.0, 1.0, 2.0, 10.0):
        x = u.copy()
        x[-3:] -= np.array([1.1, 0.9, 1.0])
        x = y + x - 1
        x[-20:-3] += 3 / 17
        f = xframe(x, 0.05)
        show(f, "translation_" + str(y), seen, True)
    # Ties on a translated exact decimal bp grid, including terminal zero.
    x = u.copy() - 1
    x[-4:-1] = [0.1, 0.2, -0.3]
    for shift in (0.0, 1.0, -1.0, 10.0):
        show(xframe(x + shift, 0.01), "zero_shift_" + str(shift), seen, True)
    # Nonpositive historical wick parked outside positive-price domain.
    x = u.copy()
    x[-3:] += 1
    f = xframe(x, 0.1)
    f.loc[len(f) - 8, "low"] = -0.2
    show(f, "negative_wick", seen)
    for length in (20, 55):
        model = f"donchian{length}"
        assert seen[f"{model}_today"][0][model] == 1
        assert seen[f"{model}_tomorrow"][0][model] == -1
    for shift in (0.0, 1.0, -1.0, 10.0):
        assert all(v == 0 for k, v in seen["zero_shift_" + str(shift)][0].items() if k.startswith("ma"))
    roll = flip_distances(xframe(np.r_[np.full(220, 0.5), 20.0, np.full(30, 0.5), np.ones(4)], 0.05))
    assert any(not b["cancel_in_domain"] for b in roll["roll_through"])
    wick = flip_distances(f)
    assert any(v["model"].startswith("donchian") and v["side"] == -1 for v in wick["nonpositive"])
    print(
        json.dumps(
            dict(
                seed=SEED,
                channel_switches=2,
                zero_translations=4,
                outward_roll=True,
                outside_domain_wick=True,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
