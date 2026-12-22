"""Synthetic-input checks for scripts/study_leads/build_leads.py (no market data in the repo).
Run: python3 -I tests/test_study_leads.py"""
import os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "study_leads", "build_leads.py")


def run(tmp, **files):
    args = [sys.executable, "-I", SCRIPT, "--today", "2030-01-08", "--now", "06:31", "--out", os.path.join(tmp, "out.txt")]
    for k, v in files.items():
        p = os.path.join(tmp, k + ".txt")
        with open(p, "w", encoding="utf-8") as f:
            f.write(v)
        args += ["--" + k, p]
    subprocess.run(args, check=True, capture_output=True)
    return open(os.path.join(tmp, "out.txt"), encoding="utf-8").read()


DESK = """DESK STUDY LOG (header)
2030-01-06 | AAA | TURN lower | 2-6w | 1.00 (x) | kill: close above 1.10 | why: analogs say lower | email
2030-01-06 | BBB | ACCELERATE higher | 2-4w | 50 (x) | email
2030-01-06 | CCC | NO READ | - | 3 | email
2029-10-01 | DDD | TURN up | 2-4w | 9 | email
2030-01-06 | EEE | TURN up | 4w | 7 | score: wrong
2030-01-06 | STUDY | some test | - | - | WATCH
"""
EXT = """EXTREMES AND SEASONALITY SCANNER — built Tue 8 Jan 2030 06:10 SGT · x
## A. TODAY'S EXTREMES
FFF | STRETCH UP extreme | ext +3 ATR | 100.0 (2030-01-07) | 5d 60% vs 50% (n=40, med -1%, p=0.1) · 10d x · 20d 70% vs 50% (n=40, med -2%, p=0.01) · fade path 20d: adverse median 2%, 95th pct 5.0% · last x | REVERTS
GGG | Z20 DOWN extreme | 20d move | 10 (2030-01-07) | 20d 40% vs 50% (n=12, med 0, p=0.5) · fade path 20d: adverse median 1%, 95th pct 3% | THIN
## B. SEASONAL WINDOWS
HHH | UP | 15 (2015-2029) | 87% vs 52% | +2.2% | p=0.01 | placebo 27% | 25:+1 | CLEARS PLACEBO
III | UP | 15 (2015-2029) | 73% vs 52% | +1.2% | p=0.11 | placebo 27% | 25:+1 | WEAK
## C. POSITIONING
JJJ (lev funds) | 2030-01-02 | -5 | +1 | 2 | CROWDED SHORT | 20d 70% vs 48% (n=30, med +1%, p=0.01) | REVERTS
LLL (lev funds) | 2030-01-02 | -5 | +1 | 98 | LEAST SHORT | 20d 70% vs 48% (n=30, med -1%, p=0.01) | REVERTS
MMM (lev funds) | 2030-01-02 | 5 | -1 | 2 | LEAST LONG | 20d 70% vs 48% (n=30, med +1%, p=0.01) | CONTINUES
NNN (lev funds) | 2030-01-02 | 5 | -1 | 50 | - | - | -
"""
ANA = """﻿GAID ANALOGS | run_key ANALOGS-20300108 | written x\r\nCANDIDATE | KKK vs LLL | facts | History (2018) says x | Direction: long KKK | Structure: 2w KKK call spread | Invalidation: KKK closes below 5\r\nEND GAID ANALOGS 20300108\r\n"""
MAN = """# comment
DS-20300106-AAA | | | | | | close above 1.08 | | | | 
MA-20300108-ZZZ | manual | ZZZ | UP | 2w | 5 | below 4 | thread idea | 2030-01-08 | 2030-01-22 |
DS-20300106-BBB | | | | | | | | | | DROPPED
"""

with tempfile.TemporaryDirectory() as t:
    out = run(t, desk=DESK, extremes=EXT, analogs=ANA, manual=MAN)
    lines = [l for l in out.splitlines() if l[:3] in ("DS-", "SC-", "SE-", "CF-", "GA-", "MA-")]
    ids = [l.split(" | ")[0] for l in lines]
    assert "DS-20300106-AAA" in ids, ids
    aaa = [l for l in lines if l.startswith("DS-20300106-AAA")][0]
    assert "close above 1.08" in aaa and "analogs say lower" in aaa and "| DOWN (TURN lower) |" in aaa, aaa
    assert "DS-20300106-BBB" not in ids, "manual DROPPED must remove the lead"
    assert not any(i.endswith(("CCC", "DDD", "EEE", "STUDY")) for i in ids), ids  # no read, expired, scored wrong, study
    fff = [l for l in lines if l.startswith("SC-FFF-DOWN")][0]
    assert "close above 105" in fff, fff  # 100 * (1 + 5%)
    assert not any("GGG" in i for i in ids), "THIN is not a lead"
    assert not any(i.startswith("SE-") for i in ids), "seasonal windows are context, not leads"
    assert "- HHH UP: seasonal" in out and "- III" not in out
    assert "CF-JJJLEVFUNDS-UP" in ids, ids  # crowded short that reverts -> up
    assert "CF-LLLLEVFUNDS-DOWN" in ids and "CF-MMMLEVFUNDS-DOWN" in ids, ids  # the end of the range sets the side, not the word
    assert "3 CFTC lines at an extreme" in out and not any("NNN" in i for i in ids), out
    assert "GA-20300108-1" in ids and "MA-20300108-ZZZ" in ids
    ga = [l for l in lines if l.startswith("GA-")][0]
    assert "| long KKK |" in ga and "| 2w |" in ga and "KKK closes below 5" in ga, ga
    assert out.rstrip().endswith("END STUDY LEADS 2030-01-08")
    # stale inputs: nothing from scanner or analogs, build still succeeds
    out2 = run(t, extremes=EXT.replace("8 Jan 2030", "7 Jan 2030"), analogs=ANA.replace("20300108", "20300107"))
    assert "live leads: 0" in out2 and "stale" in out2, out2
    # previous file keeps a scanner lead's first-seen date
    prev = "SC-FFF-DOWN | extremes scanner/reverts | FFF | DOWN | 20d | x | x | x | 2030-01-02 | 2030-01-30\n"
    out3 = run(t, extremes=EXT, prev=prev)
    assert [l for l in out3.splitlines() if l.startswith("SC-FFF-DOWN")][0].split(" | ")[8] == "2030-01-02"
    # a seasonal window on a lead's asset is joined to that lead's reason
    out4 = run(t, extremes=EXT.replace("HHH | UP", "FFF | DOWN"))
    assert "seasonal: down" in [l for l in out4.splitlines() if l.startswith("SC-FFF-DOWN")][0]
print("study leads tests: OK")
