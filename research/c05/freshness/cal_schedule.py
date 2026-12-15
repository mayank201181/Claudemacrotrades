"""Inspect schedule names used by the standalone fallbacks."""

import json
import sys
from pathlib import Path

import holidays

for calendar in ("XCME", "XNYS", "XSIF", "XECB"):
    year = int(json.loads(Path(sys.argv[1]).read_bytes())["as_of"][:4])
    print(calendar, sorted(holidays.financial_holidays(calendar, years=year).items()))
