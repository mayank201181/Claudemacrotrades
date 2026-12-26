"""Cross-check the released numbers using only the checkout. No price cache required."""
from hashlib import sha256
from pathlib import Path
import json

import numpy as np
import pandas as pd
from scipy.stats import false_discovery_control

from figures import FIGURES, FX
from inputs import BASE, CLASSES, OUT, PROXY_FX, RATES


def read(name):
    return pd.read_csv(OUT / name, low_memory=False)


def locked_prefixes():
    """Verify the FX-only commit directly against the final stacked release."""
    pin = json.loads((OUT / "currency_lock.json").read_text())
    for file, expected in pin.items():
        if file == "today.json":
            all_cards = json.loads((OUT / file).read_text())["markets"]
            just_fx = {s: all_cards[s] for s in FX}
            got = sha256((json.dumps(just_fx, indent=2) + "\n").encode())
        else:
            got = sha256()
            with (OUT / file).open("rb") as f:
                header = next(f)
                got.update(header)
                col = header.decode().strip().split(",").index("market")
                after = False
                for line in f:
                    symbol = line.split(b",", col+1)[col].decode()
                    if symbol not in FX:
                        after = True
                    else:
                        assert not after
                        got.update(line)
        assert got.hexdigest() == expected, file
    print(f"Verified all {len(pin)} FX-only hashes directly from final files.")


def normalized_paths():
    """Reconcile every realized-scale wall against the exported dimensionless excursions."""
    for group, members in CLASSES.items():
        paths = read(f"paths_{group}.csv.gz")
        assert set(paths.market) == set(members)
        assert not paths.duplicated(["market", "h", "date"]).any()
        assert (paths.end > paths.date).all()
        assert (paths.end.lt("2019") == paths.date.lt("2019")).all()
        for (s, h), part in paths.groupby(["market", "h"]):
            intraday = part.has_hl.eq(1)
            if s in FX and s not in PROXY_FX:
                intraday &= part.strict_ny.eq(1)
            yield s, h, "overlap", part[intraday]
            if s in RATES:
                yield s, h, "close_overlap", part


def reconcile_paths(t):
    x = t[(t.vol == t.market.map(BASE)) & t.family.isin(["touch", "finish", "dnt"])]
    by = {(s, h, sample): g for (s, h, sample), g in x.groupby(["market", "h", "sample"])}
    verified = 0
    late = []
    for s, h, grid, part in normalized_paths():
        if (s, h, grid) not in by:
            continue
        if h == 21 and grid == "overlap" and s in FX[:9] + ["US10Y", "SPX"]:
            late.append(part[part.date.ge("2019")])
        prefix = "close_" if grid.startswith("close") else ""
        for sample in (grid, grid.replace("overlap", "nonoverlap")):
            frame = part if sample == grid else part[part.nonoverlap.eq(1)]
            u = frame[prefix + "up_em"].to_numpy()
            d = frame[prefix + "down_em"].to_numpy()
            z = frame.finish_em.to_numpy()
            pre = frame.date.lt("2019").to_numpy()
            for row in by[s, h, sample].itertuples():
                if row.family == "dnt":
                    case = np.ones(len(z), bool)
                    yes = (u < row.k) & (d < row.k)
                else:
                    hit = (u if row.side == "up" else d) >= row.k
                    beyond = (z if row.side == "up" else -z) > row.k
                    assert not (beyond & ~hit).any()
                    if row.family == "touch":
                        case, yes = np.ones(len(z), bool), hit
                    else:
                        case, yes = hit, beyond
                for era, flag in [("", True), ("early_", pre), ("late_", ~pre)]:
                    assert getattr(row, era+"n") == np.sum(case & flag), row.id
                    assert getattr(row, era+"events") == np.sum(yes & flag), row.id
                verified += 1
    assert verified == len(x)
    print(f"Matched all counts, both eras and all data, in {verified:,} baseline rows.")
    return pd.concat(late, ignore_index=True)


def blind_comparison(paths):
    """Compare team two's unrounded raw counts with independent paths and printed estimates."""
    dates = read("dates.csv.gz")[["market", "date", "low_vol"]]
    records = paths.merge(dates, on=["market", "date"], validate="one_to_one")
    p = read("panel.csv")
    p = p[(p.group == "G10_USD") & (p.h == 21) & (p.tag == "all") &
          (p["mode"] == "hl") & (p["sample"] == "overlap") & (p.period == "2019_26")]
    count_errors, gaps, panel_diffs = [], [], []
    for row in read("blind.csv").itertuples():
        basket = row.market == "G10USD"
        symbols = FX[:9] if basket else [row.market]
        m = records.market.isin(symbols)
        if row.rv_state != "all":
            m &= records.low_vol.eq(int(row.rv_state == "low"))
        a = records[m]
        trial = pd.DataFrame(dict(up_hits=a.up_em.ge(row.k), down_hits=a.down_em.ge(row.k),
                                  up_finishes=a.finish_em.gt(row.k), down_finishes=a.finish_em.lt(-row.k),
                                  survivals=(a.up_em.lt(row.k) & a.down_em.lt(row.k))))
        obs = trial.sum().to_dict() | dict(n_dates=a.date.nunique(), n_windows=len(a))
        for key, value in obs.items():
            count_errors.append(abs(getattr(row, key)-value))
        hu, hd, fu, fd, survive = trial.groupby(a.date).mean().mean()
        probs = [hu, hd, fu, fd, survive, fu/hu, fd/hd]
        raw = [row.p_touch_up, row.p_touch_down, row.p_finish_up, row.p_finish_down,
               row.p_survive, row.p_finish_up_given_touch, row.p_finish_down_given_touch]
        gaps.extend(np.abs(np.asarray(probs)-raw))
        if basket:
            block = p[p.k.eq(row.k)].set_index("side")
            for j, side in enumerate(("up", "down")):
                for col, value in zip(("real","digital","finish_given_touch"),
                                      (raw[j],raw[j+2],raw[j+5])):
                    panel_diffs.append(abs(block.loc[side, col]-value))
            if "dnt" in block.index:
                panel_diffs.append(abs(block.loc["dnt", "real"]-row.p_survive))
    print(f"Blind check: {len(count_errors)} counts, max difference {max(count_errors)}. "
          f"{len(gaps)} rates, maximum absolute difference {max(gaps):.3g}. "
          f"G10 panel print rounding ≤{max(panel_diffs):.3g}.")
    assert not max(count_errors) and max(gaps) <= 5.1e-11 and max(panel_diffs) <= 6.e-10


def main():
    locked_prefixes()
    t = read("tests.csv")
    assert t.id.is_unique
    for label, g in t.groupby("asset_class"):
        q = false_discovery_control(g.p_joint.to_numpy())
        np.testing.assert_allclose(q, g.q.to_numpy(), atol=1.e-7)
        assert (g.cut == (q <= .1)).all()
        print(label, len(g), "tests", int(g.cut.sum()), "pass", int(g.grade.eq("A").sum()), "A")
    uncond = t[t.family.isin(["touch", "finish"])]
    cells = uncond.groupby(["market", "vol", "sample", "family"]).size()
    assert cells.eq(40).all()
    assert t.loc[t.n.eq(0), "p_joint"].eq(1).all()
    assert set(t[t.family == "levels"].market) == set(FIGURES)
    for s, g in t[t.family.eq("levels")].groupby("market"):
        assert (g[g.state == "break5"].events <= g[g.state == "break5"].n).all()
    blind_comparison(reconcile_paths(t))


if __name__ == "__main__":
    main()
