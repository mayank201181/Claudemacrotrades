"""Read the Hybrid scanner's published default shortlist without market packages."""
from collections import Counter
import math

from .forward import attach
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


def signal_fields(r):
    """Direction in joint-hit space. Opposite signed legs invert a rho move."""
    head = r["signal"]
    if head == "rho_flip":
        rho_sign = (r.get("drho") or 0)
        polarity = 1 if r["adir"] == r["bdir"] else -1
        return "FLIP", polarity * ((rho_sign > 0) - (rho_sign < 0))
    if head == "extreme":
        return ("EXTREME HIGH", 1) if (r["pj"] or 0) >= 98 else ("EXTREME LOW", -1)
    return {"joint_surge": ("SURGE", 1), "joint_drop": ("DROP", -1),
            "correl_rise": ("FLIP", 1), "correl_fall": ("FLIP", -1)}[head]


def normalized(r):
    """One identity for the historical replay, native shortlist and desk."""
    pair = "__".join(sorted((r["a"], r["b"])))
    signal, direction = signal_fields(r)
    excess = r["signal"] in ("correl_rise", "correl_fall", "rho_flip")
    return dict(tab="hybrid", id=pair, signal=signal, score=r["score"], obs_date=r["end"],
                x=dict(instrument=pair, pctl_metric="excess" if excess else "joint",
                       original_signal=r["signal"], direction=direction, tenor=r["tenor"],
                       a=r["a"], b=r["b"], adir=1 if r["adir"] == "up" else -1,
                       bdir=1 if r["bdir"] == "up" else -1))


def top_rows(doc, correl_only=False, *, shortlist=True):
    """Same default as hybrid.daily. Preserve the contract, not just one leg.

    No level z or same-horizon changes can be inferred from block intervals.
    Keep the original joint/excess interval statistics as separate evidence.
    """
    rows = [r for r in doc["rows"] if not r.get("related") and "vol" not in (r.get("ac"), r.get("bc"))
            and (not correl_only or correl_driven(r))]
    out = []
    for r in (balanced(rows, 20) if shortlist else rows):
        if r["end"] > doc["as_of"]:
            continue
        age = session_age(r["end"], doc["as_of"])
        excess = r["signal"] in ("correl_rise", "correl_fall", "rho_flip")
        pc = r["px"] if excess else r["pj"]
        row = normalized(r)
        tenor = {21: "1M", 63: "3M", 126: "6M"}[r["tenor"]]
        label = f"{r['a']} {r['adir']} / {r['b']} {r['bdir']} · {tenor} ({r['cohort']})"
        row.update(label=label, pctl=pc, z=None, chg_1w_sd=None, chg_1m_sd=None,
                   age=age, stale=age > 0, reason=r["why"], link="?view=hybrid")
        row["x"].update(n=r["win"], n_eff=r["neff"], z_joint=r["zj"], z_excess=r["zx"])
        out.append(row)
    return attach(out, doc["as_of"]) if shortlist else out
