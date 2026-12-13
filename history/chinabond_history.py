"""MOF-China Government Bond Yield Curve, percentage yields at published tenors."""
from datetime import date, datetime
import json
import math
from zoneinfo import ZoneInfo

from hybrid import transport


# The official nameType=1 page uses this Y/Z date-range request for all tenors.
# Its public ycDefId identifies the MOF sovereign curve, even if labels overlap.
CURVE_ID = "2c9081e50a2f9606010a3068cae70001"
FIRST = "2006-03-01"
BEIJING = ZoneInfo("Asia/Shanghai")
YEARS = {f"{t}Yr": t for t in (1, 2, 3, 5, 7, 10, 30)}
URL = "https://yield.chinabond.com.cn/cbweb-czb-web/czb/czbQueryYz"


def _panel(start, end):
    url = f"{URL}?zblx=yz&gjqx=0&startTime={start}&endTime={end}&locale=en_US&qxmc=1"
    curves = json.loads(transport.get_bytes(url, timeout=90))
    if not isinstance(curves, list):
        raise ValueError("Unexpected ChinaBond response")
    points = {}
    for node in curves:
        if node.get("ycDefId") != CURVE_ID:
            raise ValueError("Unexpected ChinaBond curve")
        code = node["ycDefName"]
        if code not in YEARS:
            continue
        if node["dcq"] != YEARS[code] or code in points:
            raise ValueError("Ambiguous ChinaBond maturity")
        series = points[code] = {}
        for stamp, value in node["seriesData"]:
            # The chart encodes Beijing midnight in Unix milliseconds.
            if type(stamp) is not int:
                raise ValueError("Invalid ChinaBond timestamp")
            day = datetime.fromtimestamp(stamp / 1000, BEIJING).date().isoformat()
            if not start <= day <= end or day in series:
                raise ValueError("Unexpected ChinaBond date")
            if value is None:
                continue
            if type(value) not in (int, float) or not math.isfinite(value):
                raise ValueError("Invalid ChinaBond yield")
            series[day] = value
    return points


def read(ctx, code, start, end):
    """Return one named YTM node. Share a single public request across the curve."""
    if code not in YEARS:
        raise ValueError("Unknown ChinaBond maturity")
    start = max(FIRST, date.fromisoformat(start).isoformat())
    end = date.fromisoformat(end).isoformat()
    if end < start:
        return {}
    panel = ctx.once(("mof-china-ytm", start, end), lambda: _panel(start, end))
    return panel.get(code, {})
