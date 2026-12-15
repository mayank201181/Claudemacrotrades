"""Development helper archived for provenance. Emit the intermediate edit as a diff only."""

import difflib
import textwrap
from pathlib import Path

f = Path("scripts/trendlabels/trendlabels.py")
source = f.read_text()
old = source[source.index("def build(now_utc=None):") : source.index("def reversals(")]
body = old[old.index("            if len(bars)") : old.index("            rows.append(row)")]
body = textwrap.indent(textwrap.dedent(body), "    ")
body = body.replace(
    "exp = expected_session(a, now_utc)",
    "exp = expected if expected is not None else expected_session(a, now_utc)",
).replace(
    '    behind = sessions_behind(a, r["date"], exp)',
    '    if behind is None:\n        behind = sessions_behind(a, r["date"], exp)',
)
body = body.replace(
    "source=src,", 'source=source,\n        as_of=now_utc.isoformat(), last_bar_date=r["date"].isoformat(),'
)
new = (
    '''def make_row(a, bars, source, note, now_utc, *, expected=None, behind=None):
    """Build one row. Combined-market callers supply the common-session clock."""
'''
    + body
    + '''    return row


def _collect(assets, now_utc, rows, errors, accepted):
    # Don't reuse a stale annual Treasury response in the next attempt.
    cache = {}
    for a in assets:
        symbol = a["id"]
        try:
            bars, src, note = fetch(a, now_utc, cache)
            if a["src"] in ("yahoo", "yahoo_fx", "csi300"):
                time.sleep(0.4)
            expected = expected_session(a, now_utc)
            bars = [bar for bar in bars if bar[0] <= expected]
            if any(x[0] >= y[0] for x, y in zip(bars, bars[1:])):
                raise ValueError("Unordered daily observations")
            row = make_row(a, bars, src, note, now_utc, expected=expected)
            if symbol not in rows or row["last_date"] >= rows[symbol]["last_date"]:
                rows[symbol], accepted[symbol] = row, bars
                errors.pop(symbol, None)
        except Exception as exc:
            if symbol not in rows:
                # A provider error or parse failure may embed a price or a response body.
                errors[symbol] = "source_blocked" if str(exc) == "source_blocked" else type(exc).__name__


def build(now_utc=None, *, bars_by_id=None, live=False):
    """Optionally return the same in-memory inputs to the summary builder, never to the public JSON."""
    now_utc = now_utc or (acquisition_time() if live else dt.datetime.now(UTC))
    if now_utc.tzinfo is None:
        raise ValueError("Timezone required")
    now_utc = now_utc.astimezone(UTC).replace(microsecond=0)
    records, errors, accepted = {}, {}, {}
    _collect(ASSETS, now_utc, records, errors, accepted)
    if live:
        groups = {a["id"]: (a["cls"], a["src"] == "yahoo_fx") for a in ASSETS}
        for pause in (15, 45, None):
            fresh = {k for k, v in records.items() if not v["stale"]}
            missing = missing_classes(groups, fresh)
            pending = [a for a in ASSETS if a["id"] not in fresh and errors.get(a["id"]) != "source_blocked"
                       and (a["id"] in missing or (pause == 15 and a["src"].startswith("yahoo")))]
            if pause is None or not pending:
                if missing:
                    raise RuntimeError("No current observations in: " + ", ".join(sorted(set(missing.values()))))
                break
            time.sleep(pause)
            _collect(pending, now_utc, records, errors, accepted)
    if bars_by_id is not None:
        bars_by_id.update(accepted)
    rows = [records[a["id"]] for a in ASSETS if a["id"] in records]
'''
    + old[old.index("    sgt = ") :]
)
print(
    "".join(
        difflib.unified_diff(
            source.splitlines(keepends=True), source.replace(old, new).splitlines(keepends=True), str(f), str(f)
        )
    )
)
