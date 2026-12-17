"""Matched PortWatch windows. No summing serial passages, inference or raw exports."""
import datetime as dt
import hashlib
import json
import math

from .sources import portwatch as pw

SERIES = {"pw_exp_wld", "pw_cp_suez", "pw_cp_bab", "pw_cp_cape"}
D = dt.timedelta(days=1)


def matched(frames, previous, seen):
    # Anchor on the slowest source, never on an older convenient complete window.
    if set(frames) != {*pw.PASSAGES, "World"}:
        raise ValueError("Incomplete PortWatch route set")
    today = seen.astimezone(dt.timezone.utc).date()
    through = {k: max(d for d in f.index if d < today) for k, f in frames.items()}
    cutoff = min(through.values())
    # Keep the last attempted endpoint when the publisher withdraws its tail.
    # Otherwise a complete but older 56-day block can masquerade as current.
    end = max(cutoff, dt.date.fromisoformat(previous.get("as_of", str(cutoff))))
    days = [end-i*D for i in range(55, -1, -1)]
    data, coverage = {}, {}
    for key, frame in frames.items():
        world = key == "World"
        fields = ["export" if world else "n_total"] + [("export_" if world else "n_")+k for k in pw.TYPES]
        valid = {}
        duplicate = set(frame.index[frame.index.duplicated()]) | frame.attrs.get("duplicate", set())
        for d in days:
            if d not in frame.index or d in duplicate:
                continue
            row = [float(frame.at[d, k]) for k in fields]
            # PortWatch rounds regional tonnes separately. Material discrepancies
            # or a single non-reconciling passage count fail the joint comparison.
            if (all(math.isfinite(x) and x >= 0 and x.is_integer() for x in row)
                    and abs(row[0] - sum(row[1:])) <= (row[0]*.001 if world else 0)):
                valid[d] = list(map(int, row))
        data[key] = valid
        coverage[key] = dict(through=str(through[key]), days=len(valid))
    marks = {str(d): hashlib.sha256(json.dumps([data[k][d] for k in sorted(data)]).encode()).hexdigest()[:24]
             for d in days if all(d in v for v in data.values())}
    result = dict(start=str(days[28]), as_of=str(end), prior_start=str(days[0]), prior_end=str(days[27]),
                  matched=len(marks), coverage=coverage, marks=marks, max_lag=12, events=previous.get("events", []))
    if cutoff < end:
        result.update(unavailable=True, regressed_to=str(cutoff))
    if previous.get("marks") is not None:
        old = previous["marks"]
        missing = set(previous.get("missing", []))
        joint = [str(d) for d in days if previous["prior_start"] <= str(d) <= previous["as_of"]]
        changes = [d for d in joint if d in old and d in marks and old[d] != marks[d]]
        lost = [d for d in joint if d in old and d not in missing and d not in marks]
        gained = [d for d in joint if d in marks and (d in missing or d not in old)]
        if changes or lost or gained:
            event = dict(seen=seen.isoformat(), revised=changes, lost=lost, gained=gained, overlap=len(joint))
            result["events"] = [*result["events"][-5:], event]
        # Compare restored days to their last valid fingerprints, even after
        # several bad polls. Only current matches count towards coverage.
        result["marks"] = {d: old[d] for d in joint if d in old} | marks
    if len(marks) != len(days):
        result["missing"] = [str(d) for d in days if str(d) not in marks]
        return result
    rows = {}
    for i, kind in enumerate(("all vessels", *pw.TYPES)):
        cells = {}
        for key, v in data.items():
            a = sum(v[d][i] for d in days[:28])
            b = sum(v[d][i] for d in days[28:])
            cells[key] = dict(change=b-a, relative=round(b/a-1, 6) if a else None)
        rows[kind.replace("_", " ")] = cells
    return dict(result, rows=rows)


def compare(available, previous, seen):
    if SERIES <= available:
        try:
            frames = {label: pw._chokepoint(name) for label, name in pw.PASSAGES.items()}
            return matched(dict(frames, World=pw._economy("WLD")), previous, seen)
        except (KeyError, TypeError, ValueError, OverflowError):
            pass
    # Preserve fingerprints through a failed refresh. Never redisplay the old readings as fresh.
    return {**{k: v for k, v in previous.items() if k != "rows"}, "unavailable": True}
