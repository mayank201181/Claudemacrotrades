"""SARB quarterly portfolio outflow in USD using national net flows and monthly exchange rates."""
import calendar
import datetime
import json
from collections import defaultdict
from statistics import mean


def observations(body):
    return {r["Period"][:10]:float(r["Value"]) for r in json.loads(body) if r.get("Value") is not None}


def discover(body, row):
    row["_portfolio_assets"] = observations(body)
    return row["params"]["liabilities_url"]


def discover_second(body, row):
    row["_portfolio_liabilities"] = observations(body)
    return row["params"]["fx_url"]


def parse(body, row):
    exchange = defaultdict(dict)
    for date, value in observations(body).items():
        stamp = datetime.date.fromisoformat(date)
        month = ((stamp.month - 1) // 3 + 1) * 3
        end = datetime.date(stamp.year, month, calendar.monthrange(stamp.year, month)[1]).isoformat()
        exchange[end][stamp.month] = value
    assets = row["_portfolio_assets"]
    liabilities = row["_portfolio_liabilities"]
    flows = {d: assets[d] + liabilities[d] for d in assets.keys() & liabilities.keys()}
    return sorted((date, -value / mean(exchange[date].values()) / 1000)
                  for date, value in flows.items() if len(exchange[date]) == 3)
