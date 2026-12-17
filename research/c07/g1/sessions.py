"""Optional inspection of provider hour stamps versus the exchange close.
Run python -m research.c07.g1.sessions. Never print prices or save candles.
"""
from collections import Counter
from urllib.error import HTTPError

import pandas as pd

from technicals import data, h4
from .spot import H4, INDEX


def inspect(asset, cut):
    key = asset["id"]
    sym = h4.ticker(key)
    hours, _, _ = h4.hourly(sym)
    fx = sym.endswith("=X")
    zone = data.CLOCKS.get(key, ("America/New_York",))[0]
    bars = h4.four_hour(hours, cut, fx=fx)
    grid = bars.index[-1]
    hours = h4._finished_hours(hours, grid, fx)
    labels = hours.index.tz_convert(zone)
    labels = labels[labels.second == 0]
    shift = 7 if fx or sym.endswith("=F") or key == "DXY" else 0
    sessions = (labels.tz_localize(None) + pd.Timedelta(hours=shift)).normalize()
    sample = pd.Series(labels, index=sessions).groupby(level=0).last()
    approx = sample.index[-1] - pd.DateOffset(years=1)
    venue = data.WEEK_CALENDARS.get(key) or ("CMES" if sym.endswith("=F") else None)
    if venue:
        cal = data.exchange_calendar(venue, approx.year)
        anchor = cal.date_to_session(approx, direction="previous")
        expected = cal.session_close(anchor).tz_convert(zone)
    else:
        anchor = pd.offsets.BDay().rollback(approx)
        expected = anchor.tz_localize(zone) + pd.Timedelta(hours=17)
    from technicals.h4_calendar import compare, _schedule
    result = compare(key, sym, hours, bars, None, cut)
    if key in {"ASX200","VIX"}:
        bells = _schedule(venue, cut.year, key).dt.tz_convert(zone)
        ends = sample.reindex(bells.index).dropna()
        counts = Counter(zip(bells.loc[ends.index].dt.strftime("%H:%M:%S"), ends.dt.strftime("%H:%M")))
        print(key, "scheduled cutoff vs last provider stamp", counts.most_common(8))
    if fx and hours.index[-1] + pd.Timedelta(hours=1) != grid:
        assert result.get("blocked")
    print(key, venue or "FX", Counter(sample.dt.strftime("%H:%M")).most_common(2),
          "reference", expected, "final stamp", sample.get(anchor), "matched", result.get("start", result.get("missing")))


if __name__ == "__main__":
    selected = set("SPX EURUSD N225 XAUUSD HSI WTI DXY DAX SX5E MOVE VIX USDCNH NIFTY TAIEX SET "
                   "BOVESPA KOSPI CSI300 FTSE ASX200 FTXIN9 STI HSTECH USDINR USDIDR USDMYR".split())
    print("Completed through", H4["generated_utc"], "· reference is venue close, DXY uses the NY desk cut")
    for asset in INDEX["assets"]:
        if asset["id"] in selected:
            try:
                inspect(asset, pd.Timestamp(H4["generated_utc"]))
            except HTTPError as error:
                print(asset["id"], "HTTP", error.code)
                if h4._refused(error):
                    break
