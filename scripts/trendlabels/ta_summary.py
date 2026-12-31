"""One derived-only row per market, from the very observations used in this run."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
import json
import math
import re

from technicals.indicators import CATALOG
from technicals.feeds import FUTURES
from . import ta_metrics as m
from . import ta_sources as sources
from . import trendlabels as tl
from .flip_distances import PROXY_NOTE, flip_distances
from .breadth import build_breadth
from .ratio_rows import SPECS
from .divergence import build_divergence
from .changes import build_changes, changes_text
from .trend_grid import grid_fields
from .two_frames import two_frames
from . import trend_stats

LIMIT = 12_000
STUDIES = {s["id"] for s in CATALOG}


@dataclass
class Panel:
    labels: dict
    frames: dict
    classes: dict
    origins: dict
    inputs: dict
    states: dict = field(default_factory=dict)
    companions: dict = field(default_factory=dict)
    native: dict = field(default_factory=dict)
    ratios: dict = field(default_factory=dict)
    drivers: dict = field(default_factory=dict)

    @property
    def as_of(self):
        return self.labels["generated_utc"]

    @classmethod
    def from_inputs(cls, labels, bars, tech, inputs):
        p = cls(labels, *sources.canonical(tech, bars, labels), inputs)
        # Convert to bp only for distances and cross-market work. Binary
        # rounding across units can change a strict TL1 band comparison.
        p.native = {a["id"]: bars[a["id"]] for a in tl.ASSETS
                    if a["cls"] == "rates" and a["id"] in bars}
        return p


def comparison(snapshot, key, last, as_of):
    rec = snapshot.get("rows", {}).get(key)
    if not rec or not rec.get("D") or not rec["last_bar_date"]:
        return None
    if not sources.current_as_of(rec, "as_of", as_of):
        return None
    source_day = rec["last_bar_date"]
    lag = sources.stale(key, date.fromisoformat(source_day), as_of)
    d = rec["D"]
    if d["net"] is not None and (type(d["net"]) is not int or not -5 <= d["net"] <= 5):
        raise ValueError("Invalid Technicals net")
    if any(type(v) is not int or abs(v) > 10 for v in
           (d["change_1"], d["change_5"]) if v is not None):
        raise ValueError("Invalid Technicals comparison")
    if not set(d["new"]) <= STUDIES:
        raise ValueError("Invalid Technicals flag")
    return dict(as_of=rec["as_of"], last_bar_date=source_day, sessions_behind=lag,
                matched=bool(source_day == last and lag == 0 and rec["status"] == "fresh"),
                net=d["net"], prior_date=d.get("prior_date"), change_1=d["change_1"], change_5=d["change_5"], new=d["new"])


def sentence(row):
    if row["status"] == "unavailable":
        return "No completed bar available."
    parts = []
    if row["sessions_behind"]:
        lag = row["sessions_behind"]
        parts.append(f'{lag} session{"s" if lag != 1 else ""} behind')
    if row.get("short"):
        age = row["ages"]["short"]
        text = f'{row["primary"] or "Unknown"} primary, {row["short"].lower()} {age["days"]}d'
        if age["pct"] is not None:
            text += f' (age p{age["pct"]:.0f})'
        parts.extend([text, row["momentum"].lower()])
    e = row.get("extension", {}).get("20")
    if e and e["pct"] is not None and e["atr"] is not None:
        parts.append(f'{e["atr"]:+.1f} ATR vs MA20 (p{e["pct"]:.0f})')
    if row.get("close_pct_5y") is not None:
        parts.append(f'close p{row["close_pct_5y"]:.0f} vs own history')
    c = row["confluence"]
    if c and c["matched"] and c["net"] is not None and c["change_5"] is not None:
        parts.append(f'net {c["net"]:+d}/5 ({c["change_5"]:+d} over 5 sessions)')
    return ", ".join(parts) + "." if parts else "Insufficient completed history."


def grid_row(panel, symbol, cls, f, hist, label, spread):
    """Trend grid columns (owner's layout, 18 Dec 2026). Descriptive extra: never blocks the release."""
    if not hist or symbol == "VIX":
        return None
    try:
        native = symbol in panel.native
        closes = [b[1] for b in panel.native[symbol]] if native else list(f.close)
        if hist[-1]["level"] != closes[-1]:
            raise ValueError("grid closes do not end on the state bar")
        # Native TL1 yields are in % points (x100 to bp); Technicals yields and yield spreads are already bp.
        bp_scale = 100 if native else 1 if (cls == "rates" or spread) else None
        out = grid_fields(hist, closes, band=tl.BAND[m.spec(symbol, cls)["cls"]], bp_scale=bp_scale)
        kind = "rates" if native else "bp" if bp_scale else cls
        prev = hist[-2] if len(hist) > 1 else None
        st = (label or {}).get("stats") or trend_stats.stats(hist, kind, tl.changes(prev, hist[-1]))
        if st:
            out["score"] = st.get("attention")
            if st.get("kind") == "counter":
                out["revert"] = dict(n=st["episodes"], realigned=st["realigned"],
                                     pct=round(100 * st["realigned"] / st["episodes"]) if st["episodes"] else None)
        return out
    except Exception as e:  # noqa: BLE001
        return dict(error=type(e).__name__)


def frames2_row(symbol, cls, f, hist, ratio):
    """Daily against weekly. Descriptive extra: never blocks the release."""
    if symbol == "VIX":
        return None
    try:
        return two_frames(symbol, cls, f, hist, calendar=ratio.calendar if ratio else None)
    except Exception as e:  # noqa: BLE001
        return dict(error=type(e).__name__)


def row_for(panel, symbol, label):
    cls = panel.classes[symbol]
    ratio = SPECS[symbol] if cls == "ratio" else None
    key = m.TECH_ID.get(symbol, symbol)
    if ratio and symbol not in {"US2Y10Y", "US5Y30Y", "VIX"}:
        key = None
    f = panel.frames.get(symbol)
    if f is not None and f.empty:
        f = None
    last = f.index[-1].date().isoformat() if f is not None else None
    if label:
        if last != label["last_date"]:
            raise ValueError(f"{symbol}: different bar dates in the same release")
        behind = label["sessions_behind"]
    else:
        behind = sources.stale(key, date.fromisoformat(last), panel.as_of) if last else None
    status = "unavailable" if last is None else "stale" if behind else "fresh"
    c = comparison(panel.inputs.get("technical", {}), key, last, panel.as_of)
    if last is None and c is not None:
        last, behind = c["last_bar_date"], c["sessions_behind"]
        status = "stale" if behind else "partial"
        c["matched"] = False
    tech_meta = panel.inputs.get("technical", {}).get("rows", {}).get(key, {})
    note = (label or {}).get("note") or ""
    if not (note in {tl.PROVISIONAL, tl.UNVERIFIED} or note.startswith("thin FX,")):
        note = tech_meta.get("bar_note") if not label else None
        if note not in {tl.PROVISIONAL, tl.UNVERIFIED}:
            note = None
    row = dict(asset=symbol, technical_id=key, cls=cls, as_of=panel.as_of,
               last_bar_date=last, sessions_behind=behind, status=status,
               origin=panel.origins.get(symbol), bars=len(f) if f is not None else 0,
               roll_sensitive=key in FUTURES or symbol in {"COPPER_GOLD", "GOLD_SILVER"}, bar_note=note,
               history_warning=bool(tech_meta.get("history_warning")),
               primary=None, short=None, momentum=None, mom_state=None, read=None, ages={},
               flips=None, extension={}, rsi14=None, rv20=None, range52=None, agreement=None, frames2=None,
               confluence=c, cftc=sources.positioning(symbol, panel.inputs.get("cftc", {}), panel.as_of),
               laggard=sources.laggard(symbol, panel.inputs.get("laggards", {}), last))
    if f is not None:
        # A current isolated last print can establish a date but cannot
        # establish TL1 short direction before its 35-session warmup.
        if len(f) < 35 and row["status"] == "fresh":
            row["status"] = "partial"
        if (f.index.has_duplicates or not f.index.is_monotonic_increasing or f.index.hasnans
                or not all(math.isfinite(x) for x in f.close) or last > panel.as_of[:10]):
            raise ValueError(f"{symbol}: invalid history or cutoff")
        if ((f.high < f.close) | (f.low > f.close) | (f.low > f.high)).any():
            raise ValueError(f"{symbol}: inconsistent candle range")
        hist = (tl.compute(m.spec(symbol, cls), panel.native[symbol])[0]
                if symbol in panel.native else m.states_for(symbol, cls, f))
        if label and panel.origins.get(symbol) == "technicals_then_tl1":
            # Extended history must never change the production TL1 label. ER's
            # benchmark is particularly sensitive to additional early samples.
            if hist[-1]["short_days"] != label["short_days"] or any((
                hist[-1]["mom"] != label["mom_state"],
                tl.read_tag(m.spec(symbol, cls), hist[-1]) != label["read"],
            )):
                raise ValueError(f"{symbol}: added history changed the TL1 state")
        panel.states[symbol] = hist
        row.update(m.label_fields(symbol, cls, hist, label))
        spread = bool(ratio and ratio.kind == "spread") or symbol in {"US2Y10Y", "US5Y30Y", "US2Y30Y"}
        row.update(m.measurements(f, bp=cls == "rates" or spread))
        row["range52"] = m.year_range(f)
        if symbol != "VIX":
            row["flips"] = flip_distances(f, signed=spread, yield_rate=cls == "rates" and not spread)
        elif ratio:
            row["close_pct_5y"] = panel.ratios[symbol]["close_pct_5y"]
            for ext in row["extension"].values():
                ext["atr"] = None
        row["agreement"] = m.agreement(symbol, cls, f, hist[-1]["short"] if hist else None,
                                       calendar=ratio.calendar if ratio else None)
        row["frames2"] = frames2_row(symbol, cls, f, hist, ratio)
        row["grid"] = grid_row(panel, symbol, cls, f, hist, label, spread)
    row["line"] = sentence(row)
    return row


def build(panel):
    by_id = {r["asset"]: r for r in panel.labels["rows"]}
    rows = [row_for(panel, key, by_id.get(key)) for key in sorted(panel.classes)]
    if not by_id.keys() <= {r["asset"] for r in rows}:
        raise ValueError("Missing TL1 instrument")
    doc = dict(schema=1, flip_note=PROXY_NOTE, as_of=panel.as_of, run_date=panel.labels["run_date"],
               technical_build=panel.inputs.get("technical", {}).get("build_id"),
               missing_inputs=sorted(set(sources.INPUTS) - panel.inputs.keys()),
               n_rows=len(rows), rows=rows)
    doc["ratios"] = panel.ratios
    behind = {r["asset"]: r["sessions_behind"] for r in rows}
    doc.update(build_breadth(panel.frames, panel.classes, panel.as_of, states=panel.states, behind=behind))
    gaps = build_divergence({**panel.frames, **panel.drivers}, panel.classes, panel.as_of,
                            panel.inputs.get("drivers"), behind=behind)
    for row in rows:
        gap = row["divergence"] = gaps.get(row["asset"])
        if gap is None:
            continue
        # A local liquidity cutoff earlier than the FX fixing cannot be
        # explained by NY factors measured after the final observation.
        if (row.get("bar_note") or "").startswith("thin FX,"):
            gap.update(status="thin_close", flag=None, **{"1d": None, "5d": None})
        elif gap["last_bar_date"] != row["last_bar_date"]:
            gap.update(status="clock_mismatch", flag=None, **{"1d": None, "5d": None})
    doc["changes"] = build_changes(doc, panel.states)
    doc["catalyst_metrics"] = m.catalyst_metrics(panel.frames, rows)
    return doc


def _num(value, fmt=".0f"):
    return "." if value is None else format(value, fmt)


def _line(row, compact):
    name, date_str = row["asset"], row["last_bar_date"]
    if date_str is None:
        return f"{name} . unavailable"
    date_key = date_str.replace("-", "")[2:] + "/" + str(row["sessions_behind"])
    if row.get("bar_note"):
        date_key += "~"
    if row.get("roll_sensitive"):
        date_key += "*"
    p = {"Up": "+", "Down": "-", "Flat": "0"}.get(row["primary"], ".")
    s = {"Trend up": "+", "Trend down": "-"}.get(row["short"], ".")
    mom = _num(row["mom_state"], "+d")
    a = row["ages"].get("short") or {}
    age = f'{a.get("days", ".")}@{_num(a.get("pct"))}'
    c = row["confluence"]
    net = "/".join(_num(c.get(k), "+d") for k in ("net", "change_1", "change_5")) if c and c["matched"] else "."
    ext = row["extension"].get("20", {})
    stretch = _num(ext.get("atr"), "+.1f") + "@" + _num(ext.get("pct"))
    if row.get("close_pct_5y") is not None:
        stretch = "VIXp" + _num(row["close_pct_5y"])
    line = f"{name} {date_key} {p}/{s}/{mom} {age} {net} {stretch}"
    if compact:
        return line
    ranks = " ".join(_num((row[k] or {}).get("pct")) for k in ("rsi14", "rv20", "range52"))
    agreement = _num((row["agreement"] or {}).get("score"), "+d")
    cot = row["cftc"]
    z = _num(cot["quote_z3y"], "+.1f") if cot and not cot["late"] else "."
    lag = row["laggard"]
    flag = (lag["flag"] or ".") if lag and lag["matched"] else "."
    return f"{line} {ranks} {agreement} {z} {flag}"


def text(doc, changes=None):
    """Keep every asset, even during high-event sessions. Omit optional columns as a group."""
    reports = sorted({r["cftc"]["report_date"] for r in doc["rows"] if r.get("cftc") and not r["cftc"]["late"]})
    cot = (" CFTC as of " + ", ".join(reports) + ".") if reports else ""
    header = (f'TA {doc["as_of"]} | + quote/yield up, - down. . unavailable or unmatched. '
              'Ranks vs prior history (up to 5y). ~ provisional, thin or unverified. '
              '* unadjusted front, rolls included.' + cot + '\n')
    # Keep every market. Try the complete list with both column sets,
    # then take the longest whole-line prefix with the compact columns.
    if changes is None:
        changes = changes_text(doc.get("changes", []), budget=LIMIT)
    for compact in (False, True):
        caption = "Asset YYMMDD/lag primary/short/mom shortDays@rank net/d1/d5 MA20_ATR@rank"
        if not compact:
            caption += " RSIp RVp 52w% DWM CFTCz3y peerFlag"
        lines = [_line(r, compact) for r in doc["rows"]]
        rows = caption + "\n" + "\n".join(lines) + "\n"
        free = LIMIT - 1 - len((header + rows).encode())
        if compact and "changes" in doc and len(changes.encode()) > free:
            changes = changes_text(doc["changes"], budget=free)
            if not changes:
                raise ValueError("No room for change count")
        content = header + changes + rows
        if len(content.encode()) < LIMIT:
            return content
    raise ValueError("Digest exceeds byte budget")


# Public rows are constructed field by field above. Reject private names at every
# depth, including driver triggers and nested private indicator arrays.
FORBIDDEN = re.compile(
    r"^(?:[ochl]|ohlc|bars_raw|history|level|price|reading|last_price|spot|close|open|high|low|"
    r"atr\d+|(?:s|e)?ma\d+|prior5_(?:high|low)|trigger|threshold|target|strike|"
    r"(?:.*_)?(?:price|level|prices|levels|ohlc|candles|closes))$", re.I)


def guard(value):
    if isinstance(value, dict):
        for key, item in value.items():
            if FORBIDDEN.fullmatch(key):
                raise ValueError("Private field in TA release: " + key)
            guard(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            guard(item)
    elif isinstance(value, float) and not math.isfinite(value):
        raise ValueError("Non-finite TA value")


def write(out, panel, doc, digest):
    rows = doc["rows"]
    if len({r["asset"] for r in rows}) != len(rows) or len(rows) != doc["n_rows"]:
        raise ValueError("Duplicate or omitted summary asset")
    if len(digest.encode()) >= LIMIT:
        raise ValueError("Digest too long")
    for row in rows:
        if row["as_of"] != doc["as_of"] or row["status"] == "fresh" and (
                not row["last_bar_date"] or row["sessions_behind"] != 0):
            raise ValueError("Invalid as-of or missing bar")
    out.mkdir(parents=True, exist_ok=True)
    if set(panel.companions) - {"ta_context.json"}:
        raise ValueError("Unknown public companion")
    for filename, payload in {"ta_summary.json": doc, **panel.companions}.items():
        guard(payload)
        (out / filename).write_text(json.dumps(payload, allow_nan=False, separators=(",", ":")) + "\n")
    (out / "ta_summary.txt").write_text(digest)
