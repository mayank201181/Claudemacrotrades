"""Alternative data tab: fetch each series in registry.SERIES, compute its comparisons (core.py) and publish
derived numbers to the alt-data branch, which site/altdata.js and the Takeaways desk pack / input bundle read.

Run: python -m altdata.build --out out
Writes out/alt.json (every panel) and out/alt_summary.txt (one line per series for the digests). A series that
fails to fetch keeps its last published value, dated and marked "kept", when the last publication is readable (or
the registry holds a seed file); otherwise the panel carries an error line. The job fails only when every series failed.
"""
import argparse
import datetime as dt
import json
import pathlib
import sys
import traceback

from . import core
from .sources import customs
from .sources.http import get
from .registry import SERIES

SGT = dt.timezone(dt.timedelta(hours=8))
PUBLISHED = "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/alt-data/alt.json"
KEPT = " [kept: "
TRADE_VALUES = {"kr_exp10", "kr_imp10", "kr_exp20", "kr_imp20", "tw_orders"}


def pc(x, nd=1, signed=True):
    if x is None:
        return "n/a"
    return f"{x * 100:+.{nd}f}%" if signed else f"{x * 100:.{nd}f}%"


def ordinal_pct(p):
    if p is None:
        return "pct n/a"
    n = int(round(p))
    suf = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suf} pct"


def state(latest_date, max_lag, today):
    age = (today - dt.date.fromisoformat(latest_date)).days
    return ("current" if age <= max_lag else f"STALE by {age - max_lag} days"), age


def read(spec, res):
    """One plain sentence per series: the comparison, never a raw level alone."""
    L = res["latest"]
    k = spec["kind"]
    if k == "flash":
        return customs.summary(L, spec["unit"])
    if k == "daily" and spec.get("compact"):
        flip = f"; 28-day YoY turned {L['flip28']} in the last {L['flip_days']} days" if L.get("flip28") else ""
        return (f"28-day YoY {pc(L['yoy28_adj'])} ({ordinal_pct(L.get('pct_yoy28_adj'))} since {L['pct_start'][:4]}), "
                f"91-day {pc(L['yoy91'])} ({ordinal_pct(L['pct_yoy91'])}), 7-day {pc(L['yoy7_adj'])}; "
                f"vs 2019 {pc(L['vs2019_7'])}{flip}"
                + (f" ({L['holiday']} window: same days around last year's holiday)" if L.get("holiday") else ""))
    if k == "daily":
        m = L.get("mtd") or {}
        yrs = L.get("seasonal_years") or []
        rank = (f"; this week's 7-day average ranks {L['seasonal_rank']} of {len(yrs)} clean years (1 = highest) "
                f"({', '.join(str(y) for y in yrs)})") if L.get("seasonal_rank") else ""
        mtd = (f"; month to date ({m['days']} days) {m['diff']:+,} {spec.get('unit', '').split(' /')[0] or 'units'} / {pc(m['yoy'])} day-of-week aligned, "
               f"{pc(m['yoy_adj'])} holiday-adjusted") if m else ""
        return (f"7-day YoY {pc(L['yoy7_adj'])} holiday-adjusted ({pc(L['yoy7'])} day-aligned; "
                f"{ordinal_pct(L['pct_yoy7_adj'])} since {L['pct_start'][:4]}), 28-day {pc(L['yoy28_adj'])}, "
                f"91-day {pc(L['yoy91'])} ({ordinal_pct(L['pct_yoy91'])}); vs 2019 {pc(L['vs2019_7'])}{mtd}{rank}"
                + (f". Inside the {L['holiday']} window: comparator is the same day relative to last year's holiday" if L.get("holiday") else ""))
    if k == "weekly":
        lvl = ""
        if res.get("level"):
            lv = res["level"]["latest"]
            lvl = f"; 4-week level at the {ordinal_pct(lv['pct'])} since {lv['pct_start'][:4]} (pandemic excluded)"
        rank = (f"4-week average ranks {L['seasonal_rank']} of {len(L['seasonal_years'])} for this week of the year"
                if L.get("seasonal_rank") else "4-week rank unavailable")
        base = f" vs week ending {L['week_comp']}" if L.get("week_comp") else ""
        return (f"4-week avg YoY {pc(L['yoy4'])} ({ordinal_pct(L['pct_yoy4'])} since {L['pct_start'][:4]}), "
                f"13-week {pc(L['yoy13'])} ({ordinal_pct(L['pct_yoy13'])}); week YoY {pc(L['wk_yoy'])}{base}; "
                f"{rank}{lvl}")
    p = spec.get("params", {})
    if p.get("base"):
        change = f"{L['chg']:+.1f} pts" if L["chg"] is not None else "n/a"
        return (f"{pc(L['vs_base'])} vs 1 Feb 2020; YoY {pc(L['yoy'])}; {change} over {L['chg_days']} days; "
                f"level at the {ordinal_pct(L['pct'])} since Feb 2020 (pandemic excluded)")
    unit = "pp" if spec.get("id") == "wei" or spec.get("unit", "").startswith("%") else spec.get("unit", "units")  # a rate changes in points
    change = f"{L['chg']:+.2f} {unit}" if L["chg"] is not None else "n/a"
    if spec.get("id") in TRADE_VALUES:
        base = f" vs {L['yoy_date']}" if L.get("yoy_date") else ""
        return (f"YoY {pc(L['yoy'])}{base} · {change} over {L['chg_days']} days · "
                f"level at the {ordinal_pct(L['pct'])} since {L['pct_start'][:4]} (pandemic excluded)")
    prior = f"{L['value'] - L['yoy_diff']:.2f}" if L["yoy_diff"] is not None else "n/a"
    mark = "%" if unit == "pp" else ""
    return (f"{L['value']:.2f}{mark} vs {prior}{mark if prior != 'n/a' else ''} a year ago; {change} over {L['chg_days']} days; "
            f"{ordinal_pct(L['pct'])} since {L['pct_start'][:4]} (pandemic excluded)")


def one(spec, today, now=None):
    if spec["kind"] == "flash":
        cutoff = min(now or dt.datetime.now(SGT), dt.datetime.combine(today, dt.time.max, SGT))
        latest = spec["fetch"](cutoff)
        day = dt.date.fromisoformat(latest["date"])
        due = dt.datetime.fromisoformat(latest["expires_at"])
        st = "current" if cutoff < due else f"STALE by {1 + (today - due.date()).days} days"
        return dict(latest=latest, state=st, age_days=(today - day).days,
                    max_lag=(due.date() - day).days, read=read(spec, {"latest": latest}))
    s = spec["fetch"]()
    k = spec["kind"]
    if k == "daily":
        res = core.daily(s, **spec.get("params", {}))
    elif k == "weekly":
        res = core.weekly(s, **spec.get("params", {}))
        if spec["id"] == "claims" and res["latest"]["avg4"] is not None:
            s4 = s.sort_index().rolling(4).mean().dropna()
            s4 = s4[[all(d - dt.timedelta(weeks=k) in s.index for k in (1, 2, 3)) for d in s4.index]]
            res["level"] = core.level(s4, pct_start=dt.date(2000, 1, 1), chart_days=0, window_days=28)
            res["level"].pop("hist", None)
    else:
        res = core.level(s, **spec.get("params", {}))
    st, age = state(res["latest"]["date"], spec["max_lag"], today)
    return dict(res, state=st, age_days=age, read=read(spec, res))


def published():
    """The last publication by series id, for series whose publisher does not answer. Best effort: {} if unreadable."""
    try:
        return {p["id"]: p for p in get(PUBLISHED, timeout=30, tries=2).json()["series"]}
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        return {}


def keep(spec, prior, today, error):
    """The newest value still held for a series that failed: last publication or the registry's seed file. None if
    neither fits. The state is worked out again for today, so a kept value goes STALE like any other. Flash releases
    are never kept: their validity ends with the next release."""
    if spec["kind"] == "flash":
        return None
    held = []
    if prior and not prior.get("error") and all(prior.get(k) == spec[k] for k in ("kind", "unit", "url")):
        try:
            res = {k: prior[k] for k in ("latest", "hist", "overlay", "level") if k in prior}
            read_ = prior["read"].split(KEPT)[0]
            st, age = state(prior["latest"]["date"], spec["max_lag"], today)
            held.append(dict(res, state=st, age_days=age, read=read_))
        except (KeyError, TypeError, ValueError, AttributeError):
            traceback.print_exc()
    if spec.get("seed"):
        try:
            held.append(one(dict(spec, fetch=spec["seed"]), today))
        except Exception:  # noqa: BLE001
            traceback.print_exc()
    held = [h for h in held if h["age_days"] >= 0]
    if not held:
        return None
    best = max(held, key=lambda h: h["latest"]["date"])
    return dict(best, kept=error, read=f"{best['read']}{KEPT}publisher did not answer this run]")


def summary_line(p):
    head = f"{p['id']} | {p['name']} ({p['country']}) | as of {p.get('as_of', 'n/a')} | max lag {p['max_lag']}d | "
    if p.get("error"):
        return head + f"UNAVAILABLE ({p['error']})"
    return head + f"{p['state']} | {p['read']}" + (f" | touches: {p['touches']}" if p.get("touches") else "")


def alerts(panels):
    """Series at an extreme of their own history or turning. Facts for the Takeaways, not signals: none is tested.
    Daily series: 28-day YoY at or beyond the 95th/5th percentile with the 91-day YoY on the same side (80th/20th),
    or the 28-day YoY changed sign in the last 14 days and now sits at least 2% from zero. Weekly series: 4-week
    YoY at or beyond the 90th/10th percentile. Level series (Indeed, WEI) only where the registry sets alert=True:
    postings indexes trend for years, so their level percentile is not news."""
    out = []
    for p in panels:
        if p.get("error") or p.get("state") != "current":
            continue
        L = p.get("latest") or {}
        why = []
        if p["kind"] == "daily":
            v, pct, p91 = L.get("yoy28_adj"), L.get("pct_yoy28_adj"), L.get("pct_yoy91")
            if pct is not None and p91 is not None and ((pct >= 95 and p91 >= 80) or (pct <= 5 and p91 <= 20)):
                why.append(f"28-day YoY {pc(v)} at the {ordinal_pct(pct)} of its own history, 91-day {pc(L.get('yoy91'))} "
                           f"({ordinal_pct(p91)})")
            if L.get("flip28") and v is not None and abs(v) >= 0.02:
                why.append(f"28-day YoY turned {L['flip28']} to {pc(v)} in the last {L['flip_days']} days")
        elif p["kind"] == "weekly":
            v, pct = L.get("yoy4"), L.get("pct_yoy4")
            if pct is not None and (pct >= 90 or pct <= 10):
                why.append(f"4-week YoY {pc(v)} at the {ordinal_pct(pct)} of its own history")
        elif p.get("alert"):
            pct = L.get("pct")
            if pct is not None and (pct >= 90 or pct <= 10):
                why.append(f"level {L.get('value')} at the {ordinal_pct(pct)} since {L.get('pct_start', '')[:4]}")
        if why:
            out.append(f"! {p['id']} | {p['name']} ({p['country']}) | as of {p['as_of']} | " + "; ".join(why)
                       + (f" | touches: {p['touches']}" if p.get("touches") else ""))
    return out


def build(today=None, prior=None):
    now = dt.datetime.now(dt.timezone.utc)
    today = today or now.astimezone(SGT).date()
    panels, errors = [], []
    for spec in SERIES:
        meta = {k: spec[k] for k in ("id", "name", "group", "country", "kind", "unit", "better", "max_lag", "source", "url", "why")}
        meta["touches"] = spec.get("touches", "")
        meta["alert"] = bool(spec.get("alert"))
        try:
            res = one(spec, today, now)
            panels.append(dict(meta, as_of=res["latest"]["date"], **res))
        except Exception as e:  # noqa: BLE001
            if spec["kind"] == "flash":
                message = "No verified pair of consecutive releases"
            else:
                traceback.print_exc()
                message = str(e)[:160]
            errors.append(spec["id"])
            message = f"{type(e).__name__}: {message}"
            res = keep(spec, (prior or {}).get(spec["id"]), today, message)
            panels.append(dict(meta, as_of=res["latest"]["date"], **res) if res else dict(meta, error=message))
    doc = dict(built_at=now.isoformat(timespec="seconds"), today_sgt=today.isoformat(), series=panels, errors=errors)
    lines = [f"ALT DATA {now:%Y-%m-%dT%H:%MZ} (built {today.isoformat()} SGT) | one line per series: id | name | as of | "
             "max lag | state at build | comparison read. Descriptive context, no tested edge; recompute STALE from "
             "'as of' + 'max lag' against your own date."]
    al = alerts(panels)
    doc["alerts"] = al
    lines.append(f"ALERTS ({len(al)}): daily series with the 28-day YoY at the 95th/5th percentile of their own history "
                 "(91-day on the same side) or turning sign; weekly series with the 4-week YoY at the 90th/10th. Check each against the theme and any card on "
                 "the markets it touches (R93).")
    lines += al or ["! none today"]
    lines += [summary_line(p) for p in panels]
    return doc, "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out")
    a = ap.parse_args()
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    doc, txt = build(prior=published())
    (out / "alt.json").write_text(json.dumps(doc, separators=(",", ":")) + "\n")
    (out / "alt_summary.txt").write_text(txt)
    print(txt)
    if len(doc["errors"]) == len(SERIES):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
