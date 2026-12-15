"""Offline compatibility check. Pass the unmodified main worktree as the single argument."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

import numpy as np
import pandas as pd

from drivers_live import build, laggard


def load_old(root, name):
    spec = importlib.util.spec_from_file_location(name, root / "drivers_live" / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def check(root):
    seed = 20261215
    rng = np.random.default_rng(seed)
    day = pd.to_datetime(str(seed))
    index = pd.bdate_range(end=day, periods=700)

    def series():
        return pd.Series(1 + rng.normal(0, .001, len(index)).cumsum(), index=index.date)

    inputs = {k: series() for _, k, _ in build.YAHOO.values()}
    us, eur, jpy = series(), series(), series()

    def release(module):
        with tempfile.TemporaryDirectory() as out, patch.multiple(
            module, yahoo=inputs.get, ust2y=lambda: us, ecb2y=lambda: eur,
            jgb2y=lambda: jpy, cftc_usd=lambda _: {}, NOW=day.tz_localize("UTC").to_pydatetime()
        ), patch.object(module.time, "sleep", lambda _: None):
            module.build(out)
            return json.loads((Path(out) / "drivers.json").read_text())

    original = release(load_old(root, "build"))
    updated = release(build)
    for target in updated["targets"]:
        if target["model"]:
            target["model"].pop("prior_fits")
            target["model"].pop("fit_first")
    assert original == updated
    old = load_old(root, "laggard")
    for kind in ("bp", "%"):
        panel = pd.DataFrame({sym: series() for sym in laggard.FX})
        panel.index = index
        panel.iloc[::25, 0] = np.nan
        groups = {sym: "g10" for sym in laggard.FX}
        signs = {k: v[1] for k, v in laggard.FX.items()}
        assert old.analyse(panel, kind, groups, signs) == laggard.analyse(panel, kind, groups, signs)
    print(f"Unchanged legacy outputs for {len(updated['targets'])} Drivers models and both laggard unit conventions")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
