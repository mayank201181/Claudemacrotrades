"""Fast correlation shifts: daily-return correlation over the last 20 sessions vs the 250 sessions before them.

His ask (3 Dec 2026): "250-day versus 20-day to make it faster". The recent 20 sessions are excluded from the
base so the two windows are disjoint and a Fisher z test applies. Derived statistics only; no prices or returns.
"""
from __future__ import annotations

import itertools
import math
import re

import numpy as np
from scipy.stats import false_discovery_control

from . import evolving
from .mechanical import shared_components

RECENT, BASE, TOP = 20, 250, 50

# His ask 3 Dec 2026: leave out pegged and managed-trend currencies (USDTRY, USDHKD and the like); a peg or a
# managed crawl turns any co-move into noise. CNY onshore is fixing-managed; CNH stays in.
PEGGED = {"TRY", "HKD", "SAR", "AED", "QAR", "BHD", "OMR", "KWD", "DKK", "BGN", "ARS", "EGP", "NGN"}
EXCLUDE = {"USDCNY"}


def excluded(sym):
    """True for a pegged or managed FX leg (6-letter pair code containing a listed currency, or listed itself)."""
    s = str(sym).upper()
    return s in EXCLUDE or (len(s) == 6 and s.isalpha() and (s[:3] in PEGGED or s[3:] in PEGGED))


def _window_corr(prefix, lo, hi):
    n = hi - lo
    x, y, xx, yy, xy = prefix[hi] - prefix[lo]
    den = math.sqrt(max(0.0, n * xx - x * x) * max(0.0, n * yy - y * y))
    return (max(-1.0, min(1.0, (n * xy - x * y) / den)) if den > 0 and n >= 3 else None), int(n)


def _p_two_sided(z):
    return math.erfc(abs(z) / math.sqrt(2))


def _intervals(left, right):
    days, ia, ib = np.intersect1d(left[0], right[0], assume_unique=True, return_indices=True)
    if len(days) < RECENT + BASE + 5:
        return None
    return evolving._corr_series(days, left[1][ia], right[1][ib], left[5][ia], right[5][ib],
                                 left[2], right[2], ia, ib)


def _calendars(symbols):
    from scripts.freshness import symbol_calendar
    try:
        meta = (evolving.CTX['meta'][s] for s in symbols)
        return tuple(symbol_calendar(m['symbol'], 'hybrid',
                     '' if m.get('fx_history') == 'ny17-v1' else m.get('fixing') or '') for m in meta)
    except (KeyError, ValueError):
        return ()


def _lag(start, end, moves, calendars=()):
    """Same targets for both shifts. Never bridge a skipped interval or a window boundary."""
    from datetime import date, timedelta
    from scripts.freshness import is_session
    epoch = date(1970, 1, 1)
    # Two tapes can both omit the same trading day. A weekend or joint
    # holiday is harmless, any intervening session invalidates both uses.
    gaps = [int(j) for j in np.flatnonzero(end-start > 1)
            if not calendars or any(is_session(cal, epoch + timedelta(days=t))
                                    for t in range(int(start[j])+1, int(end[j])) for cal in calendars)]
    valid = np.ones(len(end), dtype=bool)
    valid[gaps] = False
    i = np.flatnonzero((end[:-1] == start[1:]) & valid[:-1] & valid[1:]) + 1
    a, b = moves.T

    def rho(x, y):
        if len(i) < 8 or np.ptp(x) == 0 or np.ptp(y) == 0:
            return None
        return round(float(np.corrcoef(x, y)[0, 1]), 4)

    return dict(n=len(i), gaps=gaps, same=rho(a[i], b[i]), a_leads=rho(a[i-1], b[i]), b_leads=rho(a[i], b[i-1]))


def _adjust(rows, probabilities):
    """Adjust unrounded two-sided Fisher p across ALL eligible pairs, including related ones."""
    if rows:
        for method in ('bh', 'by'):
            adjusted = false_discovery_control(probabilities, method=method)
            for row, q in zip(rows, adjusted, strict=True):
                row[method] = float(q)
    ends = [r['end'] for r in rows]
    return dict(first_end=min(ends, default=None), last_end=max(ends, default=None),
                nominal=sum(r['sig'] for r in rows),
                bh=sum(r['bh'] < .05 for r in rows), by=sum(r['by'] < .05 for r in rows),
                flips=sum(r['flip'] for r in rows), flips_by=sum(r['flip'] and r['by'] < .05 for r in rows))


def _details(books, selected):
    # A shared dictionary of actual (start, end) dates keeps the lazy shard small.
    # Revisit only the displayed pairs. No returns, observations or index levels leave this function.
    calendar = {}
    for r in selected:
        if 'intervals' in r:
            continue
        start, end, prefix = _intervals(books[r['a']], books[r['b']])
        start, end = start[-BASE-RECENT:], end[-BASE-RECENT:]
        moves = np.diff(prefix[-BASE-RECENT-1:, :2], axis=0)
        r['intervals'] = [calendar.setdefault((s, e), len(calendar)) for s, e in zip(start, end)]
        calendars = _calendars((r['a'], r['b']))
        r['lag250'] = _lag(start[:BASE], end[:BASE], moves[:BASE], calendars)
        r['lag20'] = _lag(start[BASE:], end[BASE:], moves[BASE:], calendars)
    return [[evolving.scanner._iso(int(s)), evolving.scanner._iso(int(e))] for s, e in calendar]


def build(mechanical):
    """Rank pairs by |rho_20 - rho_250| after evolving.build has filled evolving.CTX."""
    books = evolving.CTX["assets"]
    rows, probabilities = [], []
    for a, b in itertools.combinations(sorted(s for s in books if not excluded(s)), 2):
        sample = _intervals(books[a], books[b])
        if sample is None:
            continue
        start, end, prefix = sample
        n = len(end)
        if n < RECENT + BASE or evolving.pair_overdue(a, b, int(end[-1])):
            continue
        r20, n20 = _window_corr(prefix, n - RECENT, n)
        r250, n250 = _window_corr(prefix, n - RECENT - BASE, n - RECENT)
        if r20 is None or r250 is None:
            continue
        z = (math.atanh(max(-.999999, min(.999999, r20))) - math.atanh(max(-.999999, min(.999999, r250)))) \
            / math.sqrt(1 / (n20 - 3) + 1 / (n250 - 3))
        p = _p_two_sided(z)
        probabilities.append(p)
        rows.append(dict(a=a, b=b, flip=bool(r20 * r250 < 0), r250=round(r250, 4), r20=round(r20, 4), delta=round(r20 - r250, 4),
                         p=round(p, 6), sig=bool(p < 0.05), n20=n20, n250=n250,
                         end=evolving.scanner._iso(int(end[-1])), related=bool(mechanical.get(a + "__" + b))))
    adjustment = _adjust(rows, probabilities)
    shared = shared_components(books)
    adjustment['shared'] = sum(r['a'] + '__' + r['b'] in shared for r in rows)
    rows.sort(key=lambda r: (-abs(r["delta"]), r["a"], r["b"]))
    unrelated = [r for r in rows if not r["related"]]
    return dict(v=1, as_of=evolving.CTX["as_of"], recent=RECENT, base=BASE, pairs=len(rows),
                significant=sum(r["sig"] for r in unrelated),
                adjustment=adjustment, calendar=_details(books, unrelated[:TOP] + rows[:TOP]),
                unrelated=unrelated[:TOP], all=rows[:TOP])


EMAIL_TOP = 25
PER_SYMBOL = 3   # no symbol on more than 3 lines of a section, so one cluster cannot fill a list


def _vol(sym):
    return (evolving.CTX.get("meta", {}).get(sym) or {}).get("asset_class") == "vol"


def _spread(rows, skip_vol):
    """Drop vol-index legs (a 5% move in a vol index is noise) where asked; cap repeats per symbol."""
    count, out = {}, []
    for r in rows:
        if excluded(r["a"]) or excluded(r["b"]):
            continue
        if skip_vol and (_vol(r["a"]) or _vol(r["b"])):
            continue
        if count.get(r["a"], 0) >= PER_SYMBOL or count.get(r["b"], 0) >= PER_SYMBOL:
            continue
        count[r["a"]] = count.get(r["a"], 0) + 1; count[r["b"]] = count.get(r["b"], 0) + 1
        out.append(r)
    return out


def _pp(v):
    return f"{100 * v:+.1f}pp"


def _pct(v):
    return f"{100 * v:.0f}%"


def _rank_rows(stage, name):
    import json
    from pathlib import Path
    p = Path(stage) / "evolving" / "ranks" / f"{name}.json"
    doc = json.loads(p.read_text()) if p.exists() else {}
    side = doc.get("unrelated", {})
    rows = side.get("strengthening", []) + side.get("breaking_down", [])
    return sorted(rows, key=lambda r: (-abs(r["delta"]), r["a"], r["b"]))


def _one_per_pair(rows):
    seen, out = set(), []
    for r in rows:
        key = tuple(sorted((r["a"], r["b"])))
        if key in seen:
            continue
        seen.add(key); out.append(r)
    return out


def _split(r):
    """Joint hit rate full -> recent, its change, and that change split into legs (both legs trending) and the
    correlation component (excess joint). His ask 17 Dec 2026: every evolving line shows all three, as the Hybrid
    tab's Rankings and Attention Scanner do. Empty when the rank row predates the jf/jr/exf/exr fields."""
    if any(r.get(k) is None for k in ("jf", "jr", "exf", "exr")):
        return ""
    dj, dex = r["jr"] - r["jf"], r["exr"] - r["exf"]
    return f"joint {_pct(r['jf'])} to {_pct(r['jr'])} ({_pp(dj)}) = legs {_pp(dj - dex)} + correl {_pp(dex)}"


def _attention_lines(stage, n=EMAIL_TOP):
    """Section 5: the Hybrid tab's Attention Scanner (1Y cohort), balanced shortlist, vol indices left out as on the tab."""
    import json
    from pathlib import Path
    from .attention import balanced
    p = Path(stage) / "evolving" / "attention" / "1Y.json"
    if not p.exists():
        return []
    rows = [r for r in json.loads(p.read_text()).get("rows", []) if "vol" not in (r.get("ac"), r.get("bc"))
            and not excluded(r["a"]) and not excluded(r["b"])]
    labels = {"joint_surge": "Joint surge", "joint_drop": "Joint drop", "correl_rise": "Correl rise",
              "correl_fall": "Correl fall", "rho_flip": "Return rho flip", "extreme": "Extreme"}
    out = []
    for r in balanced(rows, n):
        move = f"{r['a']} {r['adir']} {r['amove']:g} with {r['b']} {r['bdir']} {r['bmove']:g}"
        sigs = " + ".join(labels.get(x, x) for x in (r.get("signals") or [r["signal"]]))
        rf, rr = r.get("rf"), r.get("rr")
        rho = f"rho {rf:+.2f} to {rr:+.2f}" if rf is not None and rr is not None else "rho n/a"
        score = f"score {r['score']:.0f}, " if r.get("score") is not None else ""
        out.append(f"{sigs}, {score}{r['tenor']}d tenor: {move}: {_split(r) or r.get('why', '')}, {rho} through {r['end']}")
    return out


YIELD = re.compile(r"(US|DE|UK|JP|FR|IT|AU|CA|KR|CN)\d+Y$")
EQUITY = set("SPX NDX RTY DJI SX5E DAX FTSE UKX CAC N225 NKY TPX KOSPI KS200 TAIEX TWSE HSI HSCEI CSI300 NIFTY ASX200 AS51 STI SOX "
             "MEXBOL IBOV JSE EEM EWZ FXI".split())


def _plain(r):
    """Which way a yield/equity correlation cuts for a bond holder. A yield is not a bond price: both 22 Dec 2026
    Takeaways read +0.73 (yields up with stocks) as "bonds do not hedge", the exact opposite."""
    pair = (r["a"], r["b"])
    if not (any(YIELD.fullmatch(x) for x in pair) and any(x in EQUITY for x in pair)) or abs(r["r20"]) < .2:
        return ""
    if r["r20"] > 0:
        return " [a YIELD against stocks: they now move together, so when stocks fall yields fall and bonds gain: bonds HEDGE equities]"
    return " [a YIELD against stocks: they now move opposite ways, so when stocks fall yields rise and bonds lose too: bonds DO NOT hedge equities]"


def email(stage, shift, attention=True):
    """Ready-to-send plain lines for the daily EVOLVING CORRELATIONS email (copied verbatim by the sender)."""
    sig = lambda r: "significant" if r["sig"] else "not significant"
    s1 = [f"{r['a']} / {r['b']}: rho {r['r250']:+.2f} (250d) to {r['r20']:+.2f} (last 20d), change {r['delta']:+.2f}, p {r['p']:.3f} through {r['end']}" + _plain(r)
          for r in _spread([x for x in shift["unrelated"] if x["sig"]], False)[:EMAIL_TOP]]
    def evo(name, metric, dedupe):
        rows = _rank_rows(stage, name)
        rows = _spread(_one_per_pair(rows) if dedupe else rows, True)
        out = []
        for r in rows[:EMAIL_TOP]:
            move = f"{r['a']} {r['adir']} {r['amove']:g} with {r['b']} {r['bdir']} {r['bmove']:g}"
            split = _split(r)
            if split:
                out.append(f"{move}: {split}, {sig(r)} through {r['end']}")
            elif metric == "joint":
                out.append(f"{move}: joint HR {_pct(r['full'])} full to {_pct(r['recent'])} recent ({_pp(r['delta'])}), {sig(r)} through {r['end']}")
            else:
                out.append(f"{move}: excess joint {_pp(r['full'])} full to {_pp(r['recent'])} recent ({_pp(r['delta'])}), {sig(r)} through {r['end']}")
        return out
    sections = [
        dict(title="1. Daily correlation, last 20 sessions vs the 250 before (significant shifts, largest first, at most 3 lines per asset)", lines=s1),
        dict(title="2. Correlation component, 1M tenor, last 3M vs full history, ranked by the correl change, one line per pair (joint hit rate full to recent, its change = legs (both legs trending) + correl (excess joint))", lines=evo("21_3M_excess", "excess", True)),
        dict(title="3. Joint hit rate, 1M tenor, last 3M vs full history, ranked by the joint change (same split: a large legs part means trending legs, not co-movement)", lines=evo("21_3M_joint", "joint", False)),
        dict(title="4. Correlation component, 1M tenor, last 1Y vs full history (slower regime shifts), one line per pair, same split", lines=evo("21_1Y_excess", "excess", True)),
    ]
    if attention:
        try:
            lines = _attention_lines(stage)
        except Exception as exc:  # optional section: never block the Hybrid publication (Codex P1, PR #642)
            print(f"Attention email section skipped: {type(exc).__name__}: {exc}", flush=True)
            lines = []
        if lines:
            sections.append(dict(title="5. Attention scanner, 1Y cohort, balanced shortlist (joint surge/drop, correl rise/fall, return rho flip; as on the Hybrid tab)", lines=lines))
    return sections
