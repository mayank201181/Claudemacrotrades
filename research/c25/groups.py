"""Pre-specified family. Every label is fixed without access to forward outcomes."""
from dataclasses import dataclass

import numpy as np

from config import CLASSES, CORE, DELAYED, EXTRA, FREE, FX, G10, MANAGED, UNIVERSE
from panel import STATES


@dataclass
class Cell:
    key: str
    ids: np.ndarray
    market: str = ""
    side: str = "both"
    band: str = "all"
    feature: str = ""
    tier: str = "core"
    right: int = -1


def cells(e, entry):
    """An event may have many descriptions but votes once per date in each."""
    result = []
    pairs = []
    lookup = {}
    market = e.market.to_numpy()
    core = e.tier.eq("core").to_numpy()
    direction = {"both": np.ones(len(e), bool), "up": e.sign.to_numpy() > 0,
                 "down": e.sign.to_numpy() < 0}
    bands = {"all": direction["both"], **{k: e.band.eq(k).to_numpy() for k in ("2-3", "3-4", "4+")}}

    def add(key, mask, **spec):
        if key in lookup:
            raise ValueError("Duplicate study cell " + key)
        ids = np.flatnonzero(mask).astype(np.int32)
        lookup[key] = len(result)
        result.append(Cell(key, ids, **spec))
        return key

    def split(label, mask, *, single="", category="core", sizes=True):
        for side, smask in direction.items():
            for band, bmask in bands.items():
                if band != "all" and not sizes:
                    continue
                if single and side == "both" and band != "all":
                    continue
                add(f"{label}/{side}/{band}", mask & smask & bmask, market=single,
                    side=side, band=band, tier=category)

    split("All", core)
    for klass in CLASSES:
        split(klass, core & e.asset.eq(klass).to_numpy())
    split("USCash", core & np.isin(market, ["SPX", "NDX", "RUT"]))
    split("Supplement", e.tier.eq("extra").to_numpy(), category="extra")
    split("Delayed", e.tier.eq("fixing").to_numpy(), category="fixing")
    split("FXproxy", e.tier.eq("proxy").to_numpy(), category="proxy")
    for m in UNIVERSE:
        include = market == m
        if m in {"GOLD", "SILVER"}:
            split("Fix-" + m, include & ~core, single=m, category="fixing")
            include &= core
        if m in FX and m not in {"IDR", "INR", "MYR", "PHP"}:
            if (include & ~core).any():
                split("Prefix-" + m, include & ~core, single=m, category="proxy")
            include &= core
        category = ("fixing" if m in DELAYED else "extra" if m in EXTRA else
                    "proxy" if m in {"IDR", "INR", "MYR", "PHP"} else "core")
        split(m, include, single=m, category=category)

    for label, names in (("Managed", MANAGED), ("Float", FREE), ("G10", G10)):
        split(label, core & np.isin(market, names))
    for label, names in (("AllManaged", MANAGED), ("AllFloat", FREE)):
        split(label, np.isin(market, names), category="mixed", sizes=False)
    for side in direction:
        for left, right in (("Managed", "Float"), ("Managed", "G10"), ("AllManaged", "AllFloat")):
            pairs.append((f"{left}/{side}/all", f"{right}/{side}/all"))
    # Pair the two groups on identical event dates as a common-shock check.
    manages = core & np.isin(market, MANAGED)
    floats = core & np.isin(market, FREE)
    same_dates = np.intersect1d(e.day.to_numpy()[manages], e.day.to_numpy()[floats])
    joint = e.day.isin(same_dates).to_numpy()
    pairs.append((add("BothHit/Managed", joint & manages), add("BothHit/Float", joint & floats)))
    # One moderator at a time. For each moderator show a pooled side split and
    # one unsplit view per class. No sign x size x moderator search.
    for feature, (yes, no) in STATES.items():
        values = e["finish_close" if feature == "finish" and entry == "close" else feature].to_numpy()
        for label in ["All", *CLASSES]:
            if feature == "carry_support" and label != "FX":
                continue
            if label == "Volatility":
                continue
            mask = core if label == "All" else (core & e.asset.eq(label).to_numpy())
            for side in direction if label == "All" else ["both"]:
                part = mask & direction[side]
                prefix = f"{label}/{side}/{feature}/"
                if not np.any(part):
                    continue
                pos = add(prefix + yes, part & (values == 1), side=side, feature=feature)
                neg = add(prefix + no, part & (values == 0), side=side, feature=feature)
                pairs.append((pos, neg))
    # Additional declared IV slices demonstrate when an overnight comparison
    # was observable, and what the strip said relative to pre-event realised vol.
    has = e.iv.notna().to_numpy()
    known = e[f"iv_{entry}_ok"].to_numpy()
    add("IV/on-time", core & known, feature="iv_clock")
    add("IV/after-cut", core & has & ~known, feature="iv_clock")
    add("IV/cash-index", core & np.isin(market, ["SPX", "NDX", "RUT"]) & has, feature="iv_link")
    add("IV/ETF-proxy", core & np.isin(market, ["WTI", "GOLD", "SILVER", "EUR", "BOVESPA"]) & has,
        feature="iv_link")
    rich = e.iv.gt(e.rv_prior).to_numpy()
    for name, region in (("Evening", has), ("OnTime", known)):
        mask = core & region & e.rv_prior.gt(0).to_numpy()
        a = add(f"IV/{name}/above-prior", mask & rich, feature="iv_prior")
        b = add(f"IV/{name}/at-or-below", mask & ~rich, feature="iv_prior")
        pairs.append((a, b))
    # Mixed native and delayed observations are never in the primary pool.
    nbase = len(result)
    for a, b in pairs:
        left, right = lookup[a], lookup[b]
        c = result[left]
        result.append(Cell(f"{a} minus {b}", c.ids, feature=c.feature or "management",
                           side=c.side, tier=c.tier, right=right))
    return result, nbase, np.array([(lookup[a], lookup[b]) for a, b in pairs], dtype=np.int32)
