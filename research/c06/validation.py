"""Extract count-only receipts from suites.py logs. No raw test output is published."""
import argparse
import csv
import json
from pathlib import Path
import re


CASES = (
    "Python regression excluding separate Asia environment",
    "Standalone pack freshness", "Bundle", "Node regression", "Share gate", "Trades render",
    "Analogs generated render", "History XLSX and CSV", "Asia flows",
    "Hybrid public render", "Vol public render", "C06 Python", "C06 Node",
    "Hybrid and Vol synthetic", "Hybrid and Vol public", "Asia and Alt synthetic",
    "Asia and Alt public", "Technicals public", "Analogs public",
    "Alt economy and study filters",
)


def parse(i, log):
    def need(s):
        assert s in log, (i, s)
    if i in (0, 2, 8, 11):
        bottom = log.strip().splitlines()[-1]
        assert re.match(r"^\d+ passed(, \d+ subtests passed)? in ", bottom), (i, bottom)
        return bottom.split(" in ")[0]
    if i in (3, 12):
        for k in ("fail", "cancelled", "skipped", "todo"):
            need(k + " 0")
        n = int(re.search(r"ℹ pass (\d+)", log)[1])
        need(f"tests {n}")
        return f"{n} passed"
    if i in (9, 10):
        payload = json.loads(log)
        assert payload["status"] == "PASS" and payload["console_errors"] == 0
        return f"{payload['assets']} assets, {len(payload['checks'])} checks, {len(payload['mobile_states'])} states"
    if i in (13, 14):
        need("Vol fixed thresholds and range dates PASS")
        need("Hybrid filter and coverage counts PASS")
        return "both passed"
    if i in (15, 16):
        counts = re.findall(r"PASS (\d+)", log)
        assert len(counts) == 2
        need("Flow conventions and calendar labels PASS")
        need("Alt comparisons and calendar labels PASS")
        return f"{counts[0]} flow and {counts[1]} Alt panels"
    if i == 7:
        need("History workbook and CSV checks passed")
        books = re.findall(r"(\d+) XLSX cells per reader, (\d+) CSV cells", log)
        assert len(books) == 2
        return " and ".join(f"{a} XLSX cells per reader, {b} CSV cells" for a,b in books)
    if i == 17:
        data = json.loads(log)
        return f"{data['dated_h4']} dated rows, {data['stats']} statistics rows"
    if i == 18:
        data = json.loads(log)
        return f"{data['weekly_cases']} weekly cases, {len(data['input_dates'])} input dates"
    proof = {1:"all checks passed", 4:"9 checks passed", 5:"all 6 checks passed",
             6:"PASS · access, edition integrity", 19:"Alt economy filter, heat details, escaping and alert freshness passed."}
    need(proof[i])
    return proof[i] if i in (4, 5) else "passed"


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("logs", type=Path)
    cli.add_argument("--book", type=Path, help="separate History export log from the same tree")
    cli.add_argument("--fixes", action="store_true")
    cli.add_argument("--a69", action="store_true")
    opt = cli.parse_args()
    rows = []
    for num, name in enumerate(CASES):
        if 11 <= num <= 18 and not opt.fixes or (num == 19 and not opt.a69):
            continue
        file = opt.book if num == 7 and opt.book else opt.logs/f"{num}.log"
        rows.append((num, name, parse(num, file.read_text())))
    import sys
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerows([("suite","coverage","result"), *rows])
