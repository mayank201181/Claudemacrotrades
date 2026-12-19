"""TSA checkpoint travel numbers: people screened nationally per day, published each morning (US Eastern) for the
previous day, with weekend days posted on Monday. One table per year at tsa.gov/travel/passenger-volumes[/YYYY].
Never revised in practice; not seasonally adjusted."""
import datetime as dt
import re
from zoneinfo import ZoneInfo

import pandas as pd
from requests import HTTPError

from .http import get

URL = "https://www.tsa.gov/travel/passenger-volumes"
ROW = re.compile(r"<td[^>]*>\s*(\d{1,2})/(\d{1,2})/(\d{4})\s*</td>\s*<td[^>]*>\s*([\d,]+)\s*</td>", re.S)


def parse(html):
    out = {}
    for m, d, y, n in ROW.findall(html):
        out[dt.date(int(y), int(m), int(d))] = float(n.replace(",", ""))
    return out


def _page(url, optional):
    try:
        return parse(get(url).text)
    except HTTPError as exc:
        if not optional or exc.response is None or exc.response.status_code != 404:
            raise
        return {}


def fetch(today=None):
    today = today or dt.datetime.now(ZoneInfo("America/New_York")).date()
    rows = {d: x for d, x in _page(URL, optional=today.month == 1).items() if d <= today}
    front_year = max(rows).year if rows else None
    for y in range(2019, today.year):
        # TSA can switch the landing page and archive on different days.
        # Missing windows stay blank until the year is available.
        rolling = today.month == 1 and y == today.year - 1
        if rolling and front_year == y:
            continue
        archive = _page(f"{URL}/{y}", optional=rolling and front_year == today.year)
        rows.update({d: x for d, x in archive.items() if d.year == y and d not in rows})
    if not rows or max(rows).year < today.year - 1:
        raise RuntimeError("TSA current and previous year unavailable")
    if len(rows) < 2000:
        raise RuntimeError(f"TSA tables parsed only {len(rows)} days")
    return pd.Series(rows).sort_index()
