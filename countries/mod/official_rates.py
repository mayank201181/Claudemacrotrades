"""Observed official tails for the Countries dashboard's existing rates.
Use only confirmed Treasury daily curves and effective policy rate histories.
"""
import csv
from datetime import date, datetime, timedelta
import io
import math
from zoneinfo import ZoneInfo


def parse(body, row):
    source = row['params']['source']
    zone = {'treasury': 'America/New_York', 'boe': 'Europe/London'}[source]
    instant = datetime.fromisoformat(row['_fetched_utc']).astimezone(ZoneInfo(zone))
    cutoff = instant.date()
    if source == 'treasury' and instant.hour < 17:
        cutoff -= timedelta(days=1)
    text = io.StringIO(body.decode('utf-8-sig'))
    records = csv.reader(text)
    head = next(records)
    if source == 'treasury':
        fields = row['params']['tenors']
        head = [v.upper() for v in head]
        # A 10y nominal and a 10y real share a column label. Verify the
        # curve too, so a redirect to the other table cannot change a rate.
        real = row['params'].get('real', False)
        if ('2 YR' in head) == real or '5 YR' not in head or '10 YR' not in head:
            raise ValueError('Unexpected Treasury par curve')
        stamp, columns, pattern = 'DATE', fields, '%m/%d/%Y'
    else:
        stamp, columns, pattern = 'DATE', ['IUDBEDR'], '%d %b %Y'
    if any(head.count(k) != 1 for k in [stamp, *columns]):
        raise ValueError('Missing or repeated rate or date column')
    time_col = head.index(stamp)
    idx = [head.index(k) for k in columns]
    output = {}
    for values in records:
        if not values or not values[time_col].strip() or any(values[k] in ('', 'N/A', 'NA', 'n.a.') for k in idx):
            continue
        day = datetime.strptime(values[time_col].strip(), pattern).date()
        if day > cutoff:
            continue
        nums = [float(values[k]) for k in idx]
        v = nums[0] if len(nums) == 1 else round(100 * (nums[0] - nums[1]), 6)
        if not math.isfinite(v) or (day in output and output[day] != v):
            raise ValueError('Invalid or conflicting official rates')
        output[day] = v
    # Verify the latest three months of overlap without replacing older history.
    return [(day.isoformat(), output[day]) for day in sorted(output)[-90:]]
