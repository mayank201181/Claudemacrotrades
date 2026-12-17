"""Append the evidence for the assigned US turns after grading and dating.

One record per required leg, including explicit no-turns at the cut. Input
coverage neither changes the selected turn nor tests a different condition.
"""
from __future__ import annotations

from argparse import ArgumentParser
from collections import Counter, defaultdict
import csv
from io import StringIO
from pathlib import Path

HERE = Path(__file__).resolve().parent
STATUSES = ("archive", "calendar", "market", "unverified", "absent")


def rows(name):
    with (HERE / (name+".csv")).open(newline="") as f:
        yield from csv.DictReader(f)


def indexed(name, *labels):
    result = {}
    for r in rows(name):
        key = tuple(r[k] for k in labels)
        assert key not in result, (name, key)
        result[key] = r
    return result


class Reports:
    def __init__(self):
        self.signals = {r["signal"]: r["series"] for r in rows("signals")}
        self.survey = indexed("survey_uses", "id", "decision")
        self.curve = indexed("curve_vintages", "signal", "available")
        self.industry = indexed("ip_signs", "signal", "scheduled")
        self.ism = indexed("ism_timing", "signal", "scheduled")
        self.gaps = indexed("release_gaps", "signal", "available")
        self.checks = indexed("release_check", "signal", "start")
        self.markets = indexed("joint_prefix", "anchor", "driver", "tenor", "start")

    def verify(self, case, leg):
        signal, side, turn, quality = (case[k+"_"+leg] for k in ("signal", "side", "turn", "quality"))
        q, decision = case["id"], case["decision"]
        result = dict(id=q, sample=case["sample"], decision=decision, leg=leg,
                      signal=signal, series=self.signals[signal], turn=turn, side=side,
                      original_quality=quality, status="", method="", source="",
                      none_in_complete_window="", decision_vintage_sign="", older_export_conflict="")
        if not turn:
            assert case["sample"] == "snapshot" and not quality
            return dict(result, status="no_turn", source="turn_attribution.csv")
        assert case["earliest"] <= turn <= case["latest"] < decision and quality in ("True", "False")
        key = signal, turn
        if signal in ("938", "953", "1498", "2368", "2474", "396"):
            r = self.survey[q, decision]
            assert (r["signal"], r["scheduled"], r["sealed_sign"]) == (signal, turn, side)
            assert r["status"] in ("same", "absent", "prior", "incomplete")
            status = {"same": "archive", "absent": "absent"}.get(r["status"], "unverified")
            method = {"prior": "before_archive", "incomplete": "partial_history"}.get(
                r["status"], "scheduled_vintage")
            return dict(result, status=status, method=method, source="survey_uses.csv",
                        none_in_complete_window=r["none_in_complete_window"],
                        decision_vintage_sign=r["decision_vintage_sign"])
        if signal in ("1854", "1932", "1968"):
            r = self.curve[key]
            assert r["direction"] == side and r["with_board_sign"] in ("1", "")
            status = "archive" if r["with_board_sign"] else "unverified"
            return dict(result, status=status, method="spread_by_day_seven" if r["with_board_sign"]
                        else "before_archive", source="curve_vintages.csv")
        if signal in ("1382", "1373"):
            r = self.industry[key]
            assert r["direction"] == r["mirror_direction"] == side and r["alfred"] == turn
            assert r["map_use"] == case["sample"]
            return dict(result, status="archive", method="g17_initial_chain", source="ip_signs.csv")
        if signal in ("864", "1445", "1554"):
            r = self.ism[key]
            assert r["direction"] == side
            if r["archived_months"] == "7":
                status, method = "archive", "report_captures"
            elif r["calendar_dated"] == "7":
                assert r["calendar_agreement"] == "1" and r["calendar_publication"] <= turn
                status, method = "calendar", "dated_calendar"
            else:
                status, method = "unverified", "incomplete_dates"
            old = int(r["snapshot_agreement"] == "0") if r["snapshot_agreement"] else ""
            return dict(result, status=status, method=method, source="ism_timing.csv",
                        older_export_conflict=old)
        if signal in ("1893", "1894", "2378", "2379"):
            assert self.checks[signal, "1970"]["differences"] == "0"
            if key in self.gaps:
                assert self.gaps[key]["signed_turn"] == "1" and int(self.gaps[key]["selected_uses"]) > 0
                return dict(result, status="unverified", method="c08_only", source="release_gaps.csv")
            if quality != "True":
                return dict(result, status="unverified", method="revised_prefix", source="release_check.csv")
            method = {"2378": "alfred_permits", "2379": "eia_weekly"}.get(signal, "alfred_claims")
            return dict(result, status="archive", method=method, source="release_check.csv")
        assert signal in ("3029", "3073") and quality == "True"
        pair = "DXY" if signal == "3029" else "NDX"
        r = self.markets["SPX", pair, "63", "1970"]
        assert r["first"] <= turn <= r["last"] and r["differences"] == "0"
        return dict(result, status="market", method="joint_as_of", source="joint_prefix.csv")


def build():
    reports = Reports()
    return [reports.verify(r, i) for r in rows("turn_attribution") for i in "12" if r["signal_"+i]]


def classify(legs):
    """Count each onset once. Any absent assignment or unresolved input is visible."""
    flags = {r["status"] for r in legs}
    assert 1 <= len(legs) <= 2 and flags <= set(STATUSES)
    return next(s for s in reversed(STATUSES) if s in flags)


def history_notes(records):
    groups = defaultdict(list)
    totals = defaultdict(Counter)
    for r in records:
        if r["sample"] == "discovery":
            groups[r["id"], r["decision"]].append(r)
    for (q, _), legs in groups.items():
        counts = totals[q]
        counts[classify(legs)] += 1
        for name in ("none_in_complete_window", "older_export_conflict"):
            counts[name] += int(any(str(r[name]) == "1" for r in legs))
    fields = (*STATUSES, "none_in_complete_window", "older_export_conflict")
    return {q: {"n_release_"+k: n[k] for k in fields} for q, n in totals.items()}


def cut_notes(records, current):
    notes = {}
    for r in records:
        if r["sample"] != "snapshot" or r["id"] != current["id"]:
            continue
        p = "leg"+r["leg"]+"_"
        assert current["as_of"] == r["decision"]
        assert str(current[p+"signal_id"]) == r["signal"]
        assert str(current[p+"required_side"]) == r["side"]
        assert current[p+"qualifying_turn"] == r["turn"]
        if r["turn"]:
            assert str(current[p+"qualifying_quality_flag"]) == r["original_quality"]
        notes[p+"release_status"] = r["status"]
        notes[p+"release_method"] = r["method"]
    assert len(notes) == (4 if "leg2_signal_id" in current else 2)
    return notes


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    records = build()
    report = StringIO()
    writer = csv.DictWriter(report, fieldnames=records[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    path = HERE/"release_evidence.csv"
    if args.check:
        assert path.read_bytes() == report.getvalue().encode()
    else:
        path.write_bytes(report.getvalue().encode())
    totals = history_notes(records)
    assert len(totals) == 20
    print(len(records), "required legs", Counter((r["sample"], r["status"]) for r in records))
    print("Onsets", sum(map(Counter, totals.values()), Counter()))


if __name__ == "__main__":
    main()
