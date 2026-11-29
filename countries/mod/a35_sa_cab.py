"""Quarterly SARB current account in USD at the average of national monthly USD/ZAR."""
from collections import defaultdict
from statistics import mean
from a35_sa_portfolio import observations
import calendar
import datetime


def discover(body, row):
    row["_ca_rand_million"] = observations(body)
    return row["params"]["fx_url"]


def parse(body, row):
    rates = defaultdict(dict)
    for day, value in observations(body).items():
        stamp = datetime.date.fromisoformat(day)
        month = (1 + (stamp.month - 1) // 3) * 3
        quarter = datetime.date(stamp.year, month, calendar.monthrange(stamp.year, month)[1]).isoformat()
        rates[quarter][stamp.month] = value
    return sorted((day, rand / mean(rates[day].values()) / 1000)
                  for day, rand in row["_ca_rand_million"].items() if len(rates[day]) == 3)
