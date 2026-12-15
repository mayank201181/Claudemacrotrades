"""Supplemental public exchange benchmarks and explicitly identified fund prices."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path

import numpy as np
import pandas as pd

from cash_source import close_frame, endpoint, market_sources, quote, request, source_ledger, urlencode, yahoo
from extended_cash import Market, VENUES, expected_day
from technicals import feeds


# The fund identity is the output key. Never splice a fund into its benchmark.
MARKETS = """
ETF510300 510300.SS CN CNY ETF CSI300 Huatai-PineBridge CSI 300 ETF
ETF3033 3033.HK HK HKD ETF HSTECH CSOP Hang Seng TECH Index ETF
KODEX200 069500.KS KR KRW ETF KOSPI200 Samsung KODEX 200 ETF
TDEX TDEX.BK TH THB ETF SET50 ThaiDEX SET50 ETF
AETF AETF.PS PH PHP ETF PSEI ATR FAMI Philippine Equity ETF
ETF1306 1306.T JP JPY ETF TOPIXTR NEXT FUNDS TOPIX ETF
ASHR ASHR US USD ETF CSI300 Xtrackers Harvest CSI 300 China A-Shares ETF
THD THD US USD ETF MSCITH iShares MSCI Thailand ETF
EPHE EPHE US USD ETF MSCIPH iShares MSCI Philippines ETF
CHINEXTF 159915.SZ CN CNY ETF CHINEXT E Fund ChiNext ETF
SSE50F 510050.SS CN CNY ETF SSE50 ChinaAMC SSE 50 ETF
EWY EWY US USD ETF MSCIKR iShares MSCI South Korea ETF
EWW EWW US USD ETF MSCIMX iShares MSCI Mexico ETF
EWZ EWZ US USD ETF MSCIBR iShares MSCI Brazil ETF
EWT EWT US USD ETF MSCITW iShares MSCI Taiwan ETF
EWH EWH US USD ETF MSCIHK iShares MSCI Hong Kong ETF
INDA INDA US USD ETF MSCIIN iShares MSCI India ETF
EPOL EPOL US USD ETF MSCIPL iShares MSCI Poland ETF
ECH ECH US USD ETF MSCICL iShares MSCI Chile ETF
KSA KSA US USD ETF MSCISA iShares MSCI Saudi Arabia ETF
ARGT ARGT US USD ETF MSCIAR Global X MSCI Argentina ETF
EIS EIS US USD ETF MSCIIL iShares MSCI Israel ETF
IXE ^IXE US USD sector IXE Energy Select Sector
IXT ^IXT US USD sector IXT Technology Select Sector
IXU ^IXU US USD sector IXU Utilities Select Sector
IXM ^IXM US USD sector IXM Financial Select Sector
IXB ^IXB US USD sector IXB Materials Select Sector
IXI ^IXI US USD sector IXI Industrial Select Sector
IXY ^IXY US USD sector IXY Consumer Discretionary Select Sector
IXR ^IXR US USD sector IXR Consumer Staples Select Sector
IXV ^IXV US USD sector IXV Health Care Select Sector
IXC ^IXC US USD sector IXC Communication Services Select Sector
IXRE ^IXRE US USD sector IXRE Real Estate Select Sector
FMETF FMETF.PS PH PHP ETF PSEI First Metro Philippine Equity ETF
SPTECHTR ^SP500-45TR US USD sector SPTECHTR S&P 500 Information Technology total return
SPENERGYTR ^SP500-10TR US USD sector SPENERGYTR S&P 500 Energy total return
DJUSTC ^DJUSTC US USD sector DJUSTC Dow Jones US Technology
DJUSFN ^DJUSFN US USD sector DJUSFN Dow Jones US Financials
DJUSUT ^DJUSUT US USD sector DJUSUT Dow Jones US Utilities
DJUSEN ^DJUSEN US USD sector DJUSEN Dow Jones US Energy
""".strip()
# Product listing floors documented in issuer/exchange source references.
FLOORS = {"ETF510300":"2012-05-28","ETF3033":"2020-08-28","KODEX200":"2002-10-14",
          "TDEX":"2007-09-06","ETF1306":"2001-07-13",
          "CHINEXTF":"2011-12-09", "SSE50F":"2005-02-23"}
# Vendor classifies some local funds as EQUITY. Admit only these instrument names.
FUND_NAMES = {"ETF510300":"Huatai-PineBridge CSI 300 ETF", "SSE50F":"China 50 ETF",
              "CHINEXTF":"E Fund ChiNext ETF", "TDEX":"ThaiDEX SET50"}
VENUES.setdefault("JP", ("XTKS", "Asia/Tokyo", 16))


@dataclass(frozen=True)
class Instrument:
    asset: str
    symbol: str
    location: str
    currency: str
    kind: str
    benchmark: str
    name: str

    def spec(self):
        return Market(self.asset, self.symbol, self.location, self.kind, self.name)


ITEMS = [Instrument(*row.split(maxsplit=6)) for row in MARKETS.splitlines()]


def daily(m, folder, cutoff, fetch):
    url = yahoo(m.symbol, cutoff) + "&events=splits"
    body, rec = request(folder, m.asset, url, fetch)
    result = json.loads(body)["chart"]["result"]
    if not result or not result[0].get("timestamp"):
        raise ValueError("No daily history")
    result = result[0]
    meta = result["meta"]
    fund = (meta["instrumentType"] == "EQUITY" and m.asset in FUND_NAMES
            and meta.get("longName") == FUND_NAMES[m.asset])
    if (meta["symbol"] != m.symbol or meta["currency"] != m.currency or
            (meta["instrumentType"] != m.spec().product and not fund) or
            meta["dataGranularity"] != "1d"):
        raise ValueError("Ticker, product, currency or frequency mismatch")
    zone = meta["exchangeTimezoneName"]
    idx = pd.to_datetime(result["timestamp"], unit="s", utc=True).tz_convert(zone)
    idx = idx.tz_localize(None).normalize()
    x = pd.DataFrame({k: result["indicators"]["quote"][0][k] for k in feeds.OHLC}, index=idx)
    if feeds.forming_day(meta, zone, int(pd.Timestamp(rec["fetched"]).timestamp())) == idx[-1]:
        x = x.iloc[:-1]
    x = x.loc[~x.index.duplicated(keep="last")].sort_index()
    if x.close.count() < 250:
        raise ValueError("Less than 250 daily observations")
    return x, meta, result.get("events", {}).get("splits", {})


TOPIX_HISTORY = ("https://raw.githubusercontent.com/kohta-MGU/2026_DataVisualization/"
                 "7215388021cf5863ff69bac551d10f34df8877f1/Lecture06/topix.csv")


def topix_history(x, folder, fetch, log):
    """Check an older unit break against the cash benchmark, never substitute its prices."""
    from io import BytesIO
    edge = pd.Timestamp("2015-01-05")
    if edge not in x.index or x.index[0] >= edge or x.close.pct_change().at[edge] > -.75:
        return False
    body, _ = request(folder, "TOPIX_history", TOPIX_HISTORY, fetch)
    reference = pd.read_csv(BytesIO(body), index_col=0, parse_dates=True).Close
    ratio = (x.close / reference).dropna()
    before, after = ratio[ratio.index < edge], ratio[ratio.index >= edge]
    if (min(len(before), len(after)) < 250 or
            not np.isclose(before.tail(60).median() / after.head(60).median(), 10, rtol=.02) or
            not np.isclose(before.iloc[-1] / after.iloc[0], 10, rtol=.02)):
        raise ValueError("Failed TOPIX benchmark scale check")
    x.loc[x.index < edge, feeds.OHLC] /= 10
    log.append(dict(asset="ETF1306", date=edge.date(), action="normalize earlier prices",
                    reason="Missing ten-for-one adjustment verified against cash benchmark"))
    return True


def repair_topix(x, events, folder, fetch, log):
    """Correct two pre-effective split-adjusted rows only on exact evidence.

    See https://nextfunds.jp/news/2026/pd_260330a.html for record and
    effective dates. The daily feed applies an extra split on the ex-date
    and record date. Confirm the price scale against a separate resolution.
    """
    begin, effective = pd.Timestamp("2026-03-30"), pd.Timestamp("2026-04-01")
    if begin not in x.index or effective not in x.index:
        return False
    i = x.index.get_loc(begin)
    middle = x.index[(x.index >= begin) & (x.index < effective)]
    old, new = x.close.iat[i-1], x.at[effective, "close"]
    if x.at[begin, "close"] / old > .5:
        return False
    if len(middle) != 2:
        raise ValueError("Unverified split interval")
    candidates = [ev for ev in events.values() if pd.Timestamp(ev["date"], unit="s", tz="UTC")
                  .tz_convert("Asia/Tokyo").tz_localize(None).normalize() == begin]
    if len(candidates) != 1:
        raise ValueError("Missing announced split")
    factor = candidates[0]["numerator"] / candidates[0]["denominator"]
    corrected = x.loc[middle, feeds.OHLC] * factor
    if factor != 10 or not np.allclose(corrected.close, [old, new], rtol=.075):
        raise ValueError("Unverified adjacent prices")
    url = (market_sources.YAHOO + quote("1306.T", safe="") + "?" +
           urlencode(dict(interval="60m", range="1y")))
    body, _ = request(folder, "TOPIX_check", url, fetch)
    chart = json.loads(body)["chart"]["result"][0]
    if chart["meta"]["symbol"] != "1306.T":
        raise ValueError("Incorrect cross-check ticker")
    idx = pd.to_datetime(chart["timestamp"], unit="s", utc=True).tz_convert("Asia/Tokyo")
    hourly = pd.DataFrame(chart["indicators"]["quote"][0], index=idx.tz_localize(None))
    for day, row in corrected.iterrows():
        check = hourly.loc[hourly.index.normalize() == day]
        if len(check):
            if not np.isclose(row.open, check.open.iloc[0], rtol=.012):
                raise ValueError("Split disagrees with hourly observation")
        elif hourly.index.min() <= day:
            raise ValueError("Split date missing inside hourly range")
        log.append(dict(asset="ETF1306", date=day.date(), action="undo extra split",
                        reason="Issuer dates and adjacent price scale"))
    x.loc[middle, feeds.OHLC] = corrected
    return True


def check_splits(m, x, events, zone):
    count = 0
    for ev in events.values():
        day = pd.Timestamp(ev["date"], unit="s", tz="UTC").tz_convert(zone).tz_localize(None).normalize()
        if day <= x.index[0] or day > x.index[-1]:
            continue
        k = x.index.searchsorted(day)
        jump = x.close.iat[k] / x.close.iat[k-1]
        factor = float(ev["numerator"]) / float(ev["denominator"])
        if factor <= 0 or jump <= 0:
            raise ValueError("Invalid split ratio")
        if abs(np.log(jump)) > .20 and abs(np.log(jump * factor)) < .08:
            raise ValueError("Unadjusted split discontinuity")
        count += 1
    if x.close.pct_change().abs().max() > .40:
        raise ValueError("Review price scale before using this instrument")
    return count


def one(m, folder, cutoff, fetch, log):
    last, zone, hour = expected_day(m.spec(), cutoff)
    x, meta, events = daily(m, folder, cutoff, fetch)
    x = x.loc[FLOORS.get(m.asset):last].copy()
    details = []
    if last not in x.index or pd.isna(x.at[last, "close"]):
        try:
            value, how = endpoint(folder, m.asset, m.symbol, meta["instrumentType"], last, fetch)
            x.loc[last, feeds.OHLC] = [np.nan, np.nan, np.nan, value]
            details.append("Close from verified 1m/5m " + how + ".")
        except (IndexError, KeyError, ValueError, TypeError):
            details.append("Unverified terminal day excluded.")
    x = close_frame(x, m.asset, log)
    breaks = x.index[x.index.to_series().diff().dt.days.gt(45)]
    if len(breaks):
        x = x.loc[breaks[-1]:].copy()
        details.append("Excluded disconnected observations before a gap exceeding 45 days.")
    if len(x) < 250:
        raise ValueError("Less than 250 usable observations")
    if m.asset == "ETF1306" and topix_history(x, folder, fetch, log):
        details.append("Pre-2015 scale adjusted by ten after comparison with cash TOPIX.")
    if m.asset == "ETF1306" and repair_topix(x, events, folder, fetch, log):
        details.append("Removed a second 10-for-1 split applied to two dates.")
    x["available_utc"] = (x.index + pd.Timedelta(hours=hour)).tz_localize(zone).tz_convert("UTC")
    x = x[x.available_utc <= cutoff].copy()
    split_count = check_splits(m, x, events, zone)
    if m.kind == "ETF":
        details.append(f"{m.currency} ETF price tracking {m.benchmark}. No dividend reinvestment. "
                       f"Vendor splits screened {split_count}.")
    if m.asset in ("THD","EPHE","EWY","ARGT","KSA","ECH","EIS","EPOL"):
        details.append("MSCI country exposure. Composition and currency differ from home benchmark.")
    if m.asset == "TDEX":
        details.append("SET50 is narrower than SET.")
    if m.asset == "ETF1306":
        details.append("Fund tracks a total return index. Fund distributions are not reinvested.")
    x["available_utc"] = x.available_utc.dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    x["cut_utc"] = x.available_utc
    assert x.index.is_unique and x.index.is_monotonic_increasing and x.close.gt(0).all()
    return x, dict(status="fresh" if x.index[-1] == last else "stale", detail=" ".join(details),
                   first=x.index[0].date(), last=x.index[-1].date(), n=len(x),
                   expected=last.date(), last_available_utc=x.available_utc.iloc[-1],
                   vendor_name=meta.get("shortName", ""), split_count=split_count, bar_type="close")


def build(raw: Path, target: Path, cutoff: pd.Timestamp, fetch: bool):
    raw, target = Path(raw), Path(target)
    cutoff = pd.Timestamp(cutoff).tz_convert("UTC")
    folder = raw / cutoff.strftime("%Y%m%dT%H%M%SZ")
    (target / "bars").mkdir(parents=True, exist_ok=True)
    rows, log = [], []
    for m in ITEMS:
        row = dict(asset=m.asset, name=m.name, asset_class="Equities", kind=m.kind,
                   unit="price" if m.kind=="ETF" else "index", source="Yahoo Finance " + m.symbol,
                   ticker=m.symbol, currency=m.currency, benchmark=m.benchmark)
        try:
            frame, info = one(m, folder, cutoff, fetch, log)
            frame.to_csv(target / "bars" / f"{m.asset}.csv", float_format="%.17g")
            row.update(info)
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            row.update(status="unavailable", n=0, detail=str(exc)[:110], bar_type="unavailable")
        rows.append(row)
        if fetch:
            print(m.asset, row["status"], row["n"], row.get("vendor_name",row["detail"]), flush=True)
    cov = pd.DataFrame(rows)
    assert cov.asset.is_unique
    cov.to_csv(target / "coverage_supplement.csv", index=False)
    pd.DataFrame(log, columns=["asset","date","action","reason"]).to_csv(
        target / "cleaning_supplement.csv", index=False)
    source_ledger(raw, folder, set(cov.asset) | {"TOPIX_check", "TOPIX_history"}).to_csv(target / "sources_supplement.csv", index=False)
    return cov


def verify(target, cutoff, twin=None, wide=None, notes=None):
    cov = pd.read_csv(target / "coverage_supplement.csv").set_index("asset")
    usable = cov[cov.n > 0]
    assert set(cov.index) == {market.asset for market in ITEMS}
    detail = []
    for asset, row in usable.iterrows():
        key = Path("bars") / (asset + ".csv")
        x = pd.read_csv(target / key, index_col="date", parse_dates=True,
                        float_precision="round_trip")
        assert len(x) == row.n and x.close.gt(0).all() and np.isfinite(x.close).all()
        assert x.index.is_unique and x.index.is_monotonic_increasing
        assert str(x.index[0].date()) == row["first"] and str(x.index[-1].date()) == row["last"]
        assert (pd.to_datetime(x.available_utc, utc=True) <= cutoff).all()
        assert (row["last"] == row.expected) == (row.status == "fresh")
        assert x.index.to_series().diff().dt.days.max() <= 45
        if twin:
            assert (target / key).read_bytes() == (twin / key).read_bytes()
        detail.append(dict(asset=asset, max_gap=x.index.to_series().diff().dt.days.max(),
                           max_daily_move=x.close.pct_change().abs().max()))
    if twin:
        for key in ["coverage_supplement.csv", "cleaning_supplement.csv", "sources_supplement.csv"]:
            assert (target / key).read_bytes() == (twin / key).read_bytes()
    checks = pd.DataFrame(detail)
    checks.to_csv(target / "supplement_diagnostics.csv", index=False)
    check_text = ""
    if wide and "IXB" in usable.index:
        a = pd.read_csv(target / "bars" / "IXB.csv", index_col="date").close
        b = pd.read_csv(wide / "bars" / "XLB.csv", index_col="date").close
        shared = pd.concat([a, b], axis=1).dropna().pct_change().dropna()
        rho = shared.corr().iloc[0, 1]
        assert len(shared) > 250 and rho > .9
        check_text = (f"IXB tracks the Materials Select Sector Index. Its daily changes correlate "
                      f"{rho:.3f} with XLB over {len(shared):,} common intervals.")
    if notes:
        notes.write_text(f"""# Additional exchange and fund histories

The supplementary check retained {len(usable)} of {len(cov)} listings. Of those, {int(usable.status.eq('fresh').sum())} are current. The longest interval between retained quotes is {int(checks.max_gap.max())} calendar days. {check_text}

## What the symbols cover

- ETF510300 is the Shanghai-listed [Huatai-PineBridge CSI 300 ETF](https://www.sse.com.cn/disclosure/fund/announcement/c/new/2026-11-24/510300_20261124_2XJH.pdf). ASHR is a separate US-listed product. ETF3033 is the HKD-listed [CSOP Hang Seng TECH ETF](https://www.csopasset.com/en/products/co-chst). KODEX200 is the [Korean index ETF](https://m.samsungfund.com/sheet/20260511/2ETF01_20260430.pdf). Its earliest fragment is separated from later quotes by more than two years and is excluded.
- TDEX follows [SET50](https://www.one-asset.com/doc_fund/Fund%20Summary%20Prospectus/TDEX_summary_prospectus.pdf), a narrower universe than SET. EPHE gives [MSCI Philippines exposure](https://www.ishares.com/us/products/239675/ishares-msci-philippines-etf) in USD. The [locally listed PSEi fund](https://edge.pse.com.ph/companyInformation/form.do?cmpy_id=649) had no usable history under either identifier. The US country ETFs have their own closing hours, exchange-rate exposure and constituent rules.
- Local listings with an ambiguous vendor classification are admitted only against exact fund names. CHINEXTF and SSE50F refer to the [ChiNext ETF](https://epaper.stcn.com/paper/zqsb/html/2011-12/06/content_325778.htm) and [SSE 50 ETF](https://english.sse.com.cn/access/via/eligible/). No ETF series fills missing cash index dates.
- Each price series uses the vendor split-adjusted close, with cash distributions excluded. Distributions can cause genuine ex-date price gaps. Funds may trade away from net asset value. The separate coverage table gives vendor ticker, currency, kind, named benchmark and any exclusion reason.

## Split controls

The loader checks announced split factors and screens jumps exceeding 40%. The industrial index identifier IXI fails the price-scale screen. Cash benchmarks with missing or short histories are unavailable. At least 250 closes are required after removing disconnected history across gaps longer than 45 days.

ETF1306 is the [NEXT FUNDS TOPIX ETF](https://nextfunds.jp/lineup/1306/). The vendor's pre-2015 segment is on a scale ten times the following history. The correction requires the same factor in both adjacent quotes and neighboring 60-session median ratios against this [cash TOPIX archive]({TOPIX_HISTORY}). The archive is used for validation only. On the [announced 2026 split](https://nextfunds.jp/news/2026/pd_260330a.html), the daily feed also applies an extra adjustment on the two sessions before the effective date. Undo that adjustment only after checking the announced factor, both sides of the interval and the native hourly opening prices where available. The product tracks a total-return index, while the observed fund price excludes reinvestment.

The replay audit in `code/supplement.py` compares all retained bars and source ledgers byte for byte when given an independent build.
""", encoding="utf-8")
    return checks


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("raw", type=Path)
    p.add_argument("target", type=Path)
    p.add_argument("cutoff", type=pd.Timestamp)
    p.add_argument("--fetch", action="store_true")
    p.add_argument("--twin", type=Path)
    p.add_argument("--wide", type=Path)
    p.add_argument("--notes", type=Path)
    args = p.parse_args()
    print(build(args.raw, args.target, args.cutoff, args.fetch).groupby("status").size())
    print("Verified histories", len(verify(args.target, args.cutoff, args.twin, args.wide, args.notes)))
