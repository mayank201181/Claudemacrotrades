"""Year-over-year growth in Bank of Canada month-end monetary aggregates."""
import calendar
from datetime import date
import json


def parse(body, row):
    report = json.loads(body)
    series = row["params"]["series"]
    if series not in report["seriesDetail"]:
        raise ValueError(f"Missing Bank of Canada monetary aggregate {series}")
    balances = {}
    for observation in report["observations"]:
        value = observation.get(series, {}).get("v")
        if value is None:
            continue
        month = date.fromisoformat(observation["d"])
        balances[month.year, month.month] = float(value)

    growth = []
    for (year, month), value in sorted(balances.items()):
        preceding = balances.get((year - 1, month))
        if preceding:
            period_end = date(year, month, calendar.monthrange(year, month)[1])
            growth.append((period_end.isoformat(), (value / preceding - 1) * 100))
    return growth
