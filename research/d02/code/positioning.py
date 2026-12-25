"""Public CFTC futures-only context. No trading signal or position inference for OTC books."""
from io import BytesIO
import pandas as pd

from common import fetch

# Latest observation in the CFTC release files at the scan cutoff.
AS_OF = pd.Timestamp("2026-12-08")
BASE = "https://www.cftc.gov/files/dea/history/"
DATE = "Report_Date_as_YYYY-MM-DD"
CODE = "CFTC_Contract_Market_Code"


def positions(report, group, markets):
    """Net contracts as % of all open interest. Rank within the last 52 reports."""
    long, short = [f"{group}_Positions_{side}_All" for side in ("Long", "Short")]
    records = []
    for year in (2025, 2026):
        raw = fetch(f"{BASE}fut_{report}_txt_{year}.zip")
        data = pd.read_csv(BytesIO(raw), compression="zip", dtype={CODE: str},
                           usecols=[DATE, CODE, long, short, "Open_Interest_All"],
                           parse_dates=[DATE])
        records.append(data[data[CODE].isin(markets)])
    series = pd.concat(records).set_index(DATE).sort_index().loc[:AS_OF]
    for code, market in markets.items():
        m = series.loc[series[CODE] == code].tail(52)
        if len(m) != 52 or not m.index.is_unique or m.index.max() != AS_OF:
            raise ValueError(f"Recheck {market} weekly CFTC sample")
        net = (m[long] - m[short]) / m["Open_Interest_All"] * 100
        yield dict(market=market, group=group, date=m.index[-1].date(), n=len(m),
                   pct_OI=net.iloc[-1], rank_low_to_high=net.rank().iloc[-1])


def main():
    rows = [
        *positions("fin", "Lev_Money", {"13874+": "S&P consolidated",
                                       "043602": "10Y note", "232741": "AUD"}),
        *positions("disagg", "M_Money", {"088691": "COMEX gold"}),
    ]
    print(pd.DataFrame(rows).round(2).to_string(index=False))


if __name__ == "__main__":
    main()
