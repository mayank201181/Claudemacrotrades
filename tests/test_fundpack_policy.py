"""Policy rates in the fundamentals pack end at the rate decided by today (22 Dec 2026: nine of 18 were a decision old).
Made-up series, no network. Run: python3 -I tests/test_fundpack_policy.py"""
import os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "fundpack"))
import fundpack as fp

monthly = {"US": [("2030-10", 3.0), ("2030-11", 3.0)], "JP": [("2030-10", 1.0), ("2030-11", 1.0)], "EA": [("2030-11", 2.0)],
           "GB": [("2030-11", 4.0)], "IN": [("2030-08", 5.0)], "KR": [("2030-11", 2.5)]}
daily = {"US": [("2030-12-14", 3.0), ("2030-12-15", 3.25)], "JP": [("2030-12-15", 1.0)], "EA": [("2030-12-15", 2.0)], "GB": [("2030-12-12", 4.0)]}
decided = [("JP", "2030-12-18", "2030-12-21", 1.25), ("EA", "2030-12-17", "2030-12-23", 2.25), ("US", "2030-06-10", "2030-06-11", 9.0),
           ("KR", "2030-12-29", "2030-12-29", 9.0), ("IN", "2030-12-04", "2030-12-04", 5.5)]
meetings = {"US": ["2030-12-09", "2031-01-27"], "JP": ["2030-12-18"], "GB": ["2030-12-17"], "IN": ["2030-12-04"]}
s, n = fp.policy_now(monthly, daily, decided, meetings, "2030-12-22")

assert s["US"] == [("2030-10", 3.0), ("2030-11", 3.0), ("2030-12", 3.25)] and "US" not in n, (s["US"], n)  # the daily file has the decision
assert s["JP"][-1] == ("2030-12", 1.25) and n["JP"] == "decided 2030-12-18", (s["JP"], n)  # the daily file ends before it
assert s["EA"][-1] == ("2030-12", 2.25) and n["EA"] == "decided 2030-12-17, in force 2030-12-23", (s["EA"], n)
assert s["GB"][-1] == ("2030-12", 4.0) and n["GB"] == "BEFORE the 2030-12-17 decision, look it up", (s["GB"], n)  # nobody has the outcome
assert s["IN"] == [("2030-08", 5.0), ("2030-12", 5.5)], s["IN"]  # no daily file at all
assert s["KR"] == [("2030-11", 2.5)] and "KR" not in n, (s["KR"], n)  # a decision after today is not used
late = fp.policy_now(monthly, daily | {"JP": [("2030-12-22", 1.25)]}, decided, meetings, "2030-12-27")
assert late[0]["JP"][-1] == ("2030-12", 1.25) and "JP" not in late[1], late  # the old line is ignored once the file has caught up
print("fundpack policy tests: OK")
