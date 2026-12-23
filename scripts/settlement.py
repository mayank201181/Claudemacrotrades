"""The price of a future at its settlement, for the hours before the exchange's own figure is out.

An exchange settles a contract on the trades of a short window. Their volume-weighted price in Yahoo's one-minute bars
was 0.02% from the settlement on average over the seven sessions to 22 December 2026 and 40 contracts (orange juice
0.08%, oats 0.12%). The last trade of the day was 0.20% from it, silver once 1.9% and orange juice 2.4%.

Fridays: nothing reopens in the evening, and Yahoo writes the settlement over the last bar of the day, also in its
hourly and five-minute bars. The last trades are in the bars before it.

Early closes: Yahoo's bars of every length stop at 13:00 New York, while metals and energy trade on. Its quote does not.
On 27 November 2026 it was the settlement by 17:50, to the last digit, in all nine contracts compared. The bar of 13:00
was 0.5% away for crude, gas and silver, 0.8% for Brent.
"""
import json
from datetime import datetime, time
from urllib.parse import quote
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
# Where each window starts, New York time, and its minutes. Dutch gas has none: its Yahoo contract hardly trades.
WINDOWS = {root: (time.fromisoformat(start), minutes) for roots, start, minutes in (
    ("CC", "11:48", 2), ("KC", "12:23", 2), ("SB", "12:53", 2), ("HG PA", "12:59", 1), ("PL", "13:04", 1),
    ("SI", "13:24", 1), ("OJ", "13:28", 2), ("GC", "13:29", 1), ("GF HE LE", "13:59", 1),
    ("CT KE ZC ZL ZM ZO ZR ZS ZW", "14:14", 1), ("BZ CL HO NG RB", "14:28", 2),
    ("TN UB ZB ZF ZN ZQ ZT", "14:59", 1), ("ES NKD NQ RTY YM", "15:59", 1)) for root in roots.split()}


def at_settlement(contract, day, get, quoted=None):
    """(the price of the contract's settlement window on that day, True), or (the last trade before its end, False)
    when nobody traded in it. LookupError without either. get reads a URL.

    quoted: the day's last quote. It is the answer when the bars stop before the window, as after an early close.
    """
    start, minutes = WINDOWS[contract.split(".")[0][:-3]]
    start = datetime.combine(day, start, NY).timestamp()
    first, end = int(start) - 6 * 3600, int(start) + 60 * minutes
    close = int(datetime.combine(day, time(17), NY).timestamp())
    chart = json.loads(get(f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(contract)}"
                           f"?period1={first}&period2={close}&interval=1m&includePrePost=true"))["chart"]["result"][0]
    bars = zip(chart.get("timestamp", ()), *(chart["indicators"]["quote"][0].get(k, ()) for k in
                                             ("high", "low", "close", "volume")))
    bars = [(t, h, low, c, v or 0) for t, h, low, c, v in bars if first <= t < close and None not in (h, low, c)]
    traded = [(h + low + c, v) for t, h, low, c, v in bars if start <= t < end and v]
    if traded:
        return sum(x * v for x, v in traded) / 3 / sum(v for _, v in traded), True
    if quoted is not None and not any(t >= start for t, *_ in bars):
        return quoted, False
    before = [c for t, _, _, c, _ in bars if t < end]
    if before:
        return before[-1], False
    raise LookupError(contract)
