"""Render readable tables of pre-event splits and the closest past observations."""
from pathlib import Path
import pandas as pd

CODE = Path("code")
TITLES = {
    "holiday": ("Holiday", "Last close before 22 Dec to January close #1 / #10, by December year. "
                "US10Y changes are in yield bp. Other moves are simple %. Secondary KRW and gold rankings "
                "restrict the full ranking to the indicated trend without rescaling."),
    "boj": ("BoJ", "D0 17:00 NY after the hike to USDJPY closes +5 / +10 / +20, %. D0 itself is the change "
            "from the preceding 17:00 close. Pre-state uses MoF observation dates. See the event file for the "
            "lagged publication check and intervention flags."),
    "bot": ("Thailand", "Last pre-decision close through the first post-decision close plus one / five "
            "observed sessions, %. The gap uses the best available expectation in bp. It is usually a "
            "calendar forecast. All decisions enter the splits, scheduled meetings enter the ranking."),
    "pce": ("PCE", "Last pre-release mark to the first mark after. US2Y moves in bp, others in log %. "
            "Splits show the slope per +1 prior-three-year SD, with an intercept. A blank slope has "
            "fewer than five usable observations or no shock variation. Nearest rows show actual moves "
            "and the signed standardized surprise."),
    "exports": ("Exports", "Last pre-release NY noon or Seoul close to the first mark after Korea’s "
                "full-month release / one / five further sessions, %. Reference month and surprise "
                "in percentage points versus the C03 quote. Splits pool all surprise signs here."),
    "cpi": ("CPI", "Last pre-release NY noon or Seoul close to the first mark after Korea CPI / "
            "one / five further sessions, %. Surprise in headline y/y percentage points. The second "
            "ranking uses only December reference months. Splits here use all months."),
    "funding": ("Funding", "Latest published mark at the close before the final five fixing dates to "
                "the last / highest of the five, then final to first January fixing. For overnight repo, "
                "use that pre-window day’s total, available same day. Changes in bp except repo awards "
                "in USD bn. The CFTC column uses one-month SOFR futures throughout."),
    "gaps": ("Gaps", "21 Dec–2 Jan inclusive, 2005–25 seasons. Gap from prior close to event close, "
             "then unadjusted return to fifth following close, %. Splits condition on hits. Session "
             "rankings also include non-hits. Four SPX hits and no DXY hits exist, so the hit-only "
             "rankings stop there."),
}
OUT = {"holiday": ["j1", "j10"], "boj": ["d5", "d10", "d20"], "bot": ["d1", "d5"],
       "pce": ["d0"], "exports": ["d0", "d1", "d5"], "cpi": ["d0", "d1", "d5"],
       "funding": ["to_last", "to_peak", "last_to_first_jan"], "gaps": ["post5_pct"]}
LABELS = {"holiday": "Jan close #1 / #10", "boj": "+5 / +10 / +20", "bot": "+1 / +5",
          "pce": "D0", "exports": "D0 / +1 / +5", "cpi": "D0 / +1 / +5",
          "funding": "Last / peak / Jan", "gaps": "+5"}
DIVS = [
    ("w", "5 marks", (">", "<", "=")), ("m", "21 marks", (">", "<", "=")),
    ("zw", "5-mark z", ("<-1", "-1..+1", ">+1")),
    ("zm", "21-mark z", ("<-1", "-1..+1", ">+1")),
    ("ma50", "50 MA", (">", "<=")), ("ma200", "200 MA", (">", "<=")),
    ("y5", "2y 5 marks", (">", "<=")), ("y21", "2y 21 marks", (">", "<=")),
    ("rv", "20d RV", (">", "<=")), ("net", "Fund net", (">", "<=")),
    ("pctile", "Net rank", (">", "<=")), ("change", "Net change", (">", "<="))]
DISPLAY = {"SOFR_over_reserve_bp": "SOFR less IOER or IORB", "standing_proxy_bn": "Standing repo proxy"}


def read(name):
    return pd.read_csv(CODE / (name + ".csv"))


def fmt(x, n=2, signed=True):
    if pd.isna(x):
        return "—"
    x = float(x)
    if abs(x) < .5 * 10 ** -n:
        x = 0.
    return (f"{x:+.{n}f}" if signed and x else f"{x:.{n}f}").replace("-", "−")


def trend(x):
    return "—" if pd.isna(x) else ("A" if x else "B")


def details(key, r):
    if key == "holiday":
        return f"{int(r.dec_year)} · {fmt(r.mtd)}"
    if key == "boj":
        return f"{r.date} · {fmt(r.d0)}"
    if key == "bot":
        return f"{r.date} · {fmt(r.gap_bp, 0)}"
    if key == "pce":
        return f"{r.release_date} · {fmt(r.z)}"
    if key == "exports":
        return f"{r.month} · {fmt(r.surprise, 1)}"
    if key == "cpi":
        return f"{r.date} · {fmt(r.surprise, 1)}"
    if key == "funding":
        return f"{int(r.year)}"
    return f"{r.date} · {fmt(r.gap_pct)}"


def comparison(key, inp, asset):
    """Counts by outcome can differ after session limits. Keep all distinct counts."""
    if key == "pce":
        inp = inp.rename(columns={"split": "feature"})
        inp["outcome"] = "d0"
    if "sample" in inp:
        inp = inp[inp["sample"].eq("all")]
    if key == "exports":
        inp = inp[inp.surprise.eq("all")]
    col = "slope_1sd" if key == "pce" else "median"
    inp = inp.set_index(["feature", "bucket", "outcome"])
    places = 3 if key == "pce" or asset == "standing_proxy_bn" else 2
    out = ["| Prior state | Up | Down | Flat |",
           "|---|---:|---:|---:|"]

    def value(feature, bucket):
        rows = [inp.loc[(feature, bucket, o)] for o in OUT[key]]
        counts = [str(int(t.n)) for t in rows]
        label = counts[0] if len(set(counts)) == 1 else "/".join(counts)
        result = " / ".join(fmt(t[col], places) for t in rows)
        return f"{result} ({label})" if any(int(c) for c in counts) else "— (0)"

    for feature, label, buckets in DIVS:
        if feature == "zw":
            out += ["| **Size** | **z < −1** | **−1 to +1** | **z > +1** |"]
        if feature == "ma50":
            out += ["| **Other splits** | **Above** | **At or below** | **Cut** |"]
        parts = [value(feature, b) for b in buckets]
        if len(parts) == 2:
            parts.append({"ma50": "MA", "ma200": "MA", "pctile": "50th",
                          "rv": "1×"}.get(feature, "0"))
        out.append("| " + " | ".join([label] + parts) + " |")
    return out


def closest(key, rows, asset):
    label = {"holiday": "Year · Dec move", "boj": "Hike · D0", "bot": "Meeting · gap",
             "pce": "Release · z", "exports": "Month · gap", "cpi": "Release · gap",
             "funding": "Turn", "gaps": "Day · gap"}[key]
    last = LABELS[key]
    out = [f"| Rank | Pre close | 5 / 21 | MA | 2y bp 5 / 21 | RV× | Net k | {label} | {last} |",
           "|---:|---|---:|:---:|---:|---:|---:|---|---:|"]
    dec = 3 if key == "pce" or asset == "standing_proxy_bn" else 2
    for n, r in enumerate(rows.itertuples(), 1):
        assert int(r.rank) == n and r.blocks >= 3
        cols = [str(n), r.pre, f"{fmt(r.w, dec)} / {fmt(r.m, dec)}",
                trend(r.ma50) + trend(r.ma200), f"{fmt(r.y5, 1)} / {fmt(r.y21, 1)}",
                fmt(r.rv, signed=False), fmt(getattr(r, "net", float("nan"))/1000, 1),
                details(key, r), " / ".join(fmt(getattr(r, o), dec) for o in OUT[key])]
        out.append("| " + " | ".join(cols) + " |")
    return out


def snapshot(key):
    """Show the state being matched, with the same controls and units as historical rows."""
    base, field, value = {
        "holiday": ("holiday_windows", "dec_year", 2026),
        "boj": ("boj_events", "date", "2026-12-18"),
        "bot": ("bot_states", "date", "2026-12-23"),
        "pce": ("pce_nearest", "rank", 0),
        "exports": ("exports_nearest", "rank", 0),
        "cpi": ("cpi_nearest", "sample", "snapshot"),
        "funding": ("funding_windows", "year", 2026),
        "gaps": ("gaps_nearest", "rank", 0),
    }[key]
    data = read(base)
    data = data[data[field] == value].copy().rename(columns={"state_series": "asset"})
    if key == "boj":
        data["asset"] = "USDJPY"
    date = "2026-12-17" if key == "boj" else "2026-12-18"
    assert data.pre.eq(date).all() and data.asset.is_unique
    rate = {"boj": "JGB", "exports": "KTB", "cpi": "KTB"}.get(key, "US")
    out = [f"**[State at {date}]({base}.csv)**", "",
           f"| Asset | Level | 5 / 21 | MA | {rate} 2y bp 5 / 21 | RV× | Net k | Rank % |",
           "|---|---:|---:|:---:|---:|---:|---:|---:|"]
    for r in data.itertuples():
        precision = {"EURUSD": 5, "AUDUSD": 5, "USDJPY": 3, "DXY": 3, "standing_proxy_bn": 3}
        places = 3 if r.asset == "standing_proxy_bn" else 2
        unit = {"US2Y": "%", "US10Y": "%", "BGCR": "%", "TGCR": "%",
                "standing_proxy_bn": " bn", "SOFR_over_reserve_bp": " bp"}.get(r.asset, "")
        level = f"{r.level:,.{precision.get(r.asset, 2)}f}" + unit
        fields = [DISPLAY.get(r.asset, r.asset), level, f"{fmt(r.w, places)} / {fmt(r.m, places)}",
                  trend(r.ma50)+trend(r.ma200), f"{fmt(r.y5, 1)} / {fmt(r.y21, 1)}",
                  fmt(r.rv, signed=False), fmt(getattr(r, 'net', float('nan'))/1000, 1),
                  fmt(getattr(r, 'pctile', float('nan')), 1, signed=False)]
        out.append("| " + " | ".join(fields) + " |")
    comments = {
        "holiday": "Gold and Brent use the 17 Dec US 2y control. The 10y futures observation is "
                   "14 Dec, released 16 Dec, before the CMT cutoff.",
        "boj": "JPY positioning is 14 Dec, released on the 16th. The latest published 2y move by "
               "the 17 Dec NY close was flat over five observations.",
        "bot": "SET uses the 17 Dec US 2y control. The cash series lacks 16 Dec.",
        "funding": "Rates are effective 17 Dec, stale by 1 day. Awards are effective 18 Dec. The "
                   "large awards RV ratio reflects a low historical median.",
        "gaps": "Brent uses the 17 Dec US 2y control, before the settlement cut.",
    }
    if key in comments:
        out += ["", comments[key]]
    return out + [""]


def build():
    lines = ["# Pre-event comparisons", "",
             "[Return to the scan](../stands_out.md) · [Clocks and ranking rules](README.md)", "",
             " · ".join(f"[{label}](#{label.lower()})" for label, _ in TITLES.values()), "",
             "Splits show median outcomes with **n in parentheses**. PCE uses slopes. A single n covers "
             "all columns when equal. The first two rows separate strictly positive, negative and flat moves. "
             "Size uses the prior 252 comparable moves. Other rows compare above vs at or below the indicated cut.", "",
             "Nearest setups are ordered by C12 distance to the 18 Dec 2026 snapshot, or the 17 Dec pre-close "
             "for BoJ. MA gives 50 then 200, with A above and B at or below. Net k is leveraged funds in "
             "thousands of futures contracts. Rank % is the three-year net percentile. The 16 Dec report was released 18 Dec. Earlier cuts are indicated. Missing fields remain blank or dashed. Price changes over 5 and "
             "21 observations are simple %, yields and spreads are bp and awards are USD bn. RV is 20-session "
             "realized volatility relative to its preceding 252-session median.", ""]
    for key, (title, desc) in TITLES.items():
        base = "boj_events" if key == "boj" else key + "_nearest"
        near, sp = read(base), read(key + "_splits")
        if key == "boj":
            near = near.rename(columns={"pre_rank": "rank"}).assign(asset="USDJPY")
            sp["asset"] = "USDJPY"
        if key == "funding":
            near, sp = [df.rename(columns={"state_series": "asset"}) for df in [near, sp]]
        near = near[near["rank"] > 0].copy()
        pool = {"holiday": "neighbour_pool", "cpi": "sample", "gaps": "sample"}.get(key)
        lines += ["## " + title, "", desc, "",
                  f"[Complete splits]({key}_splits.csv) · [Dates and distances]({base}.csv)", ""]
        lines.extend(snapshot(key))
        for asset in sp.asset.unique():
            sub = near[near.asset == asset]
            lines.extend(["### " + DISPLAY.get(asset, asset), "", f"**{LABELS[key]}**", ""])
            lines.extend(comparison(key, sp[sp.asset == asset], asset))
            groups = sub.groupby(pool, sort=False) if pool else [("all", sub)]
            for name, x in groups:
                assert 5 <= len(x) <= 10 or (key == "gaps" and asset == "SPX" and len(x) == 4)
                name = {"same ma200": "below 200-day mean", "same ma50": "below 50-day mean"}.get(name, name)
                lines.extend(["", f"**Closest setups · {name} (n={len(x)})**", ""])
                lines.extend(closest(key, x, asset))
            lines.append("")
    (CODE / "pre_event.md").write_text("\n".join(lines).rstrip() + "\n")


if __name__ == "__main__":
    build()
