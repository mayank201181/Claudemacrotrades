"""Attention scanner: a short list of pair contracts whose co-movement changed most, across all tenors.

Added 15 Dec 2026 on the owner's ask, modelled on the "Attention Scanner" of his office hybrids dashboard.
It reads only the derived Evolving shards and monthly rolling charts already written to the stage
directory and publishes evolving/attention/<cohort>.json (derived statistics, no observations).

For every anchor, anchor direction, partner, tenor and recent cohort (2Y, 1Y, and for the 1M tenor 6M and 3M)
it compares the recent cohort with full history at the fixed full-history strikes and decomposes the change in
joint hit rate into
  * legs   = change in the independence product P(anchor) x P(partner): both legs simply trended;
  * correl = change in excess joint (joint minus independence product): the co-movement itself changed.
Signals (a row can carry several; the first in SIGNALS order is its headline):
  joint_surge  joint HR up >= 20 pp, block interval above zero
  joint_drop   joint HR down >= 20 pp, block interval below zero
  correl_rise  excess joint flips from negative to positive, change >= 5 pp, interval above zero
  correl_fall  excess joint flips from positive to negative, change <= -5 pp, interval below zero
  rho_flip     daily return correlation changes sign, |recent| >= 0.2 and |change| >= 0.3
  extreme      latest rolling one-year joint HR at or beyond the 2nd/98th percentile of its own monthly history,
               with |z| >= 1.96 on the joint or excess change (z estimated from the block interval width)
Score 0-100 = 35 x magnitude + 30 x significance + 20 x rarity (percentile distance from the median) + 15 x depth (n_eff).
"""
from __future__ import annotations

from collections import Counter, defaultdict
import math
from pathlib import Path

from . import scanner
from .monitor import dump

TENORS = (21, 63, 126)
COHORTS = ("full", "2Y", "1Y", "6M", "3M")
SIGNALS = ("joint_surge", "joint_drop", "correl_rise", "correl_fall", "rho_flip", "extreme")
LABELS = {"joint_surge": "Joint surge", "joint_drop": "Joint drop", "correl_rise": "Correl rise",
          "correl_fall": "Correl fall", "rho_flip": "Return ρ flip", "extreme": "Extreme"}
TOP = 200          # unrelated rows kept per cohort file
TOP_RELATED = 40   # mechanically related rows kept separately (shown only with "Show related")
MIN_NEFF = 8       # same evidence floor as the Evolving rankings
MIN_JOINT = 0.03   # joint HR floor in at least one of the two samples
TENOR_LABEL = {21: "1M", 63: "3M", 126: "6M"}


def _num(v):
    return v if isinstance(v, (int, float)) and math.isfinite(v) else None


def _round(v, places=6):
    return round(float(v), places) if _num(v) is not None else None


def _percentile(values, current):
    """Share of monthly values at or below the current one (ties count half), in percent."""
    vals = [v for v in values if v is not None]
    if len(vals) < 24 or current is None:
        return None
    below = sum(v < current for v in vals)
    equal = sum(v == current for v in vals)
    return 100.0 * (below + 0.5 * equal) / len(vals)


class Charts:
    """Lazy monthly rolling-1Y history per (pair, anchor order, anchor side, tenor index)."""

    def __init__(self, stage):
        self.stage = Path(stage)
        self.cache = {}

    def pctl(self, anchor, partner, adir, ti):
        a, b = sorted((anchor, partner))
        if (a, b) not in self.cache:
            path = self.stage / "evolving" / "charts" / f"{a}__{b}.json"
            groups = defaultdict(list)
            if path.is_file():
                try:
                    _, rows = scanner.load_shard(path)
                except Exception:
                    rows = []
                for r in rows:
                    if r["n"] >= 20:
                        n = r["n"]
                        joint = r["j"] / n
                        groups[r["ord"], r["side"], r["ti"]].append(
                            (r["month"], joint, joint - (r["a"] / n) * (r["c"] / n)))
            # Only the two midranks need to survive until the reversed orientation.
            self.cache[a, b] = {}
            for key, values in groups.items():
                _, joints, excess = zip(*sorted(values))
                self.cache[a, b][key] = (_percentile(joints, joints[-1]), _percentile(excess, excess[-1]))
        order = 0 if anchor == a else 1
        return self.cache[a, b].get((order, adir, ti), (None, None))


def _z(delta, lo, hi):
    if None in (delta, lo, hi) or hi <= lo:
        return None
    return abs(delta) / ((hi - lo) / 3.92)


def evaluate(anchor, adir, partner, ti, full, recent, pctl_j=None, pctl_x=None, *, charts=None):
    """Return the attention record for one contract and cohort, or None when it does not qualify."""
    if recent["stale"] or full["stale"] or not recent["n"] or not full["n"]:
        return None
    if min(recent["effJ"] or 0, full["effJ"] or 0) < MIN_NEFF:
        return None
    nf, nr = full["n"], recent["n"]
    jf, jr = full["j"] / nf, recent["j"] / nr
    if max(jf, jr) < MIN_JOINT:
        return None
    indf = (full["a"] / nf) * (full["c"] / nf)
    indr = (recent["a"] / nr) * (recent["c"] / nr)
    # Compare counts before dividing. An exactly independent sample has no
    # sign, even when j/n - (a/n)*(c/n) has a floating-point remainder.
    xf = full["j"] * nf - full["a"] * full["c"]
    xr = recent["j"] * nr - recent["a"] * recent["c"]
    exf, exr = xf / nf**2, xr / nr**2
    dj = (recent["j"] * nf - full["j"] * nr) / (nr * nf)
    dleg, dex = indr - indf, (xr * nf**2 - xf * nr**2) / (nr * nf)**2
    rf, rr = _num(full["rho"]), _num(recent["rho"])
    drho = rr - rf if rf is not None and rr is not None else None
    jlo, jhi = _num(recent["jointlo"]), _num(recent["jointhi"])
    xlo, xhi = _num(recent["exclo"]), _num(recent["exchi"])
    signals = []
    if dj >= .20 and jlo is not None and jlo > 0:
        signals.append("joint_surge")
    if dj <= -.20 and jhi is not None and jhi < 0:
        signals.append("joint_drop")
    if exf < 0 < exr and dex >= .05 and xlo is not None and xlo > 0:
        signals.append("correl_rise")
    if exr < 0 < exf and dex <= -.05 and xhi is not None and xhi < 0:
        signals.append("correl_fall")
    if drho is not None and rf * rr < 0 and abs(rr) >= .2 and abs(drho) >= .3:
        signals.append("rho_flip")
    zj, zx = _z(dj, jlo, jhi), _z(dex, xlo, xhi)
    could_be_extreme = max(zj or 0, zx or 0) >= 1.96
    if charts is not None and (signals or could_be_extreme):
        pctl_j, pctl_x = charts.pctl(anchor, partner, adir, ti)
    if could_be_extreme and pctl_j is not None and (pctl_j >= 98 or pctl_j <= 2):
        signals.append("extreme")
    if not signals:
        return None
    head = signals[0]
    if head in ("correl_rise", "correl_fall"):
        magnitude, z, pc = min(abs(dex) / .25, 1), zx, pctl_x
    elif head == "rho_flip":
        magnitude, z, pc = min(abs(drho) / 1.0, 1), max(zj or 0, zx or 0), pctl_x
    else:
        magnitude, z, pc = min(abs(dj) / .5, 1), zj, pctl_j
    significance = min((z or 0) / 4, 1)
    rarity = abs(pc - 50) / 50 if pc is not None else .5
    depth = min(min(recent["effJ"], full["effJ"]) / 30, 1)
    score = 100 * (.35 * magnitude + .30 * significance + .20 * rarity + .15 * depth)
    return dict(signal=head, signals=signals, score=round(score, 1), tenor=TENORS[ti],
                jf=_round(jf), jr=_round(jr), dj=_round(dj), dleg=_round(dleg), exf=_round(exf),
                exr=_round(exr), dex=_round(dex), rf=_round(rf, 4), rr=_round(rr, 4), drho=_round(drho, 4),
                pj=_round(pctl_j, 1), px=_round(pctl_x, 1), hits=int(recent["j"]), win=int(nr),
                neff=_round(min(recent["effJ"], full["effJ"]), 2), zj=_round(zj, 2), zx=_round(zx, 2))


def _why(r):
    if r["signal"] in ("correl_rise", "correl_fall"):
        return (f"Sign flip: excess {r['exf']*100:+.1f} → {r['exr']*100:+.1f} pp · joint {r['jr']*100:.1f}% vs "
                f"{(r['jr']-r['exr'])*100:.1f}% independent")
    if r["signal"] == "rho_flip":
        return (f"Daily ρ {r['rf']:+.2f} → {r['rr']:+.2f} · joint {r['jf']*100:.1f}% → {r['jr']*100:.1f}% · "
                f"excess {r['dex']*100:+.1f} pp")
    text = (f"Joint {r['jf']*100:.1f}% → {r['jr']*100:.1f}% · legs {r['dleg']*100:+.1f} pp · "
            f"correl {r['dex']*100:+.1f} pp")
    if r["signal"] == "extreme" and r.get("pj") is not None:
        text += f" · rolling 1Y joint at {r['pj']:.0f}th pctl"
    return text


def build(stage, meta, related, as_of):
    """Write evolving/attention.json from the Evolving shards in the stage directory; return a compact summary."""
    stage = Path(stage)
    charts = Charts(stage)
    best = {c: {} for c in COHORTS[1:]}
    for path in sorted((stage / "evolving").glob("*_*.json")):
        try:
            head, rows = scanner.load_shard(path)
        except Exception:
            continue
        if "anchor" not in head:
            continue
        anchor, adir = head["anchor"], 1 if head["direction"] == "up" else -1
        cands = head["candidates"]
        cells = {(r["ci"], r["ti"], r["si"]): r for r in rows}
        for (ci, ti, si), recent in cells.items():
            if si == 0:
                continue
            full = cells.get((ci, ti, 0))
            if full is None:
                continue
            partner = cands[ci]
            rec = evaluate(anchor, adir, partner, ti, full, recent, charts=charts)
            if rec is None:
                continue
            rel = related.get("__".join(sorted((anchor, partner))), [])
            rec.update(a=anchor, adir=head["direction"], b=partner, bdir="up" if recent["side"] == 1 else "down",
                       amove=head["anchor_move"], bmove=recent["move"], cohort=COHORTS[si],
                       end=scanner._iso(recent["end"]), related=bool(rel),
                       ac=(meta.get(anchor) or {}).get("asset_class") or "unknown",
                       bc=(meta.get(partner) or {}).get("asset_class") or "unknown")
            rec["why"] = _why(rec)
            # One row per unordered pair and tenor (the two orientations share the joint event): keep the higher score.
            key = (tuple(sorted((anchor, partner))), rec["tenor"])
            held = best[COHORTS[si]].get(key)
            if held is None or (rec["score"], rec["a"]) > (held["score"], held["a"]):
                best[COHORTS[si]][key] = rec
    summary = {}
    for cohort, rows in best.items():
        ordered = sorted(rows.values(), key=lambda r: (-r["score"], r["a"], r["b"], r["tenor"]))
        unrelated = [r for r in ordered if not r["related"]]
        linked = [r for r in ordered if r["related"]]
        counts = {"unrelated": dict(Counter(r["signal"] for r in unrelated)),
                  "related": dict(Counter(r["signal"] for r in linked))}
        doc = dict(v=1, as_of=str(as_of)[:10], cohort=cohort, signals=list(SIGNALS), labels=LABELS,
                   counts=counts, totals={"unrelated": len(unrelated), "related": len(linked)},
                   rows=unrelated[:TOP], related_rows=linked[:TOP_RELATED])
        dump(stage / "evolving" / "attention" / f"{cohort}.json", doc)
        summary[cohort] = len(unrelated)
    return summary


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
