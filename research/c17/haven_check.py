"""python -m research.c17.haven_check — public close replay, derived results only."""
from datetime import timedelta

import numpy as np
import pandas as pd

from drivers_live import build as d


def main():
    keys = ("DXY", "SPX")
    levels = {k: d.yahoo(d.YAHOO[k][1]) for k in keys}
    start = (d.NOW - timedelta(days=d.HIST_YEARS * 365)).date()
    risk = d.dollar_block(levels, {k: "px" for k in keys}, [], start)["risk"]
    returns = pd.DataFrame(levels).dropna().pct_change().dropna()
    assert risk["to"] == str(returns.index[-1])
    for n in (20, 60):
        y, x = returns.DXY.tail(n).to_numpy(), returns.SPX.tail(n).to_numpy()
        # Independent parameterisation with distinct slopes and one constant.
        z = np.column_stack([np.ones(n), np.maximum(x, 0), np.minimum(x, 0)])
        down = np.linalg.solve(z.T @ z, z.T @ y)[2]
        legacy = np.polyfit(x[x < 0], y[x < 0], 1)[0]
        assert risk[f"hedge{n}"] == round(-float(legacy), 3)
        if min((x < 0).sum(), (x > 0).sum()) >= 6:
            assert risk[f"hinge{n}"] == round(-float(down), 3)
        else:
            assert risk[f"hinge{n}"] is None
    print("Completed public DXY/SPX common changes", len(returns), "as retrieved", d.NOW.isoformat())
    print(risk)


if __name__ == "__main__":
    main()
