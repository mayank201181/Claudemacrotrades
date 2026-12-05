"""Hungarian banking days from MNB's VIBER settlement calendar.

Source: https://www.mnb.hu/en/payments/settlement-systems/calendar
The checked-in schedule records exceptions to Monday–Friday, including the
November 2026 revision. Outside the published years, require an actual Friday
fixing to produce a weekly close. Never infer a holiday from a missing quote.
"""

import csv
from functools import lru_cache
from pathlib import Path

import pandas as pd


@lru_cache(maxsize=1)
def _exceptions():
    with Path(__file__).with_name("mnb_viber_calendar.csv").open(newline="") as source:
        years = list(csv.DictReader(source))

    def dates(field):
        return pd.to_datetime([r["year"] + "-" + day for r in years for day in r[field].split()])

    return {int(r["year"]) for r in years}, dates("closed_weekdays"), dates("open_saturdays")


def sessions(first, last):
    _, holidays, saturdays = _exceptions()
    extra = saturdays[(saturdays >= first) & (saturdays <= last)]
    return pd.bdate_range(first, last).difference(holidays).union(extra)


def observed_sessions(dates):
    # A published Saturday fixing predating the calendar archive is direct evidence of a banking day.
    years, holidays, saturdays = _exceptions()
    return ((dates.weekday < 5) & ~dates.isin(holidays)) | (
        (dates.weekday == 5) & (~dates.year.isin(years) | dates.isin(saturdays))
    )


def fixing_clock(now, zone, hour, minute):
    local = now.tz_convert(zone)
    cutoff = local.tz_localize(None).normalize()
    if (local.hour, local.minute) < (hour, minute):
        cutoff -= pd.Timedelta(days=1)
    today = now.tz_convert("UTC").tz_localize(None).normalize()
    friday = today - pd.Timedelta(days=(today.weekday() - 4) % 7)
    recent = sessions(cutoff - pd.Timedelta(days=21), max(cutoff, friday))
    target = recent[recent <= cutoff][-1]
    # A shortened week can be labelled on the calendar Friday, never earlier.
    if recent[recent <= friday][-1] > target:
        friday -= pd.Timedelta(days=7)
    return target, friday
