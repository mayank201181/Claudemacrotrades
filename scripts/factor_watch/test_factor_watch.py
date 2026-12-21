#!/usr/bin/env python3
"""Synthetic tests for the factor watch scripts (no network, no private data). Run: python3 -I test_factor_watch.py"""
import base64, json, math, os, struct, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
fails = 0


def check(name, cond):
    global fails
    print(("ok   " if cond else "FAIL ") + name)
    fails += 0 if cond else 1


def book(closes, refs_moves):
    codes = [round(math.log(c / closes[-1]) / 1e-8) for c in closes]
    raw = struct.pack("<%di" % len(codes), *codes)
    traces = {str(i): {"legs": [{"moves": {"60": m}}], "past": 120, "tail": 250} for i, m in enumerate(refs_moves)}
    refs = [[i, 1.0, 250] for i in range(len(refs_moves))]
    return {"cutoff": "2026-12-19T10:00:00+00:00", "data": {"units": ["%"], "traces": traces,
            "groups": {"120": {"vol": {"60": {"refs": refs}}}},
            "history": {"codec": "log", "step": 1e-8, "data": base64.b64encode(raw).decode()}}}


with tempfile.TemporaryDirectory() as d:
    cache = os.path.join(d, "cache")
    os.makedirs(os.path.join(cache, "analogs"))
    ta = {"run_date": "2026-12-20", "rows": [
        {"asset": "CHFJPY", "status": "fresh", "primary": "Down", "short": "Trend down", "mom_state": -1, "momentum": "Momentum down",
         "read": "Trend intact", "agreement": {"daily": -1, "weekly": -1, "monthly": 1, "score": -1},
         "confluence": {"matched": True, "net": -1}, "cftc": None, "extension": {"100": {"pct": 30}}},
        {"asset": "UST10Y", "status": "fresh", "primary": "Down", "short": "Trend down", "mom_state": 1, "momentum": "x",
         "read": "x", "agreement": {"score": 1}, "confluence": {"matched": True, "net": 1},
         "cftc": {"contract": "TN", "group": "lev", "quote_z3y": 1.8, "report_date": "2026-12-16"}, "extension": {"100": {"pct": 50}}},
        {"asset": "USDCAD", "status": "fresh", "primary": "Up", "short": "Trend up", "mom_state": 1, "momentum": "x", "read": "x",
         "agreement": {"score": 2}, "confluence": {"matched": True, "net": 3}, "cftc": {"contract": "CAD", "group": "lev", "quote_z3y": 2.0,
         "report_date": "2026-12-16"}, "extension": {"100": {"pct": 99}}}]}
    json.dump(ta, open(os.path.join(cache, "ta_summary.json"), "w"))
    json.dump(book([100 - i * 0.1 for i in range(200)], [-1, -2, -3, -1, 2]), open(os.path.join(cache, "analogs/CHFJPY.json"), "w"))
    json.dump(book([100 + i * 0.1 for i in range(200)], [-1, -2, -3, -1, -2]), open(os.path.join(cache, "analogs/SMI.json"), "w"))
    pos = os.path.join(d, "positions.tsv")
    open(pos, "w").write("id\tdoc_date\tmarket\tstatus\tdir\tunits\tweekly_class\tdaily_class\tlevel\tnote\n"
                         "T-CHFJPY\t2026-12-18\tCHFJPY\tPOSITION\t-1\t1\ths_top\ths_top\t\tshort under neckline\n"
                         "T-UST\t2026-12-18\tUST10Y\tPENDING\t1\t\tasc_tri\tdesc_tri\t\tlong yield\n"
                         "T-CAD\t2026-12-18\tUSDCAD\tPOSITION\t1\t1/2\trounding\tother\t\tlong\n"
                         "T-SMI\t2026-12-18\tSMI\tPENDING\t1\t\tsym_tri\tflag_pennant\t\tpennant\n"
                         "T-CAT\t2026-12-18\tLIVECATTLE\tWATCH\t-1\t\ths_top\ths_top\t\t\n"
                         "T-SPX\t2026-12-18\tSPX\tNO_VIEW\t0\t\t\t\t\tno clue\n")
    pri = os.path.join(d, "priors.tsv")
    open(pri, "w").write("kind\tkey\tn\twin_pct\tavg_R\tmed_R\nwclass\ths_top\t106\t55\t0.95\t0.13\nasset\tfx\t218\t46\t0.64\t-0.04\n")
    out = os.path.join(d, "fw.txt")
    r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "join_desk.py"), "--positions", pos, "--priors", pri,
                        "--out", out, "--today", "2026-12-20", "--now", "06:24", "--cache", cache], capture_output=True, text=True)
    check("join runs", r.returncode == 0)
    t = open(out).read() if os.path.exists(out) else ""
    line = lambda i: next((l for l in t.splitlines() if l.startswith(i + " |")), "")
    check("CHFJPY short with desk down = CONFIRMS", "VERDICT CONFIRMS" in line("T-CHFJPY"))
    check("UST: crowd already long yield votes against", "pos-" in line("T-UST") and "CONFIRMS" not in line("T-UST"))
    check("USDCAD: crowded on his side blocks CONFIRMS", "VERDICT MIXED" in line("T-CAD"))
    check("USDCAD stretched flag", "STRETCHED" in t)
    check("SMI uses proxy trend + analogs", "proxy from analogs closes" in t and "VERDICT" in line("T-SMI") and "NO DESK DATA" not in line("T-SMI"))
    check("weak pattern flagged", "WEAK PATTERN (R79)" in t)
    check("FX option flag", "prefer an option (R18)" in t)
    check("unmapped market = NO DESK DATA", "NO DESK DATA" in line("T-CAT"))
    check("no view = INFO", "VERDICT INFO" in line("T-SPX"))
    check("prior printed", "hs_top n106 win 55%" in t)
    # Overdue CFTC report: no positioning vote (ta_summary suppresses it too), age printed.
    sys.path.insert(0, HERE)
    from join_desk import judge
    ta = {"primary": "Up", "short": "Trend up", "mom_state": 1, "agreement": {"score": 0}, "confluence": {"matched": True, "net": 0},
          "cftc": {"contract": "X", "group": "lev", "quote_z3y": -2.0, "report_date": "2026-11-24",
                   "late": True, "sessions_behind": 3}}
    v, _, votes = judge({"dir": "1"}, ta, None)
    check("late CFTC casts no vote", votes["pos"] == 0)
    ta["cftc"]["late"] = False
    v2, _, votes2 = judge({"dir": "1"}, ta, None)
    check("fresh CFTC against crowd still votes", votes2["pos"] == 1)
    # Stale snapshots: an old ta_summary or analogs book casts no vote and is named.
    r3 = subprocess.run([sys.executable, "-I", os.path.join(HERE, "join_desk.py"), "--positions", pos, "--priors", pri,
                         "--out", out + ".stale", "--today", "2027-01-20", "--now", "06:24", "--cache", cache],
                        capture_output=True, text=True)
    t3 = open(out + ".stale").read() if r3.returncode == 0 else ""
    check("stale ta_summary: votes dropped and named", "ta_summary run_date 2026-12-20 is 31 days old" in t3
          and "CONFIRMS 0" in t3.splitlines()[0])
    check("stale analogs named", "analogs older than 5 days" in t3)
    ta2 = {"primary": "Up", "short": "Trend up", "mom_state": 0, "agreement": {"score": 0},
           "confluence": {"matched": False, "net": 5, "last_bar_date": "2026-12-17"}, "cftc": None}
    v3, _, votes3 = judge({"dir": "1"}, ta2, None)
    check("unmatched confluence casts no vote", votes3["tech"] == 0 and v3 == "MIXED")
    check("header + end", t.startswith("FACTOR WATCH built 2026-12-20 06:24 SGT") and "END FACTOR WATCH 2026-12-20" in t)
    check("no previous file named", "no earlier positions file kept yet" in t)
    prev = os.path.join(d, "positions_prev.tsv")
    open(prev, "w").write("id\tdoc_date\tmarket\tstatus\tdir\tunits\tweekly_class\tdaily_class\tlevel\tnote\n"
                          "P-CHFJPY\t2026-12-11\tCHFJPY\tPENDING\t-1\t\ths_top\ths_top\t\t\n"
                          "P-CAD\t2026-12-11\tUSDCAD\tPOSITION\t1\t1\trounding\tother\t\t\n"
                          "P-GOLD\t2026-12-11\tGOLD\tPOSITION\t1\t1\tflag_pennant\tother\t\t\n"
                          "P-SMI\t2026-12-11\tSMI\tPENDING\t1\t\tsym_tri\tflag_pennant\t\t\n")
    rm = subprocess.run([sys.executable, "-I", os.path.join(HERE, "join_desk.py"), "--positions", pos, "--priors", pri,
                         "--out", out + ".mv", "--today", "2026-12-20", "--now", "06:24", "--cache", cache], capture_output=True, text=True)
    tm = open(out + ".mv").read() if rm.returncode == 0 else ""
    mv = tm.split("MOVES SINCE HIS PREVIOUS UPDATE:")[1].split("\n\n")[0] if "MOVES SINCE" in tm else ""
    check("moves: pending -> position", "CHANGED CHFJPY: PENDING -> POSITION" in mv and "desk now: TL1 Down" in mv)
    check("moves: units cut", "CHANGED USDCAD: units 1 -> 1/2" in mv)
    check("moves: dropped position", "DROPPED GOLD" in mv)
    check("moves: new pending", "NEW UST10Y: PENDING" in mv)
    check("moves: unchanged and watch rows not listed", "SMI" not in mv and "LIVECATTLE" not in mv)
    os.remove(prev)

    media = [{"date": "2026-12-18T18:41:57", "source_url": "https://www.peterlbrandt.com/wp-content/uploads/2026/12/Factor-Update-December-19-2026.pdf"},
             {"date": "2026-12-13T22:14:44", "source_url": "https://www.peterlbrandt.com/wp-content/uploads/2026/12/httpswww.peterlbrandt.comwp-contentuploads202612Factor-Update-December-12-2026.pdf"},
             {"date": "2026-12-12T13:56:55", "source_url": "https://www.peterlbrandt.com/wp-content/uploads/2026/12/Factor-Update-December-12-2026.pdf"},
             {"date": "2026-12-15T12:01:52", "source_url": "https://www.peterlbrandt.com/wp-content/uploads/2026/12/January-Effect_for-2027.pdf"},
             {"date": "2026-12-16T00:00:00", "source_url": "https://www.peterlbrandt.com/wp-content/uploads/2026/12/photo.jpg"}]
    mj = os.path.join(d, "media.json")
    json.dump(media, open(mj, "w"))
    seen = os.path.join(d, "seen.txt")
    open(seen, "w").write("january-effect_for-2027.pdf\n")
    r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "fetch_docs.py"), "--seen", seen, "--out", os.path.join(d, "docs"),
                        "--media-json", mj, "--no-download", "--days", "36500"], capture_output=True, text=True)
    news = [l for l in r.stdout.splitlines() if l.startswith("NEW |")]
    check("fetch: mangled re-upload deduped, seen skipped, non-PDF skipped", len(news) == 2 and "new documents: 2" in r.stdout)
    check("fetch: weekly kind", all("| WEEKLY |" in l for l in news))
    r2 = subprocess.run([sys.executable, "-I", os.path.join(HERE, "fetch_docs.py"), "--seen", seen, "--out", os.path.join(d, "docs"),
                         "--media-json", mj, "--no-download", "--days", "36500"], capture_output=True, text=True)
    check("fetch: unacknowledged documents come back", "new documents: 2" in r2.stdout)
    names = [l.split(" | ")[3] for l in news]
    subprocess.run([sys.executable, "-I", os.path.join(HERE, "fetch_docs.py"), "--seen", seen, "--ack"] + names,
                   capture_output=True, text=True)
    r3 = subprocess.run([sys.executable, "-I", os.path.join(HERE, "fetch_docs.py"), "--seen", seen, "--out", os.path.join(d, "docs"),
                         "--media-json", mj, "--no-download", "--days", "36500"], capture_output=True, text=True)
    check("fetch: after --ack nothing new", "new documents: 0" in r3.stdout)
    bad = [{"date": "2026-12-10T00:00:00", "source_url": "http://127.0.0.1:9/Factor-Update-A.pdf"},
           {"date": "2026-12-11T00:00:00", "source_url": "http://127.0.0.1:9/Interim-B.pdf"}]
    json.dump(bad, open(mj, "w"))
    r4 = subprocess.run([sys.executable, "-I", os.path.join(HERE, "fetch_docs.py"), "--seen", seen, "--out", os.path.join(d, "docs"),
                         "--media-json", mj, "--days", "36500"], capture_output=True, text=True, timeout=120)
    pf = os.path.join(d, "seen_pending.txt")
    check("fetch: failed and held-back documents listed as pending", os.path.exists(pf) and len(open(pf).read().splitlines()) == 2)
    r5 = subprocess.run([sys.executable, "-I", os.path.join(HERE, "join_desk.py"), "--positions", pos, "--priors", pri,
                         "--out", out + ".pend", "--today", "2026-12-20", "--now", "06:24", "--cache", cache], capture_output=True, text=True)
    check("join: pending documents flag STATE NOT CURRENT", r5.returncode == 0 and "STATE NOT CURRENT: 2 Factor document(s)" in open(out + ".pend").read())
    subprocess.run([sys.executable, "-I", os.path.join(HERE, "fetch_docs.py"), "--seen", seen, "--ack", "factor-update-a.pdf", "interim-b.pdf"],
                   capture_output=True, text=True)
    check("ack clears pending", open(pf).read().strip() == "")
    open(mj, "w").write("<html>not json")
    r6 = subprocess.run([sys.executable, "-I", os.path.join(HERE, "fetch_docs.py"), "--seen", seen, "--out", os.path.join(d, "docs"),
                         "--media-json", mj, "--days", "36500"], capture_output=True, text=True)
    check("fetch: failed discovery leaves a STATE NOT CURRENT marker", "FAILED media list" in r6.stdout
          and "|DISCOVERY|" in open(pf).read())
    json.dump([], open(mj, "w"))
    subprocess.run([sys.executable, "-I", os.path.join(HERE, "fetch_docs.py"), "--seen", seen, "--out", os.path.join(d, "docs"),
                    "--media-json", mj, "--days", "36500"], capture_output=True, text=True)
    check("fetch: next good discovery clears the marker", open(pf).read().strip() == "")
    # A pending document that drops out of the media list stays pending and is retried from its stored URL.
    open(pf, "w").write("2026-11-01T00:00|WEEKLY|old-weekly.pdf|http://127.0.0.1:9/old-weekly.pdf\n")
    r7 = subprocess.run([sys.executable, "-I", os.path.join(HERE, "fetch_docs.py"), "--seen", seen, "--out", os.path.join(d, "docs"),
                         "--media-json", mj, "--days", "1"], capture_output=True, text=True, timeout=120)
    check("fetch: pending outside the window is kept and retried", "FAILED old-weekly.pdf" in r7.stdout
          and "old-weekly.pdf" in open(pf).read())
    subprocess.run([sys.executable, "-I", os.path.join(HERE, "fetch_docs.py"), "--seen", seen, "--ack", "old-weekly.pdf"],
                   capture_output=True, text=True)
    check("ack clears the kept pending entry", open(pf).read().strip() == "")
    check("fetch: failed download holds back later documents", "FAILED factor-update-a.pdf" in r4.stdout
          and "interim-b" not in r4.stdout.split("FAILED")[1] and "new documents: 0" in r4.stdout)

print(f"factor watch tests: {'all passed' if not fails else str(fails) + ' failed'}")
sys.exit(1 if fails else 0)
