"""Requested USD/CNH anchor sensitivity using the Bank of England SDR basket observation.

--refresh downloads the BoE's London-noon spot quotes from its designated IMF
distributor and cross-checks the reporting date against a separate BoE London
business-day series. The default uses the bundled, frozen extract.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime
from html import unescape
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from hps.data import legacy_panel
from hps.fixed import Blocks, bh, block_inference, placebo_pass, rng_for, shift_statistics, terminal_moves, walk_forward
from hps.legacy import Leg, best_direction, calibrate_move, hit_rate, pair_windows

BOE_NOTICE = "https://www.bankofengland.co.uk/markets/market-notices/2016/exchange-rate-information-for-calculation-of-the-sdr-october-2016"
SDR = "https://www.imf.org/external/np/fin/data/rms_sdrv.aspx"
RULE = "https://www.imf.org/external/np/pp/eng/2016/101816.pdf"
DAYS = ("https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?"
        "csv.x=yes&Datefrom=01/Oct/2016&Dateto=01/Dec/2026&SeriesCodes=XUDLUSS&CSVF=TN&UsingCodes=Y&VPD=Y&VFD=N")
SYMBOLS = {"Chinese yuan": "USDCNH", "Euro": "EURUSD", "Japanese yen": "USDJPY", "U.K. pound": "GBPUSD"}
T = 63
SEED = 20261202


def request(url: str, post: dict | None = None) -> bytes:
    payload = urllib.parse.urlencode(post).encode() if post else None
    req = urllib.request.Request(url, data=payload, headers={"User-Agent": "Mozilla/5.0", "Referer": url})
    with urllib.request.urlopen(req, timeout=60) as result:
        return result.read()


def refresh() -> None:
    page = request(SDR).decode()
    form = {k:unescape(v) for k,v in re.findall(r'<input type="hidden" name="([^"]+)"[^>]+value="([^"]+)"', page)}
    for name, options in re.findall(r'<select name="(ddl\w+)"[^>]*>(.*?)</select>', page, re.S):
        selection = re.search(r'<option selected="selected" value="([^"]+)"', options)
        if selection:
            form[name] = selection[1]
    form.update(__EVENTTARGET="lbnTSV", __EVENTARGUMENT="")
    quoted = request(SDR, form).decode("utf-8-sig")
    if "as provided to the IMF by the Bank of England" not in quoted:
        raise ValueError("Export no longer identifies the primary source, reverify metadata.")
    days = pd.read_csv(io.BytesIO(request(DAYS)), encoding="utf-8-sig").dropna()
    calendar = set(pd.to_datetime(days["DATE"], format="%d %b %Y").dt.date)
    records = []
    for line in csv.reader(io.StringIO(quoted), delimiter="\t"):
        if len(line) < 5 or line[1] not in SYMBOLS:
            continue
        date = datetime.strptime(line[0], "%d-%b-%Y").date()
        if date not in calendar:
            continue
        exchange, amount, dollars = float(line[3]), float(line[2]), float(line[4])
        implied = amount / exchange if line[1] in {"Chinese yuan", "Japanese yen"} else amount * exchange
        if abs(implied - dollars) > 1.2e-6:
            raise ValueError(f"Basket USD-equivalent/quote-unit crosscheck failed: {date} {line[1]}")
        records.append((date, SYMBOLS[line[1]], exchange))
    panel = pd.DataFrame(records, columns=["date","series","exchange"]).pivot(index="date", columns="series", values="exchange")
    panel = panel.dropna().sort_index().loc[:datetime(2026,12,1).date()]
    panel.to_csv(ROOT / "data/cnh_sdr.csv", float_format="%.10g")


def write(df: pd.DataFrame, name: str) -> None:
    df.to_csv(ROOT / name, index=False, float_format="%.10g")


def run() -> None:
    asof = pd.Timestamp(json.loads((ROOT/"audit_config.json").read_text())["asof"])
    sdr = pd.read_csv(ROOT/"data/cnh_sdr.csv", index_col="date", parse_dates=True).loc[:asof]
    regular = pd.read_csv(ROOT/"data/prices.csv", index_col="date", parse_dates=True).loc[:asof]
    catalog = pd.read_csv(ROOT/"data_map.csv").set_index("id")
    same_clock = sorted(set(SYMBOLS.values()) - {"USDCNH"})
    named = regular.copy()
    for symbol in ["USDCNH", *same_clock]:
        named[symbol] = sdr[symbol]
    old = legacy_panel(named)
    fund = "unavailable offshore CNH funding; all rows have spot-referenced strikes"
    output = []
    for years in [5, 10]:
        start = asof - pd.DateOffset(years=years)
        window = old.loc[start:]
        native = window.USDCNH.dropna()
        target = hit_rate(native, T, "above", 1.5)
        for cand in sorted(set(regular) - {"USDCNH", "DXY", "VIX"}):
            pr = window[["USDCNH",cand]].dropna()
            if len(pr) < T + 50:
                continue
            rate = catalog.at[cand, "asset_class"] == "rates"
            side = best_direction(pr[cand], T, rate)
            cal = calibrate_move(pr[cand], T, side, target, rate)
            leg = Leg("USDCNH","above",1.5)
            w = pair_windows(pr.USDCNH,pr[cand],T,leg,Leg(cand,side,cal.move,rate))
            if w.a.sum() < 10:
                continue
            a, c = w.a.to_numpy(float), w.c.to_numpy(float)
            bs = Blocks.draw(len(a), T, 500, rng_for(SEED, "CNH supplementary", years, cand, "old"))
            legacy = block_inference(a,c,T,bs)
            recent = w.index >= asof - pd.DateOffset(years=1)
            shift = rng_for(SEED, "CNH supplementary", years, "shared placebo").random(500)
            nul, _, _, _ = shift_statistics(a,c,recent,T,shift)
            p95, flag = placebo_pass(legacy["hr"] - legacy["ind_hr"], nul)
            info = dict(anchor="USDCNH", tenor=T, anchor_strike_pct=1.5, years=years, candidate=cand,
                        common_fix=cand in same_clock, from_date=pr.index[0].date(), last_close=pr.index[-1].date(),
                        anchor_native_hr=target, old_direction=side, old_move=cal.move,
                        old_hr=legacy["hr"], old_joint_hr=legacy["joint_hr"], old_anchor_hits=legacy["anchor_hits"],
                        old_n=legacy["n_windows"], old_n_eff=legacy["n_eff"], old_lo=legacy["block_lo"],
                        old_hi=legacy["block_hi"], old_p=legacy["block_p"], old_placebo95=p95,
                        old_placebo=flag, forward_status=fund)
            live = named[["USDCNH",cand]].dropna()
            dt, mat = live.index[:-T], live.index[T:]
            forecast = walk_forward(terminal_moves(live.USDCNH,T),terminal_moves(live[cand],T,rate),
                                    dt.to_numpy(),mat.to_numpy(),start.to_datetime64(), T,years,1,1.5,rate)
            keep = np.isfinite(forecast["anchor"])
            wa,wc=forecast["anchor"][keep],forecast["candidate"][keep]
            if len(wa) >= 2*T and wa.sum() >= 10:
                blocks=Blocks.draw(len(wa),T,500,rng_for(SEED,"CNH supplementary",years,cand,"walk"))
                fixed=block_inference(wa,wc,T,blocks)
                pl,_,_,_=shift_statistics(wa,wc,dt[keep]>=asof-pd.DateOffset(years=1),T,shift)
                wp95,wflag=placebo_pass(fixed["hr"]-fixed["ind_hr"],pl)
                info.update(walk_spot_hr=fixed["hr"],walk_spot_joint_hr=fixed["joint_hr"],
                            walk_spot_n=fixed["n_windows"],walk_spot_anchor_hits=fixed["anchor_hits"],
                            walk_spot_n_eff=fixed["n_eff"],walk_spot_lo=fixed["block_lo"],
                            walk_spot_hi=fixed["block_hi"],walk_spot_p=fixed["block_p"],
                            walk_spot_placebo95=wp95,walk_spot_placebo=wflag,
                            first_scored=dt[keep][0].date(),last_scored_maturity=mat[keep][-1].date())
            output.append(info)
    df=pd.DataFrame(output)
    for stem in ["old","walk_spot"]:
        df[stem+"_q"]=bh(df[stem+"_p"])
        df[stem+"_rank"]=df.groupby("years")[stem+"_hr"].rank(method="min",ascending=False)
    write(df,"cnh_supplement.csv")
    notes = pd.DataFrame([dict(
        provider="Bank of England",distributor="IMF, as mandated by BoE; SDR valuation basket, not the representative CNY series",
        contract="Offshore USD/CNH; amounts per USD, verified by dividing the official SDR currency amount by spot and reconciling USD equivalent on every retained row",
        primary_method="London noon. Retain dates with an independent BoE London-day observation; exceptional NY Fed/ECB backup supplier is not tagged per date",
        method_url=BOE_NOTICE,publication_url=SDR,backup_rule_url=RULE,uk_day_filter_url=DAYS,
        supported_pairs="EURUSD GBPUSD USDJPY same SDR basket; other candidates matched by daily date only",
        asof=asof.date(),first=sdr.index[0].date(),last=sdr.index[-1].date(),observed_dates=len(sdr),
        distinct_oct_3_7_2016=sdr.loc["2016-10-03":"2016-10-07","USDCNH"].nunique(),
        cells=len(df),same_clock_cells=int(df.common_fix.sum()),
        status="Supplemental spot evidence only. Offshore rate differential unavailable for forward strike.")])
    write(notes,"cnh_source.csv")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--refresh",action="store_true",help="redownload source basket and UK-day calendar before analysis")
    args = p.parse_args()
    if args.refresh:
        refresh()
    run()
