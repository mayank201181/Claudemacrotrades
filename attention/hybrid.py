"""Read the Hybrid scanner's published default shortlist without market packages."""
from collections import Counter
import math

from .score import session_age


def balanced(rows, n=20, per_asset=2):
    """Shortlist by score with at most per_asset rows per symbol and a fair share per signal (site mirrors this)."""
    present = {r["signal"] for r in rows}
    share = max(3, math.ceil(n / max(len(present), 1)) + 1)
    picked, assets, signals = [], Counter(), Counter()
    for r in rows:
        if len(picked) >= n:
            break
        if assets[r["a"]] >= per_asset or assets[r["b"]] >= per_asset or signals[r["signal"]] >= share:
            continue
        picked.append(r)
        assets[r["a"]] += 1; assets[r["b"]] += 1; signals[r["signal"]] += 1
    for r in rows:
        if len(picked) >= n:
            break
        if r not in picked and assets[r["a"]] < per_asset and assets[r["b"]] < per_asset:
            picked.append(r)
            assets[r["a"]] += 1; assets[r["b"]] += 1
    return picked


def correl_driven(r):
    """The co-movement itself changed, not just two legs trending (owner's card, 17 Dec 2026).

    True for correlation/return-rho signals, or when the excess-joint change explains at least half of the joint change.
    """
    if r.get("signal") in ("correl_rise", "correl_fall", "rho_flip"):
        return True
    dj, dex = r.get("dj"), r.get("dex")
    if not isinstance(dj, (int, float)) or not isinstance(dex, (int, float)) or not dj:
        return False
    return abs(dex) >= 0.5 * abs(dj)


def top_rows(doc, correl_only=False):
    """Same default as hybrid.daily. Preserve the contract, not just one leg.

    No level z or same-horizon changes can be inferred from block intervals.
    Keep the original joint/excess interval statistics as separate evidence.
    """
    rows = [r for r in doc["rows"] if not r.get("related") and "vol" not in (r.get("ac"), r.get("bc"))
            and (not correl_only or correl_driven(r))]
    out = []
    for r in balanced(rows, 10):
        if r["end"] > doc["as_of"]:
            continue
        age = session_age(r["end"], doc["as_of"])
        excess = r["signal"] in ("correl_rise", "correl_fall", "rho_flip")
        pc = r["px"] if excess else r["pj"]
        signal = {"joint_surge": "SURGE", "joint_drop": "DROP", "rho_flip": "FLIP",
                  "correl_rise": "FLIP", "correl_fall": "FLIP",
                  "extreme": "EXTREME HIGH" if (pc or 0) >= 98 else "EXTREME LOW"}[r["signal"]]
        pair = "__".join(sorted((r["a"], r["b"])))
        tenor = {21: "1M", 63: "3M", 126: "6M"}[r["tenor"]]
        label = f"{r['a']} {r['adir']} / {r['b']} {r['bdir']} · {tenor} ({r['cohort']})"
        out.append(dict(tab="hybrid", id=pair, label=label, signal=signal, score=r["score"],
                        pctl=pc, z=None, chg_1w_sd=None, chg_1m_sd=None, obs_date=r["end"],
                        age=age, stale=age > 0, reason=r["why"], link="?view=hybrid",
                        x=dict(instrument=pair, pctl_metric="excess" if excess else "joint",
                               n=r["win"], n_eff=r["neff"], z_joint=r["zj"],
                               z_excess=r["zx"], original_signal=r["signal"])))
    return out
