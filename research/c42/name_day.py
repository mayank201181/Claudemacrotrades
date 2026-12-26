"""Price-only evening labels. No network, training, calendar or third-party dependency.

name_day(rows) accepts chronological wide records (or a DataFrame) of one-session
moves in bp of price / bp of yield, with missing observations omitted or null.
Supply at least 21 valid earlier moves per market. Pass an already scaled row
as name_day(z, standardized=True). Callers filter by availability before use.
"""
from math import isfinite
from statistics import median

GROUPS = {
    "FX": "EURUSD USDJPY GBPUSD USDCHF AUDUSD NZDUSD USDCAD USDSEK USDNOK "
          "USDCNH USDKRW USDINR USDIDR USDTHB USDSGD USDTWD USDMYR USDPHP USDBRL USDMXN USDZAR",
    "rates": "US2Y US5Y US10Y US30Y DE2Y DE10Y GB10Y JP10Y AU10Y",
    "equity": "SPX NDX RUT SX5E DAX FTSE N225 TOPIX KOSPI TAIEX HSI HSCEI CSI300 NIFTY STI ASX200 JCI IBOV",
    "energy": "BRENT WTI NATGAS TTF", "metals": "GOLD SILVER COPPER", "volatility": "VIX",
}
CLASS = {m: group for group, symbols in GROUPS.items() for m in symbols.split()}
ASIA = "USDCNH USDKRW USDINR USDIDR USDTHB USDSGD USDTWD USDMYR USDPHP".split()
FLOOR = {m: 5. if m in ASIA else 1. if c == "FX" else .5 if c == "rates" else 2.
         for m, c in CLASS.items()}
# First two are compulsory. Each line also covers its exact sign inverse.
RULES = {
    "growth":        "US10Y SPX RUT COPPER USD",
    "inflation":     "US10Y OIL -SPX GOLD US5Y",
    "central_bank":  "US2Y -NDX USD -GOLD -SLOPE",
    "term_premium":  "US30Y SLOPE US10Y -SPX GOLD",
    "risk_aversion": "-SPX VIX -US10Y -USDJPY -AUDUSD",
    "dollar_funding":"USD EM -SPX -GOLD USDJPY",
    "energy_supply": "OIL -SPX -USDNOK -USDCAD NATGAS",
    "china":         "CHINA AUDUSD -USDCNH COPPER -USDSGD",
    "ai_chips":      "NDX TECH TAIEX KOSPI N225",
}
NAMES = tuple(RULES)
BASKETS = {
    "USD": (5, "-EURUSD USDJPY -GBPUSD USDCHF -AUDUSD -NZDUSD USDCAD USDSEK USDNOK"),
    "EM": (2, " ".join(ASIA + ["USDBRL", "USDMXN", "USDZAR"])),
    "CHINA": (1, "CSI300 HSCEI HSI"), "OIL": (1, "BRENT WTI"),
}
SPREADS = {"SLOPE": ("US10Y", "US2Y"), "TECH": ("NDX", "RUT")}
TERMS = {n: [(k.lstrip("-"), -1 if k.startswith("-") else 1) for k in s.split()]
         for n, s in RULES.items()}


def _number(v):
    try:
        return float(v) if isfinite(float(v)) else None
    except (TypeError, ValueError):
        return None


def normalize(rows):
    """Latest observation against the 21 *preceding* observed one-session moves."""
    if hasattr(rows, "to_dict"):
        rows = rows.to_dict("records")
    rows = list(rows)
    out = {}
    if not rows:
        return out
    for m in CLASS:
        x = _number(rows[-1].get(m))
        if x is None:
            continue
        old = [abs(v) for row in rows[:-1] if (v := _number(row.get(m))) is not None][-21:]
        if len(old) == 21:
            out[m] = x / max(FLOOR[m], 1.2533 * sum(old) / 21)
    return out


def factors(z):
    x = {m: v for m in CLASS if (v := _number(z.get(m))) is not None}
    members = {m: [(m, 1)] for m in x}
    for k, (n, symbols) in BASKETS.items():
        a = [(m, -1 if token.startswith("-") else 1) for token in symbols.split()
             if (m := token.lstrip("-")) in x]
        if len(a) >= n:
            x[k] = median([s*x[m] for m, s in a])
            members[k] = a
    for k, (a, b) in SPREADS.items():
        if a in x and b in x:
            x[k] = x[a] - x[b]
            members[k] = [(a, 1), (b, -1)]
    return x, members


def name_day(moves, *, standardized=False):
    """Select a family and its polarity. Scores are fit measures, never probabilities."""
    z = moves if standardized else normalize(moves)
    x, members = factors(z)
    ranking = []
    for name, terms in TERMS.items():
        for side in (1, -1):
            votes = [side*s*x.get(k, 0.) for k, s in terms]
            supports = sum(v >= .10 for v in votes[2:])
            fits = min(votes[:2]) >= .35 and max(votes[:2]) >= 1 and supports >= 2
            v = [min(3., max(-3., a)) for a in votes]
            score = .30*sum(v[:2]) + (.40/3)*sum(v[2:])
            ranking.append((fits, score, name, side, supports, votes))
    ranking.sort(key=lambda p: (p[0], p[1]), reverse=True)
    fit, score, near, side, supports, votes = ranking[0]
    rival = next(r for r in ranking if r[2] != near)
    margin = score - rival[1]
    decided = {}
    aligned = set()
    for (k, s), vote in zip(TERMS[near], votes):
        for m, direction in members.get(k, []):
            decided[m] = x[m]
            if vote > 0 and x[m]*direction*s*side > 0:
                aligned.add(m)
    if not fit:
        aligned = {m for m in CLASS if m in x}
    lead = max((m for m in CLASS if m in aligned), key=lambda m: abs(x[m]), default=None)
    if lead:
        decided[lead] = x[lead]
    return dict(name=near if fit else "unnamed", polarity=side if fit else 0,
                runner_up=rival[2] if fit else near, runner_polarity=rival[3] if fit else side,
                runner_fits=bool(fit and rival[0]), score=score, margin=margin,
                confidence=("none" if not fit else "high" if margin >= .4 and supports == 3
                            else "medium" if margin >= .15 else "low"),
                leader=lead, deciding_z=decided,
                votes={k: vote if k in x else None for (k, _), vote in zip(TERMS[near], votes)})
