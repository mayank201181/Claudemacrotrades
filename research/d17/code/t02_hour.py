"""Topic 2. Last regularly scheduled hour on public Yahoo exchange-stamped bars."""
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import json
from urllib.parse import quote
from urllib.request import Request, build_opener, HTTPRedirectHandler

import numpy as np
import pandas as pd

D = Path(__file__).resolve().parents[1]
CACHE = D / ".cache/t02_hour"
END = pd.Timestamp("2026-12-30")
START_CHECK = "2026-12-22"
NY = "America/New_York"
# name: vendor symbol, closing timezone, scheduled end (hour, minute)
CLOCK = {
    "SPX": ("^GSPC", NY, 16, 0),
    "NDX": ("^NDX", NY, 16, 0),
    "NKY": ("^N225", "Asia/Tokyo", 15, 30),
    "KOSPI": ("^KS11", "Asia/Seoul", 15, 30),
    "HSI": ("^HSI", "Asia/Hong_Kong", 16, 0),
    "DAX": ("^GDAXI", "Europe/Berlin", 17, 30),
    "EURUSD": ("EURUSD=X", NY, 17, 0),
    "USDJPY": ("USDJPY=X", NY, 17, 0),
    "AUDUSD": ("AUDUSD=X", NY, 17, 0),
    "TY": ("ZN=F", NY, 17, 0),
    "Gold": ("GC=F", NY, 17, 0),
    "WTI": ("CL=F", NY, 17, 0),
}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def read_hour(name, interval="1h"):
    sym, zone, _, _ = CLOCK[name]
    span = {"1h": "729d", "15m": "59d"}[interval]
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/"
           + quote(sym, safe="") + f"?interval={interval}&range={span}")
    CACHE.mkdir(exist_ok=True, parents=True)
    target = CACHE / (name + "_" + interval + ".json")
    meta = target.with_suffix(".meta")
    if not target.exists():
        req = Request(url, headers={"User-Agent": "D17-public-research/1.0"})
        with build_opener(NoRedirect).open(req, timeout=40) as response:
            raw = response.read()
        receipt = dict(market=name, interval=interval, url=url, sha256=sha256(raw).hexdigest(),
                       fetched_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"))
        meta.write_text(json.dumps(receipt))
        target.write_bytes(raw)
    receipt = json.loads(meta.read_text())
    raw = target.read_bytes()
    assert receipt['sha256'] == sha256(raw).hexdigest() and receipt['url'] == url
    data, = json.loads(raw)["chart"]["result"]
    assert data['meta']['symbol'] in {sym, "JPY=X" if name == "USDJPY" else sym}
    utc = pd.to_datetime(data["timestamp"], unit="s", utc=True)
    local = utc.tz_convert(zone).tz_localize(None)
    bars = pd.DataFrame(data["indicators"]["quote"][0], index=local).sort_index()
    # Keep only scheduled minute boundaries. Vendor can append a current quote.
    bars = bars[(bars.index < END + pd.Timedelta(days=1)) & (bars.index.second == 0)]
    return bars, receipt


# Equity 60-minute candles start at the cash open, leaving a final 30-minute
# stub. Use the quarter-hour bar starting 60 minutes before the cash close,
# *not* the last full vendor candle. Asian lunch breaks do not enter this test.
EQUITY = tuple(CLOCK)[:6]
FUT = ("TY", "Gold", "WTI")
SHORT = {
    "SPX": {"2026-11-27": 13, "2026-12-24": 13},
    "NDX": {"2026-11-27": 13, "2026-12-24": 13},
    "HSI": {"2026-12-24": 12},
    "DAX": {"2026-12-30": 14},
}


def body(name, daily):
    """Day and final-hour signs. Cash endpoint includes the auction if reported."""
    sym, zone, hh, mm = CLOCK[name]
    bars, receipt = read_hour(name, "15m" if name in EQUITY else "1h")
    dates = daily.loc[bars.index[0].normalize():].index
    ends = pd.Series(dates + pd.Timedelta(hours=hh, minutes=mm), index=dates)
    for day, hour in SHORT.get(name, {}).items():
        if pd.Timestamp(day) in dates:
            ends.at[pd.Timestamp(day)] = pd.Timestamp(day) + pd.Timedelta(hours=hour)
    t0 = ends - pd.Timedelta(hours=1)
    # A duplicated 01:00 at DST rollback is outside these day endpoints.
    bars = bars[~bars.index.duplicated(keep=False)]
    hop = bars.open.reindex(t0).to_numpy()
    sessions = daily.reindex(dates)
    op = sessions.open.copy()
    cl = sessions.close.copy()
    if name in FUT:
        # Futures settle before the final hour. Measure the full session with
        # the final 16:00-17:00 bar. Enter at the *next* session open.
        cl[:] = bars.close.reindex(t0).to_numpy()
        op[:] = bars.open.reindex(ends - pd.Timedelta(hours=23)).to_numpy()
    ok = op.gt(0) & cl.gt(0) & (hop > 0) & sessions.close.notna()
    out = pd.DataFrame(index=dates)
    out["market"] = name
    out["zone"] = zone
    out["from_local"] = t0.dt.strftime("%H:%M")
    out["to_local"] = ends.dt.strftime("%H:%M")
    out["day_bp"] = ((cl / op - 1) * 1e4).where(ok)
    out["hour_bp"] = ((cl / hop - 1) * 1e4).where(ok)
    out["hour_side"] = np.where(ok, np.where((cl - op)*(cl - hop) > 0,
                                              np.sign(cl - op), 0), np.nan)
    receipt.update(symbol=sym, first_vendor_bar=str(bars.index[0]),
                   first_usable=str(out.hour_side.first_valid_index().date()),
                   last_usable=str(out.hour_side.last_valid_index().date()),
                   complete_dates=int(ok.sum()), eligible_dates=len(out))
    for d in pd.date_range(START_CHECK, END):
        receipt[str(d.date())] = ("no daily session" if d not in dates else
                                  "ok" if ok.loc[d] else "unknown")
    return out.rename_axis("signal").reset_index(), receipt


def save_marks():
    from common import daily
    marks, receipts = [], []
    for k in CLOCK:
        m, r = body(k, daily(CLOCK[k][0]))
        marks.append(m)
        receipts.append(r)
    pd.concat(marks).to_csv(D / "cases/t02_last_hour.csv", index=False, float_format="%.6f")
    pd.DataFrame(receipts).to_csv(D / "cases/t02_hour_sources.csv", index=False)


if __name__ == "__main__":
    save_marks()
