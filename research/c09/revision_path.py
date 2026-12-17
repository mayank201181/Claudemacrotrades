"""Follow assigned factory hours and Philadelphia turns through dated releases.

Trace only the original reference month on each date. There is no search for
substitute signals, no reconstruction of market outcomes and no held data.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date
import gzip
from pathlib import Path

from curve_vintages import serial
from protocol import HERE, WORK, digest
from survey_vintages import CHECK, URL, direction, index, load_inputs, start
from turn_attribution import CUT, DAY, rows

HOURS = CHECK["2368"][1]
PHILLY = CHECK["938"][1]
parse = date.fromisoformat


def cases():
    # Only the terminal dates on the existing US calendar are needed.
    ends = {
        (r["id"], r["decision"]): r["end"]
        for r in rows("flag_history.csv.gz")
        if r["status"] == "fresh" and r["measured"] == "True"
    }
    for r in rows("survey_uses.csv"):
        if r["id"] not in {"Q01", "Q03", "Q11"} or r["sample"] != "discovery":
            continue
        if r["status"] == "prior":
            continue
        assert r["asof_sign"] and r["decision_vintage_sign"]
        end = ends[r["id"], r["decision"]]
        assert r["reference"] < r["scheduled"] < r["decision"] < end <= str(CUT)
        yield dict(r, end=end)


def payroll_dates(work):
    spec = next(r for r in rows("release_inputs.csv.gz") if r["file"] == "dates/50.txt")
    jobs = work / "release-audit" / "standard" / spec["file"]
    assert digest(jobs) == spec["sha256"]
    return {parse(s) for s in jobs.read_text().splitlines() if "1969-02" <= s <= str(CUT)}


def calendar(work, uses):
    """Capture monthly archives, the individual terminal dates and the common cut."""
    reports = {}
    for r in rows("survey_reports.csv.gz"):
        if r["series"] == PHILLY and r["available"] == "1":
            t = parse(r["asof"])
            reports[r["reference"]] = min(t, reports.get(r["reference"], t))
    monthly = {
        HOURS: {d for d in payroll_dates(work) if d >= date(1986, 5, 1)},
        PHILLY: {d for d in reports.values() if date(2018, 5, 1) <= d <= CUT},
    }
    urls, roles = {}, defaultdict(list)
    for code, dates in monthly.items():
        selected = [r for r in uses if r["series"] == code]
        low = start(min(index(parse(r["reference"])) - CHECK[r["signal"]][3] + 1 for r in selected))
        high = max(parse(r["reference"]) for r in selected)
        ends = {parse(r["end"]) for r in selected}
        for d in sorted(dates | ends | {CUT}):
            stop = min(start(index(d) - int(code == HOURS)), high)
            urls[code, d] = f"{URL}?id={code}&vintage_date={d}&cosd={low}&coed={stop}"
            for kind, flag in (("monthly", d in dates), ("end", d in ends), ("cut", d == CUT)):
                if flag:
                    roles[code, d].append(kind)
    return urls, roles


def anchored(work, uses):
    """Re-use the two original snapshots, verifying each short request by hash."""
    pins = {r["url"]: r["sha256"] for r in rows("survey_inputs.csv.gz")}
    by_case = {}
    for label, folder in (("scheduled", "issues"), ("decision", "decision-captures")):
        cache = load_inputs(work / "survey-audit" / folder)
        for r in uses:
            d, ref = parse(r[label]), parse(r["reference"])
            url, sha, panel = cache[r["series"], d, ref]
            assert pins[url] == sha
            by_case[r["id"], r["decision"], label] = panel
    return by_case


def collect(work, uses):
    urls, roles = calendar(work, uses)
    editions, histories = [], defaultdict(dict)
    cache = load_inputs(work / "hours-revisions" / "issues")
    assert len(urls) == len(cache)
    for (code, d, stop), (url, sha, panel) in sorted(cache.items()):
        assert url == urls[code, d]
        assert min(panel) == index(parse(url.split("&cosd=")[1][:10]))
        assert max(panel) <= index(stop) and len(panel) == max(panel) - min(panel) + 1
        assert d not in histories[code]
        histories[code][d] = panel
        editions.append(
            dict(
                series=code,
                asof=d,
                role="|".join(roles[code, d]),
                last=start(max(panel)),
                months=len(panel),
                url=url,
                sha256=sha,
            )
        )
    return editions, histories


def chronology(r, monthly, anchors):
    """Compare the same signed assessment to its successive archived histories."""
    key = r["id"], r["decision"]
    ref, scheduled, decision, end = [parse(r[k]) for k in ("reference", "scheduled", "decision", "end")]
    signal = r["signal"]
    panels = {d: p for d, p in monthly.items() if d >= ref}
    for name in ("scheduled", "decision"):
        d, panel = parse(r[name]), anchors[*key, name]
        if d in panels:
            assert all(panels[d].get(k) == v for k, v in panel.items())
        panels[d] = panel
    signs = {d: direction(signal, p, index(ref)) for d, p in sorted(panels.items())}
    assert signs[scheduled] == int(r["asof_sign"])
    assert signs[decision] == int(r["decision_vintage_sign"])
    assert signs[end] is not None and signs[CUT] is not None
    return signs


def differences(signs):
    """Bracket every observed difference, skipping unavailable first releases."""
    last = None
    for d, v in sorted(signs.items()):
        if v is None:
            assert last is None
            continue
        if last is not None and v != signs[last]:
            yield last, d
        last = d


def extra_url(r, d):
    signal = r["signal"]
    ref = parse(r["reference"])
    low = start(index(ref) - CHECK[signal][3] + 1)
    return f"{URL}?id={r['series']}&vintage_date={d}&cosd={low}&coed={ref}"


def narrow(r, signs, extra):
    """Locate adjacent vintages with different signs for each observed switch.

    Start with the previous day, then bisect any remaining gap. No claim
    about additional changes entirely between matching monthly observations.
    """
    refined, requested = dict(signs), []
    ref = parse(r["reference"])
    for a, b in differences(signs):
        left, right = a, b
        while (right - left).days > 1:
            day = right - DAY if right == b else left + ((right - left).days // 2) * DAY
            url = extra_url(r, day)
            requested.append(url)
            item = extra.get((r["series"], day, ref))
            if item is None:
                break
            saved, _, panel = item
            assert saved == url
            assert len(panel) == CHECK[r["signal"]][3] and max(panel) == index(ref)
            sign = direction(r["signal"], panel, index(ref))
            assert sign is not None and day not in refined
            refined[day] = sign
            if sign == refined[left]:
                left = day
            else:
                right = day
    return dict(sorted(refined.items())), requested


def summarize(r, signs):
    """Expose switches separately from the first and last dates on which the sign agreed."""
    ref, sched, decision, end = [parse(r[k]) for k in ("reference", "scheduled", "decision", "end")]
    side = int(r["sealed_sign"])
    observed = [d for d in sorted(signs) if signs[d] is not None]
    switches = list(differences(signs))
    assert observed and observed[0] >= ref and observed[-1] == CUT
    matches = [d for d in observed if signs[d] == side]
    on_or_after = [d for d in matches if d >= sched]
    sustained = None
    for d in reversed(observed):
        if signs[d] != side:
            break
        sustained = d
    first = on_or_after[0] if on_or_after else None
    if first is None:
        stage = "unseen"
    elif first == sched:
        stage = "scheduled"
    elif first <= decision:
        stage = "by_decision"
    elif first <= end:
        stage = "by_end"
    else:
        stage = "later"
    return dict(
        id=r["id"],
        decision=decision,
        reference=ref,
        scheduled=sched,
        end=end,
        assigned=side,
        initial_date=observed[0],
        initial=signs[observed[0]],
        on_schedule=signs[sched],
        at_decision=signs[decision],
        at_end=signs[end],
        at_cut=signs[CUT],
        first_seen=matches[0] if matches else None,
        first_from_schedule=first,
        first_stage=stage,
        days_from_schedule=(first - sched).days if first else None,
        seen_through_cut_from=sustained,
        switches=len(switches),
        switch_dates="|".join(str(b) for _, b in switches),
        observations=len(observed),
        same_side_dates=r["same_side_dates"],
    )


def first_hours(work, monthly, editions):
    """Keep one observation per month, exactly as first found on the payroll calendar."""
    extra = load_inputs(work / "hours-revisions" / "initial" / "issues")
    used, dated = set(), {}
    for d in sorted(payroll_dates(work)):
        last = index(d) - 1
        if date(1986, 5, 1) <= d < date(2024, 11, 1):
            panel = monthly[HOURS][d]
        else:
            key = HOURS, d, start(last)
            url, sha, panel = extra[key]
            used.add(key)
            assert url == f"{URL}?id={HOURS}&vintage_date={d}&cosd={start(last - 7)}&coed={start(last)}"
            assert min(panel) == last - 7 and len(panel) == max(panel) - min(panel) + 1
            editions.append(
                dict(
                    series=HOURS,
                    asof=d,
                    role="initial",
                    last=start(max(panel)),
                    months=len(panel),
                    url=url,
                    sha256=sha,
                )
            )
        assert max(panel) <= last
        # Allow a delayed or combined report to introduce more than one observation.
        for t in range(max(index(date(1969, 1, 1)), last - 7), last + 1):
            if t in panel:
                dated.setdefault(t, (d, panel[t]))
    assert used == extra.keys()
    results = []
    for r in rows("survey_vintages.csv"):
        if r["id"] != "Q03":
            continue
        ref, pub = parse(r["reference"]), parse(r["scheduled"])
        t = index(ref)
        valid = {k: dated[k][1] for k in range(t - 18, t + 1) if k in dated and dated[k][0] <= pub}
        retained = direction("2368", valid, t)
        results.append(
            dict(
                reference=ref,
                scheduled=pub,
                first_record=dated[t][0] if t in dated else "",
                available=len(valid),
                sealed=r["sealed_sign"],
                on_schedule=r["asof_sign"],
                retained=retained,
                decisions=r["decision_dates"],
            )
        )
    return results


def process(work, plan=False):
    uses = list(cases())
    assert Counter(r["id"] for r in uses) == {"Q03": 23, "Q11": 2, "Q01": 6}
    anchors = anchored(work, uses)
    editions, monthly = collect(work, uses)
    extra = load_inputs(work / "hours-revisions" / "refine" / "issues")
    requested, paths, signs = set(), [], []
    for r in uses:
        timeline = chronology(r, monthly[r["series"]], anchors)
        series, required = narrow(r, timeline, extra)
        requested.update(required)
        if plan:
            continue
        assert all(b - a == DAY for a, b in differences(series))
        paths.append(summarize(r, series))
        for d, v in sorted(series.items()):
            source = (
                "scheduled"
                if str(d) == r["scheduled"]
                else "decision"
                if str(d) == r["decision"]
                else "calendar"
                if d in timeline
                else "trace"
            )
            signs.append(dict(id=r["id"], decision=r["decision"], asof=d, source=source, sign=v))
    captured = {item[0] for item in extra.values()}
    assert captured <= requested
    if plan:
        return sorted(requested - captured)
    assert captured == requested
    for (code, d, ref), (url, sha, panel) in sorted(extra.items()):
        editions.append(
            dict(series=code, asof=d, role="trace", last=ref, months=len(panel), url=url, sha256=sha)
        )
    reports = first_hours(work, monthly, editions)
    return {
        "revision_path.csv": paths,
        "revision_signs.csv.gz": signs,
        "revision_editions.csv.gz": editions,
        "hours_reports.csv": reports,
    }


def chart():
    """Show fixed assignments in chronological order, including all early reversals."""
    from html import escape
    from odds_chart import INK, MUTED, NEG, POS, RULE, US

    uses = [r for r in rows("revision_path.csv") if r["id"] == "Q03"]
    reports = {r["decisions"]: r["retained"] for r in rows("hours_reports.csv") if r["decisions"]}
    lift = {
        r["date"]: float(r["total_pp"])
        for r in rows("lift_by_date.csv.gz")
        if r["id"] == "Q03" and r["pool"] == "all"
    }
    assert {r["decision"] for r in uses} == lift.keys() == reports.keys() and len(uses) == 23
    for r in uses:
        r["saved"] = reports[r["decision"]]
    fields = ("initial", "on_schedule", "at_decision", "at_end", "at_cut", "saved")
    counts = [sum(r[k] == "-1" for r in uses) for k in fields]
    assert counts == [14, 13, 14, 13, 23, 6]
    late = [r["decision"] for r in uses if r["first_stage"] == "later"]
    assert len(late) == 8 and round(sum(lift[d] for d in late), 1) == 16
    assert round(sum(lift.values()), 1) == 35.4
    buf = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="1060" viewBox="0 0 1200 1060" role="img" aria-labelledby="title desc">',
        '<title id="title">Q03 and the timing of factory hours revisions</title>',
        '<desc id="desc">Thirteen downturns were on record on schedule. Eight of the ten missing turns stayed absent through the end of the market window. Only six of 23 appear with separately saved monthly observations.</desc>',
        '<rect width="1200" height="1060" fill="white"/>',
        '<g font-family="Arial, Liberation Sans, sans-serif">',
    ]

    def text(x, y, s, size=16, colour=INK, w=400, a="start"):
        buf.append(
            f'<text x="{x}" y="{y}" text-anchor="{a}" fill="{colour}" font-size="{size}" font-weight="{w}">{escape(str(s))}</text>'
        )

    def rect(x, y, w, h, c):
        buf.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}"/>')

    text(24, 32, "C09    /    Q03    /    NASDAQ-100 DOWNSIDE OVER 63 SESSIONS", 15, POS, 700)
    text(1175, 32, "ALFRED    •    THROUGH 16 DEC 2026", 15, MUTED, 700, "end")
    text(24, 75, "When could the desk see the downturn in factory hours?", 33, INK, 700)
    text(
        24,
        110,
        "Only 13 of 23 turns appeared on schedule. Eight stayed absent from then through the end of the window.",
        21,
        MUTED,
    )
    text(
        24,
        142,
        "Those eight contributed 16.0 of the original 35.4 points of lift. Both the case dates and the control weights are unchanged.",
        17,
        INK,
        700,
    )
    rect(17, 160, 1166, 64, "#ebf2f6")
    text(27, 201, "Decision", 16, INK, 700)
    text(155, 201, "Scheduled", 16, INK, 700)
    text(488, 181, "FULL HISTORY AS OF EACH DATE", 14, US, 700, "middle")
    xs = (310, 398, 490, 583, 668, 779)
    for x, s in zip(xs, ("Initial", "Schedule", "Decision", "End", "Cut", "Saved"), strict=True):
        text(x, 211, s, 15, INK, 700, "middle")
    text(779, 181, "BY MONTH", 14, US, 700, "middle")
    text(864, 183, "First seen from", 15, INK, 700)
    text(864, 207, "schedule onward", 15, INK, 700)
    text(1168, 183, "Lift share", 15, INK, 700, "end")
    text(1168, 207, "(pp)", 15, INK, 700, "end")
    for i, r in enumerate(uses):
        d = r["decision"]
        y = 246 + 28 * i
        if d in late:
            rect(17, y - 20, 1166, 27, "#fff1e6")
        elif i % 2:
            rect(17, y - 20, 1166, 27, "#f5f8fa")
        text(27, y, d, 16, INK, 700)
        text(155, y, r["scheduled"], 16, MUTED)
        for x, k in zip(xs, fields, strict=True):
            assert r[k] in ("0", "-1")
            if r[k] == "-1":
                buf.append(f'<circle cx="{x}" cy="{y - 6}" r="7" fill="{POS}"/>')
            else:
                rect(x - 6, y - 7, 12, 2, "#8599a4")
        label = "On schedule" if r["first_stage"] == "scheduled" else r["first_from_schedule"]
        text(864, y, label, 16, NEG if d in late else MUTED, 700 if d in late else 400)
        text(1168, y, f"{lift[d]:+.2f}".replace("-", "−"), 16, INK, 700, "end")
    for x in (725, 838, 1041):
        rect(x, 164, 1, 706, RULE)
    rect(17, 877, 1166, 37, "#e3eff1")
    text(27, 902, "Confirmed out of 23", 17, INK, 700)
    for x, n in zip(xs, counts, strict=True):
        text(x, 902, n, 18, POS, 700, "middle")
    text(1168, 902, f"{sum(lift.values()):+.2f}", 17, INK, 700, "end")
    text(
        24,
        946,
        "A dot marks the assigned downturn in the annual change. A dash means no turn. Shading marks the eight late confirmations.",
        17,
        INK,
        700,
    )
    text(
        24,
        976,
        "Initial uses the first complete release in the archive. End is the last session measured. Saved keeps one early reading per month.",
        16,
        MUTED,
    )
    text(
        24,
        1004,
        "For November 2002 the downturn appeared in September, vanished before the scheduled assessment and returned the following June.",
        16,
        MUTED,
    )
    text(
        24,
        1031,
        "Each row contributes to the same matched comparison. The release checks leave all 23 observations in place.",
        16,
        MUTED,
    )
    return "\n".join(buf + ["</g>", "</svg>", ""])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, default=WORK)
    p.add_argument("--plan", action="store_true", help="Show additional ALFRED checks to bracket changes.")
    p.add_argument("--check", action="store_true")
    p.add_argument("--chart", action="store_true", help="Draw from the public signed records only.")
    args = p.parse_args()
    if args.chart:
        target = HERE / "revision_path.svg"
        if args.check:
            assert target.read_text() == chart()
        else:
            target.write_text(chart())
        return
    if args.plan:
        for url in process(args.work, True):
            print(url)
        return
    for filename, records in process(args.work).items():
        target = HERE / filename
        data = serial(records)
        if args.check:
            raw = target.read_bytes()
            assert (gzip.decompress(raw) if filename.endswith(".gz") else raw) == data
        else:
            target.write_bytes(gzip.compress(data, mtime=0) if filename.endswith(".gz") else data)
        print(len(records), filename)


if __name__ == "__main__":
    main()
