"""Test the desk calendars on every Technicals instrument, compare US holiday tables."""

import datetime as dt
import json
import sys
from collections import defaultdict
from pathlib import Path

from scripts import freshness
from scripts.trendlabels import trendlabels as tl
from technicals import feeds


def check(snapshot):
    now = dt.date.fromisoformat(json.loads(Path(snapshot).read_bytes())["as_of"])
    calendars = defaultdict(list)
    for s in feeds.assets():
        cal = freshness.symbol_calendar(s, "technicals")
        calendars[cal].append(s)
    for cal, assets in calendars.items():
        try:
            sessions = [
                now + dt.timedelta(days=i) for i in range(30) if freshness.is_session(cal, now + dt.timedelta(days=i))
            ]
            print(cal, len(sessions), assets[:3])
        except Exception as e:
            print("error", cal, e)
    for cal in ["XSIF", "XCME", "XNYS"]:
        mismatches = []
        for i in range(365):
            day = now - dt.timedelta(days=i)
            if day.weekday() < 5 and (day in tl.us_holidays(day.year)) == freshness.is_session(cal, day):
                mismatches.append(str(day))
        print(cal, "mismatch", mismatches)


if __name__ == "__main__":
    check(sys.argv[1])
