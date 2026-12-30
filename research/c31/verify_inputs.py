"""Preflight. Compare the public carry to Japan's own gross and net columns.

This check does not use the production MOF parser, any market prices or outcomes.
"""
import argparse
import csv
import datetime as dt
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import unicodedata

import requests

from research.c17.check_asiaflows import check_carry

HERE = Path(__file__).resolve().parent
WORK = Path("/workspace/scratch/c31")
MAIN = "8dadf3ab70ef1751f425771c15cd55c54a76d33e"
EDITION = "8d56c6061d0c707bbbf8c854dae882eb3758518f"
INPUTS = "7347b50e9ea982b251341c058608c93cbc1b2d0a"
STATE = "asiaflows_state.json"
SUMMARY = "asiaflows_summary.txt"
FILES = {
    STATE: "daed3524287135e4f067265618fd706122ab4bc4ba4c6c3ffa0d78731de95677",
    SUMMARY: "d708f91d3a85e9b20258d0b03fec02f0838764e3a2894502544060b9000516b7",
    "mof_week.csv": "eedb2caee24137172621ac41ae3321ba74ff868c0fbad7ea0cf7c535fa232d13",
}
MOF = "https://www.mof.go.jp/policy/international_policy/reference/itn_transactions_in_securities/week.csv"
NET = {"res_equity": 3, "res_bonds": 6, "nonres_equity": 14, "nonres_bonds": 17}


def inputs(work):
    work.mkdir(exist_ok=True, parents=True)
    for name, expected in FILES.items():
        path = work / name
        if not path.exists():
            if name == "mof_week.csv":
                r = requests.get(MOF, timeout=60)
                r.raise_for_status()
                path.write_bytes(r.content)
            else:
                path.write_bytes(subprocess.check_output(["git", "show", f"{EDITION}:{name}"]))
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != expected:
            raise ValueError(f"Different capture for {name}: {actual}. Restore the dated input.")


def check_mof(raw, data):
    rows = {}
    headers = False
    for r in csv.reader(io.StringIO(data.decode("cp932"))):
        if not r:
            continue
        if len(r) >= 18 and r[1].strip() == "Acquisition":
            headers = all([s.strip() for s in r[i-2:i+1]] == ["Acquisition", "Disposition", "Net"]
                          for i in NET.values())
        fields = re.findall(r"\d+", unicodedata.normalize("NFKC", r[0]))
        if len(fields) not in (5, 6):
            continue
        start = dt.date(*map(int, fields[:3]))
        end = start + dt.timedelta(days=6)
        date = end.isoformat()
        if not headers or end.weekday() != 5 or (end.month, end.day) != tuple(map(int, fields[-2:])):
            raise ValueError(r[0])
        if date in rows:
            raise ValueError(f"duplicate {date}")
        rows[date] = []
        for k, i in NET.items():
            buy, sell, net = (int(x.strip().replace(",", "")) for x in r[i-2:i+1])
            carry = raw[date][k]
            if net != carry or abs(buy - sell - net) > 1:
                raise ValueError((date, k, carry, buy, sell, net))
            rows[date].append([date, k, buy, sell, net, int(carry), buy - sell - net])
    if set(rows) != set(raw) or len(rows) < 10:
        raise ValueError("MOF period mismatch")
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, default=WORK)
    p.add_argument("--out", type=Path, default=HERE)
    a = p.parse_args()
    inputs(a.work)
    state = json.loads((a.work / STATE).read_bytes())
    checks = check_mof(state["raw"]["mof"], (a.work / "mof_week.csv").read_bytes())
    check_carry(state)
    dates = sorted(checks)
    a.out.mkdir(exist_ok=True, parents=True)
    with (a.out / "official_checks.csv").open("w", newline="") as out:
        w = csv.writer(out, lineterminator="\n")
        w.writerow(["week_ended", "item", "acquisitions_100m_jpy", "dispositions_100m_jpy",
                    "mof_net", "state_net", "rounding_100m_jpy"])
        for j in range(10):
            w.writerows(checks[dates[(len(dates) - 1) * j // 9]])
    print(f"{4*len(checks)} MOF net fields checked, {dates[0]} to {dates[-1]}. Ten weeks listed.")


if __name__ == "__main__":
    main()
