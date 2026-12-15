"""Alternative-data series. To add one: write a fetcher in sources/ that returns a pandas Series indexed by
datetime.date, then add one entry here. kind picks the comparison set in core.py:
  daily   - one row per day with a weekly travel pattern (day-of-week aligned and holiday-adjusted YoY)
  weekly  - one row per week (4- and 13-week averages against the same weeks a year earlier)
  level   - an index or rate whose level already means something (YoY or change, percentile, distance from a base)
max_lag  - calendar days from the latest observation to today (SGT) before the panel shows STALE; set from the
           publisher's own schedule.
better   - "up" or "down": which way is stronger activity (claims: down).
why      - one line on the macro read and the main caveat.
"""
import datetime as dt

from .sources import eia, fred, indeed, tsa

SERIES = [
    dict(id="tsa", name="TSA checkpoint throughput", group="US consumer: travel", country="US", kind="daily",
         fetch=tsa.fetch, unit="people / day", better="up", max_lag=4,
         source="TSA (tsa.gov/travel/passenger-volumes)", url="https://www.tsa.gov/travel/passenger-volumes",
         why="Daily count of people screened at US airports: discretionary services demand, business travel and "
             "leisure. Not seasonally adjusted, never revised. Weather, airline outages and shutdown-era FAA flight "
             "cuts move single weeks; read the 28- and 91-day lines for trend and confirm with jet fuel demand."),
    dict(id="jet", name="Jet fuel product supplied", group="US consumer: travel", country="US", kind="weekly",
         fetch=lambda: eia.fetch("WKJUPUS2"), unit="kb/d", better="up", max_lag=13,
         source="EIA Weekly Petroleum Status Report", url="https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=WKJUPUS2&f=W",
         why="Air-travel cross-check on TSA (includes cargo and military). The weekly print is noisy; use the "
             "4-week line."),
    dict(id="gasoline", name="Gasoline product supplied", group="US consumer: driving", country="US", kind="weekly",
         fetch=lambda: eia.fetch("WGFUPUS2"), unit="kb/d", better="up", max_lag=13,
         source="EIA Weekly Petroleum Status Report", url="https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=WGFUPUS2&f=W",
         why="Implied US gasoline demand: driving, so a check on whether people who fly less drive instead. Weekly "
             "noise is large (inventory timing); the 4- and 13-week lines carry the signal. Structural efficiency "
             "gains pull the trend down about 0.5-1% a year."),
    dict(id="claims", name="Initial jobless claims", group="US labour", country="US", kind="weekly",
         fetch=lambda: fred.fetch("ICSA"), unit="claims / week (SA)", better="down", max_lag=12, seasonal=False,
         source="US Department of Labor via FRED (ICSA)", url="https://fred.stlouisfed.org/series/ICSA",
         why="Weekly layoffs. Rising claims lead payrolls; seasonal adjustment struggles around Thanksgiving, "
             "Christmas and the January reset, so lean on the 4-week line and the YoY."),
    dict(id="wei", name="NY Fed Weekly Economic Index", group="US activity", country="US", kind="level",
         fetch=lambda: fred.fetch("WEI", "2008-01-01"), unit="% (4-quarter GDP growth scale)", better="up", max_lag=12,
         params=dict(yoy_lag_days=364, pct_start=dt.date(2008, 1, 1), change_days=91),
         source="Federal Reserve Bank of New York via FRED (WEI)", url="https://fred.stlouisfed.org/series/WEI",
         why="Ten weekly series (claims, fuel sales, steel, rail, retail, payroll tax) scaled to read as year-on-year "
             "real GDP growth; the composite this tab's single series should agree with before a view leans on them."),
] + [
    dict(id=f"indeed_{c.lower()}", name=f"Indeed job postings, {n}", group="Labour demand", country=c, kind="level",
         fetch=(lambda c=c: indeed.fetch(c)), unit="index, 1 Feb 2020 = 100 (SA)", better="up", max_lag=16,
         params=dict(yoy_lag_days=364, pct_start=dt.date(2020, 2, 1), base=100.0, change_days=91, stride=7),
         source="Indeed Hiring Lab (CC BY 4.0)", url="https://github.com/hiring-lab/job_postings_tracker",
         why="Postings on Indeed, a 7-day trailing average: labour demand weeks before JOLTS or national vacancy "
             "surveys. Indeed's own share of the market moves the level, so read the change and the cross-country "
             "ranking more than the level.")
    for c, n in (("US", "US"), ("GB", "UK"), ("CA", "Canada"), ("AU", "Australia"), ("DE", "Germany"), ("FR", "France"))
]
