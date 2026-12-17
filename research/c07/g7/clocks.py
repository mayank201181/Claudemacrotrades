"""Generate only the extra Positioning close calendars. Existing markets keep their calendars."""
from pathlib import Path

import exchange_calendars
from scripts.freshness import _sessions, date, DAY
from scripts.positioning_calendar import YEARS


def build():
    first, last = date(min(YEARS),1,1), date(max(YEARS),12,31)
    ny = exchange_calendars.get_calendar("XNYS", start=first.isoformat(), end=last.isoformat())
    early = [d.strftime("%y%m%d") for d in ny.early_closes]
    lines = [f"  const equityEarly = '{' '.join(early)}';", "  const cutHolidays = {"]
    for venue in ("XFED","XCME"):
        days = (first + n*DAY for n in range((last-first).days+1))
        closed = [d.strftime("%y%m%d") for d in days if d.weekday() < 5 and d not in _sessions(venue,d.year)]
        lines.append(f"    {venue}: '{' '.join(closed)}',")
    return "\n".join(lines + ["  };"])


if __name__ == "__main__":
    path = Path("site/positioning.js")
    start, end = "  // python -m research.c07.g7.clocks\n", "  // end close calendars"
    head, rest = path.read_text().split(start)
    _, tail = rest.split(end)
    path.write_text(head + start + build() + "\n" + end + tail)
