"""Dated, cumulative customs releases. Only derived comparisons leave the job."""
import datetime as dt
import re
from xml.etree import ElementTree as ET

import requests

from .http import UA

SGT = dt.timezone(dt.timedelta(hours=8))


def month(day, offset):
    y, m = divmod(day.month - 1 + offset, 12)
    return day.replace(year=day.year + y, month=m + 1)


def download(url, limit=3_000_000):
    # Callers construct fixed official URLs. Never follow an attachment redirect.
    with requests.get(url, headers=UA, timeout=10, stream=True, allow_redirects=False) as r:
        if r.status_code != 200:
            raise ValueError(f"Customs HTTP {r.status_code}")
        body = bytearray()
        for chunk in r.iter_content(65536):
            body.extend(chunk)
            if len(body) > limit:
                raise ValueError("Oversize customs release")
    return bytes(body)


def xml(data):
    # No entity declarations, external stylesheets or embedded code.
    raw = data.encode("utf-8") if isinstance(data, str) else data
    if re.search(rb"<!\s*(?:DOCTYPE|ENTITY)", raw.replace(b"\0", b""), re.I):
        raise ValueError("Unexpected customs XML declaration")
    return ET.fromstring(data)


def compare(day, released, expires, current, previous, labels, url, now):
    """One observation window, two consecutive first prints. Values in percent or JPY bn."""
    if not day < released.date() or released > now or not released < expires <= released + dt.timedelta(days=50):
        raise ValueError("Invalid release clock")
    stats = []
    for key, label in labels.items():
        item = dict(key=key, label=label, unit="JPY bn" if key == "balance" else "% YoY")
        if current.get(key) is not None and previous.get(key) is not None:
            a, b = current[key], previous[key]
            item.update(value=a, prior=b, change=round(a - b, 3))
        stats.append(item)
    if not any("change" in item for item in stats):
        raise ValueError("No matching prior-month release")
    return dict(date=day.isoformat(), previous_date=month(day, -1).isoformat(), url=url, stats=stats,
                released_at=released.isoformat(timespec="minutes"), expires_at=expires.isoformat(timespec="minutes"))


def summary(latest, currency):
    parts = []
    for item in latest["stats"]:
        value = "n/a"
        if "change" in item:
            unit, delta = ("%", "pp") if item["unit"] == "% YoY" else (" JPY bn", "bn")
            value = f"{item['value']:+.1f}{unit} ({item['change']:+.1f}{delta})"
        parts.append(f"{item['label']} {value}")
    return (f"released {latest['released_at']} | until {latest['expires_at']} | "
            f"{currency} YoY (Δ vs {latest['previous_date']}) · " + " · ".join(parts))
