"""Run from each worktree to compare seeded cases without switching branches."""
import json
import sys
from contextlib import redirect_stderr
from datetime import UTC, datetime, timedelta
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import pandas as pd

sys.path.insert(0,str(Path.cwd()))
from drivers_live import build as d, laggard as lag
from flows import build as flows
from scripts.freshness import is_session

CLOCK = datetime.strptime(str(20261216),"%Y%m%d").replace(tzinfo=UTC)
DAY = timedelta(days=1)


def outage(*args):
    raise TimeoutError


def quote_stops():
    sessions = pd.bdate_range(end=CLOCK.date(),periods=10)
    tape = {str(sessions[-2].date()): {"TEST|1":[1.,1.,1.]}, str(sessions[-1].date()):{"TEST|1":[2.]}}
    real, _ = lag.rate_series(tape,"TEST",1)
    print("Pooled date promoted despite no accepted print", sessions[-1].date() in real.index)
    print("MA5 evaluated with six closes",lag.trigger(pd.Series(range(6),index=sessions[-6:]),True) is not None)
    with TemporaryDirectory() as tmp, patch.object(lag,"update_cache",outage), patch.object(d,"yahoo",outage), redirect_stderr(StringIO()):
        path = Path(tmp)/"laggards.json"
        path.write_text('{"prior":true}')
        try:
            lag.build(tmp, Path(tmp))
        except ValueError:
            pass
        print("Restored snapshot survived two failed sections",json.loads(path.read_text()).get("prior",False))
    times = [CLOCK-2*DAY, CLOCK-DAY, CLOCK]
    daily = dict(meta={"exchangeTimezoneName":"Asia/Tokyo"}, timestamp=[int(t.timestamp()) for t in times[::2]],
                 indicators={"quote":[{"close":[1.,3.]}]})
    hourly = dict(meta={"symbol":"^N225","dataGranularity":"60m"},
                  timestamp=[int((times[1]+timedelta(hours=6)).timestamp())],
                  indicators={"quote":[{"close":[2.]}]})
    with redirect_stderr(StringIO()):
        got = d.completed_daily_series(daily,"NKY",CLOCK+timedelta(hours=10),lambda:hourly)
    print("Tokyo prior completed session recovered",times[1].date() in got.index)
    print("Flat spread produced directional tag",bool(d.regime({"rates":[dict(ccy="EUR",chg_1m=0.,usd_1m=1.)]})["bits"]))


def history():
    holiday = next(x for x in pd.date_range(CLOCK.date(),periods=52,freq="W-FRI") if not is_session("FX",x.date()))
    wednesday = holiday-2*DAY
    print("Used Wednesday when Thursday missing before Friday closure",
          holiday in flows.weekly_close(pd.Series([1.],index=[wednesday]),True))
    fridays = pd.date_range(end=CLOCK.date(),periods=10,freq="W-FRI")
    panel = pd.DataFrame({"Japan":range(len(fridays))},index=fridays)
    p = pd.Series(range(100,100+len(fridays)),index=fridays,dtype=float)
    old = flows.statistics(panel,dict(USDJPY=p,DXY=p))
    q = p.iloc[3:]
    kwargs = {"previous":old} if "previous" in flows.statistics.__code__.co_varnames else {}
    new = flows.statistics(flows.carry(panel.iloc[3:],old),dict(USDJPY=q,DXY=q),**kwargs)
    print("Derived FX / index observations lost after three-week roll",
          sum(r["series"]["Japan"]["fx_pct"] is not None and s["series"]["Japan"]["fx_pct"] is None for r,s in zip(old,new)),
          sum(r["dxy"] is not None and s["dxy"] is None for r,s in zip(old,new)))


def cftc():
    reports = list(pd.date_range(end=CLOCK.date(),periods=165,freq="W-WED").date)
    reports.insert(-1,CLOCK.date()-2*DAY)
    # The oldest eight observations and the intervening Monday must
    # drop out of the comparison. All seven contracts are present.
    values = [2]*8+[0]*156+[2,1]
    data = [dict(cftc_contract_market_code=c,report_date_as_yyyy_mm_dd=str(day),
                 lev_money_positions_long=n,lev_money_positions_short=0,
                 asset_mgr_positions_long=0,asset_mgr_positions_short=n)
            for n,day in zip(values,reports,strict=True) for _,c,*_ in d.CFTC_FX]
    quotes = pd.Series(1.,index=reports)
    px = {key:quotes for _,_,_,key,_ in d.CFTC_FX if key}
    with patch.multiple(d,get=lambda *a,**kw:json.dumps(data),yahoo=lambda _:quotes,NOW=CLOCK):
        out = d.cftc_usd(px)
        print("Latest report per week, 157-week rank matched",out["lev"]["pct_3y"]==round(100/157))
        px["USDJPY"] = quotes.iloc[:-1]
        try:
            d.cftc_usd(px)
            accepted = True
        except ValueError:
            accepted = False
        print("Accepted a missing Wednesday FX close at Monday's conversion",accepted)


if __name__=="__main__":
    quote_stops()
    history()
    cftc()
