"""Checks section K (facts block, 13 Dec 2026) of marketpack.py on synthetic inputs: US curve changes against the
same file's previous date, 2s10s sign, the last policy-rate change, the meeting-since and old-reading flags, the
publisher-local to SGT conversion of the release calendar and the OUT / DUE split by the build clock.
Standard library only, no network. Run: python3 -I test_marketpack_k.py"""
import datetime as dt, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import marketpack as mp

fails = []


def check(name, cond, detail=""):
    if not cond:
        fails.append(f"{name}: {detail}")


# K1: 3 Dec 2026 case. The Gemini editions printed 2s10s -13bp; the Treasury file had about +21bp.
nom = {dt.date(2026, 12, 1): {"2YR": 4.84, "5YR": 4.80, "10YR": 5.06, "30YR": 5.42},
       dt.date(2026, 12, 2): {"2YR": 4.86, "5YR": 4.82, "10YR": 5.07, "30YR": 5.43}}
real = {dt.date(2026, 12, 1): {"10YR": 2.88}, dt.date(2026, 12, 2): {"10YR": 2.91}}
L = mp.k_curve_lines(nom, real, expected=dt.date(2026, 12, 2))
check("2s10s sign", "2s10s +21bp (prior +22bp, -1bp)" in L[0], L[0])
check("10Y change vs same file", "10Y 5.07% (+1bp)" in L[0], L[0])
check("real yield change", "10Y real 2.91% (+3bp)" in L[1], L[1])
check("breakeven", "10Y breakeven 2.16% (-2bp)" in L[1], L[1])
# 5 Dec case: real 10Y fell 2.95 -> 2.90; the editions had +7bp off a stale 2.83
L = mp.k_curve_lines({dt.date(2026, 12, 3): {"10YR": 5.08}, dt.date(2026, 12, 4): {"10YR": 5.01}},
                     {dt.date(2026, 12, 3): {"10YR": 2.95}, dt.date(2026, 12, 4): {"10YR": 2.90}}, expected=dt.date(2026, 12, 4))
check("real yield fall", "10Y real 2.90% (-5bp)" in L[1], L[1])
check("fresh curve not flagged", "STALE" not in L[0] and "STALE" not in L[1], L)
# Codex P1 on PR #400: a failed current-month file leaves last month's curve; it must be flagged, each curve on its own
L = mp.k_curve_lines({dt.date(2026, 11, 27): {"10YR": 4.94}, dt.date(2026, 11, 30): {"10YR": 4.93}},
                     {dt.date(2026, 12, 10): {"10YR": 2.80}, dt.date(2026, 12, 11): {"10YR": 2.79}}, expected=dt.date(2026, 12, 11))
check("stale nominal flagged", "STALE by 9 d (last 2026-11-30" in L[0], L[0])
check("fresh real not flagged", "STALE" not in L[1], L[1])
check("no breakeven across mismatched dates", "breakeven" not in L[1], L[1])
check("expected session, Sat SGT morning", mp.k_expected_ust(dt.datetime(2026, 12, 12, 22, 38, tzinfo=dt.timezone.utc)) == dt.date(2026, 12, 11))
check("expected session, Mon SGT morning", mp.k_expected_ust(dt.datetime(2026, 12, 13, 22, 38, tzinfo=dt.timezone.utc)) == dt.date(2026, 12, 11))
check("expected session, Tue SGT morning (the Mon file may not be out at 17:38 ET)", mp.k_expected_ust(dt.datetime(2026, 12, 14, 22, 38, tzinfo=dt.timezone.utc)) == dt.date(2026, 12, 11))
check("expected session, after 18:00 ET", mp.k_expected_ust(dt.datetime(2026, 12, 14, 23, 30, tzinfo=dt.timezone.utc)) == dt.date(2026, 12, 14))
check("one date only", mp.k_curve_lines({dt.date(2026, 12, 4): {"10YR": 5.0}}, {})[0].endswith("unavailable"))

# last change
check("last change", mp._last_change([("2026-12-08", 4.0), ("2026-12-09", 4.0), ("2026-12-10", 4.25), ("2026-12-11", 4.25)])
      == (4.25, "2026-12-10", 4.0))
check("no change in history", mp._last_change([("2026-12-08", 2.5), ("2026-12-09", 2.5)]) == (2.5, "2026-12-08", None))
check("empty", mp._last_change([]) is None)

# meeting flags: RBI case (BIS reading 19 Oct, meeting 4 Dec)
meet = mp.k_meetings("country,indicator,release_date\nIndia,policy_rate,2026-12-04\nIndia,policy_rate,2027-02-05\n"
                     "Japan,policy_rate,2026-12-18\nJapan,cpi_yoy,2026-12-10\n")
check("meetings parsed", meet == {"India": [dt.date(2026, 12, 4), dt.date(2027, 2, 5)], "Japan": [dt.date(2026, 12, 18)]}, meet)
f = mp.k_meeting_flag("India", dt.date(2026, 10, 19), meet, dt.date(2026, 12, 13))
check("meeting since", f.startswith("MEETING SINCE: 2026-12-04"), f)
check("no flag", mp.k_meeting_flag("Japan", dt.date(2026, 12, 8), meet, dt.date(2026, 12, 13)) == "")
check("decision today", mp.k_meeting_flag("Japan", dt.date(2026, 12, 15), meet, dt.date(2026, 12, 18)).startswith("DECISION TODAY"))
# ECB 17 Dec 2026: read on the decision day, new rate effective 23 Dec -> still flagged on 18 Dec
meet_ea = mp.k_meetings("country,indicator,release_date\nEuro area,policy_rate,2026-12-17\nCanada,policy_rate,2026-12-10\n")
f = mp.k_meeting_flag("Euro area", dt.date(2026, 12, 17), meet_ea, dt.date(2026, 12, 18), dt.date(2026, 9, 16))
check("meeting on reading day", f.startswith("MEETING SINCE: 2026-12-17"), f)
# the ECB's daily series still prints the old rate on 22 Dec: flagged until the new rate shows, and not for ever after a hold
f = mp.k_meeting_flag("Euro area", dt.date(2026, 12, 22), meet_ea, dt.date(2026, 12, 23), dt.date(2026, 9, 16))
check("decided, not yet in the series", f.startswith("MEETING SINCE: 2026-12-17"), f)
check("a hold stops being flagged after a week", mp.k_meeting_flag("Euro area", dt.date(2026, 12, 25), meet_ea, dt.date(2026, 12, 26),
                                                                   dt.date(2026, 9, 16)) == "")
check("change on meeting day clears", mp.k_meeting_flag("Canada", dt.date(2026, 12, 10), meet_ea, dt.date(2026, 12, 14),
                                                         dt.date(2026, 12, 10)) == "")
check("change after meeting clears", mp.k_meeting_flag("Euro area", dt.date(2026, 12, 23), meet_ea, dt.date(2026, 12, 24),
                                                        dt.date(2026, 12, 23)) == "")
check("old reading", mp.k_meeting_flag("Taiwan", dt.date(2024, 3, 22), meet, dt.date(2026, 12, 13)).startswith("OLD READING"))

# release calendar: local time -> SGT, OUT / DUE by the build clock
csv_text = ("country,indicator,release_date,release_time_local,tz,period_covered,source_url,publisher_event\n"
            "United States,cpi_yoy,2026-12-10,08:30,America/New_York,November 2026,u,Consumer Price Index\n"
            "United States,cpi_mom,2026-12-10,08:30,America/New_York,November 2026,u,Consumer Price Index\n"
            "Australia,real_gdp_qoq,2026-12-02,11:30,Australia/Sydney,September 2026,u,\"National Accounts\"\n"
            "Canada,cpi_yoy,2026-12-14,,America/Toronto,November 2026,u,Consumer Price Index\n"
            "Japan,cb_balance_sheet,2026-12-14,08:50,Asia/Tokyo,,u,Bank of Japan Accounts (Every Ten Days)\n"
            "United Kingdom,cpi_yoy,2026-12-16,07:00,Europe/London,November 2026,u,Consumer price inflation\n")
rel = mp.k_cal_from_csv(csv_text)
check("dedupe same release", sum(1 for x in rel if x["c"] == "United States") == 1, rel)
us = [x for x in rel if x["c"] == "United States"][0]
check("NY 08:30 is 21:30 SGT", us["when"] == dt.datetime(2026, 12, 10, 21, 30, tzinfo=mp.SGT), us["when"])
au = [x for x in rel if x["c"] == "Australia"][0]
check("Sydney 11:30 AEDT is 08:30 SGT", au["when"] == dt.datetime(2026, 12, 2, 8, 30, tzinfo=mp.SGT), au["when"])
built = dt.datetime(2026, 12, 11, 6, 38, tzinfo=mp.SGT)
L, n_out, n_due = mp.k_release_lines(rel, built)
check("CPI out", any(x.startswith("OUT Thu 10 Dec 21:30 SGT · United States · Consumer Price Index") for x in L), L)
check("old release outside window", not any("Australia" in x for x in L), L)
check("future beyond 24h not listed", not any("United Kingdom" in x for x in L), L)
built = dt.datetime(2026, 12, 2, 7, 30, tzinfo=mp.SGT)  # Carbon's usual send: AU GDP still pending
L, _, _ = mp.k_release_lines(rel, built)
check("AU GDP due before 08:30 SGT", any(x.startswith("DUE Wed 02 Dec 08:30 SGT · Australia") for x in L), L)
built = dt.datetime(2026, 12, 14, 6, 38, tzinfo=mp.SGT)
L, _, _ = mp.k_release_lines(rel, built)
check("undated today is pending", any(x.startswith("TODAY, time not published · Canada") for x in L), L)
check("balance-sheet stats counted, not listed", not any("Bank of Japan Accounts" in x for x in L[:-1]) and L[-1].startswith("(1 "), L)

# the Countries snapshot fallback (times already SGT)
rel2 = mp.k_cal_from_json([{"c": "United States", "d": "2026-12-15", "t": "21:30", "ev": "Producer Price Index", "per": "November 2026"},
                           {"c": "India", "d": "2026-12-15", "t": "", "ev": "PLFS", "per": ""}])
check("json SGT time", rel2[0]["when"] == dt.datetime(2026, 12, 15, 21, 30, tzinfo=mp.SGT), rel2)
check("json no time", rel2[1]["when"] is None, rel2)

if fails:
    print("FAIL\n" + "\n".join(fails))
    sys.exit(1)
print("ok: section K checks passed")
