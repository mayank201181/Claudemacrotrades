"""Rebuild the reference-period official comparators for the C08 A69 links."""
from __future__ import annotations

import json
import re

import numpy as np
import pandas as pd

from alt_sources import BASE, eia_data, oecd_plan
from snapshots import CACHE, END, REFS, ROOT, blob


def url(name):
    return (BASE / (name + ".url")).read_text()


def dbnomics(name):
    obj = json.loads((BASE / name).read_text())
    assert obj["series"]["num_found"] == 1
    raw = obj["series"]["docs"][0]
    x = pd.to_numeric(pd.Series(raw["value"], index=raw["period_start_day"]), errors="coerce")
    assert raw["series_code"] in url(name)
    return x, raw


def official_panel(links):
    required = set(links.official)
    series, notes = {}, {}

    def add(sid, freq, x, source, detail, convert="level", lag=None):
        if sid not in required or sid in series:
            return
        # Pair only the same month / quarter one year earlier. Never jump gaps.
        original = x.copy()
        original.index = pd.to_datetime(original.index).to_period(freq)
        original = original.sort_index().astype(float)
        assert original.index.is_unique, sid
        if convert != "level":
            delta = {"M": 12, "Q": 4}[freq]
            base = original.reindex(original.index - delta).set_axis(original.index)
            if convert == "yoy":
                original = 100 * (original / base.where(base > 0) - 1)
            elif convert == "delta":
                original = original - base
            else:
                raise ValueError(convert)
        values = original.dropna()
        assert np.isfinite(values).all()
        reference = values.index.to_timestamp(how="end").normalize()
        delay = lag or {"M": 90, "Q": 120}[freq]
        f = pd.DataFrame(dict(series=sid, economy=sid.split("_")[0], date=reference, value=values.to_numpy(),
                              available=reference + pd.Timedelta(days=delay), vintage="revised",
                              eligible=0, clock=f"+{delay} calendar days", freq=freq, source=source))
        series[sid] = f[f.available <= END].copy()
        notes[sid] = detail

    for name in ("macro", "china_orders"):
        f = pd.read_csv(CACHE / f"{name}.csv", parse_dates=["date", "available"])
        for sid, rows in f.groupby("series"):
            if sid not in required:
                continue
            series[sid] = rows.copy()
            if sid.startswith("IP_"):
                notes[sid] = "Industrial production YoY per macro panel" + (
                    " (OECD-area proxy)" if sid == "IP_WLD" else "")
            else:
                notes[sid] = "NBS manufacturing PMI diffusion index level"

    for sid, code, description in [
        ("KOR_EXP", "XTEXVA01KRM667S", "OECD goods exports SA, full month"),
        ("KOR_IMP", "XTIMVA01KRM667S", "OECD goods imports SA, full month"),
        ("USA_UNRATE", "UNRATE", "BLS unemployment rate, annual change in points"),
        ("USA_EARN", "CES0500000003", "BLS average hourly earnings, total private"),
        ("USA_VACS", "JTSJOL", "BLS JOLTS openings"),
        ("USA_GASPRICE", "CUSR0000SETB01", "BLS CPI gasoline"),
        ("USA_AIRFARE", "CUSR0000SETG01", "BLS CPI airline fares"),
        ("USA_AIR", "ENPLANE", "BTS passenger enplanements"),
    ]:
        path = (CACHE / "classic" if code in ("XTEXVA01KRM667S", "XTIMVA01KRM667S", "UNRATE") else BASE)
        x = pd.read_csv(path / f"{code}.csv", na_values=["."]).set_index("observation_date")[code]
        add(sid, "M", x, f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={code}", description,
            "delta" if code == "UNRATE" else "yoy", lag=120 if code == "ENPLANE" else 90)
    first = pd.read_csv(CACHE / "classic" / "first.csv", parse_dates=["date", "available"])
    jobs = first.loc[first.series == "PAYEMS"].dropna().copy()
    jobs["date"] = jobs.date + pd.offsets.MonthEnd(0)
    jobs["value"] = 100 * (jobs.value / jobs.base - 1)
    jobs = jobs.drop(columns="base").assign(series="USA_EMP", economy="USA", freq="M", vintage="first",
                                           eligible=1, clock="ALFRED release", source="https://alfred.stlouisfed.org/series?seid=PAYEMS")
    series["USA_EMP"] = jobs
    notes["USA_EMP"] = "Payrolls YoY, prior year in same first vintage"
    for sid, code in [("USA_JET", "MKJUPUS2m"), ("USA_GAS", "MGFUPUS2m")]:
        add(sid, "M", eia_data(code), url(code + ".xls"), "EIA monthly product supplied, kb/d", "yoy")

    # A marine volume proxy calls for goods only. WTO indices avoid a services component.
    for path in sorted(BASE.glob("wto_*VOL.json")):
        x, r = dbnomics(path.name)
        sid = path.stem.removeprefix("wto_")
        assert "volume indices" in r["dataset_name"] and r["provider_code"] == "WTO"
        add(sid, "Q", x, url(path.name), "WTO merchandise volume via DBnomics, NSA", "yoy")
    for sid, name in [("WLD_EXP", "wld_mx.json"), ("WLD_IMP", "wld_mm.json"),
                      ("VNM_EXP", "wto_VNM_EXP.json"), ("HKG_CPI", "hkcpi.json")]:
        x, r = dbnomics(name)
        add(sid, "M", x, url(name), r["provider_code"] + " via DBnomics, " + r["series_name"], "yoy")
    for code, iso in (("hk", "HKG"), ("ph", "PHL"), ("th", "THA")):
        name = f"asia_{code}.csv"
        raw = pd.read_csv(BASE / name)
        exports = raw[(raw.flow == "exports") & (raw.partner == "WLD") & (raw["product"] == "TOTAL")]
        add(f"{iso}_EXP", "M", exports.set_index("date").value, url(name),
            "National merchandise exports via AsiaDecoded, " + exports.series.iat[-1], "yoy")
    for name, sid, sv, freq in [("hkret2.json","HKG_RET","VOL_IDX_RS","M"), ("hkgdp.json","HKG_GDP","CON","Q")]:
        f = pd.DataFrame(json.loads((BASE / name).read_text())["dataSet"])
        if freq == "Q":
            f = f[f.GDP_COMPONENTDesc == "Total"]
        f = f[(f.freq == freq) & (f.sv == sv) & (f.svDesc == "Year-on-year % change")]
        x = pd.Series(pd.to_numeric(f.figure, errors="coerce").values, index=pd.to_datetime(f.period, format="%Y%m"))
        add(sid, freq, x, url(name), f"Hong Kong C&SD {sv} YoY")
    name = "chn_retail.json"
    cn = pd.DataFrame(json.loads((BASE / name).read_text())["result"]["data"])
    add("CHN_RET", "M", cn.set_index("REPORT_DATE").RETAIL_TOTAL_SAME, url(name),
        "Monthly NBS retail YoY via Eastmoney. Missing individual months are omitted.")
    name = "ukemp.json"
    raw = (BASE / name).read_text()
    # ONS publishes trailing triples indexed by their middle month. Attribute
    # to the last month in each observation. For a direct response use JSON.
    if raw.lstrip().startswith("{"):
        uk = pd.DataFrame(json.loads(raw)["months"])
    else:
        rows = re.findall(r"(?m)^months\[(\d+)\]\.date: (\d{4} [A-Z]{3})\nmonths\[\1\]\.value: (\d+)", raw)
        uk = pd.DataFrame(rows, columns=["id", "date", "value"])
    dates = pd.to_datetime(uk.date, format="%Y %b") + pd.offsets.MonthBegin(1)
    add("GBR_EMP", "M", pd.Series(uk.value.to_numpy(), index=dates), url(name),
        "ONS MGRZ three-month employment SA. Label uses last month in each triple.", "yoy")

    for iso, country, selectors in [
        ("TWN", "taiwan", ["EXP","RET","GDP"]), ("SGP","singapore",["EXP"]),
        ("MYS","malaysia",["EXP","RET","GDP"]), ("THA","thailand",["GDP"]),
        ("PHL","philippines",["GDP"]),
    ]:
        key = "hist/" + country + ".json"
        obj = json.loads(blob("countries-data", key))
        ref = json.loads(REFS.read_text())["countries-data"]
        source = f"https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/{ref}/{key}"
        for label in selectors:
            k = {"EXP":"exports", "RET":"retail_sales", "GDP":"real_gdp_yoy"}[label]
            v = obj[k]
            x = pd.Series(dict(v["p"]), dtype=float)
            assert len(x) > 30 and ("%" in v["u"] or "percent" in v["u"])
            add(iso + "_" + label, "Q" if label == "GDP" else "M", x, source, f"Countries {k}, {v['u']}")

    measures = {"UNEMP": ("UNE","delta"), "EMP": ("EMP","yoy"), "TOVM": ("RET","level"),
                "CP": ("CPI","level"), "EX": ("EXP","level"), "IM": ("IMP","level"),
                "P6_Q": ("EXVOL","level"), "P7_Q": ("IMVOL","level"), "B1GQ_Q": ("GDP","level")}
    for name in [*oecd_plan(), "world_gdp.csv"]:
        df = pd.read_csv(BASE / name)
        for (area, measure, freq), f in df.groupby(["REF_AREA","MEASURE","FREQ"]):
            if area == "OECD":
                continue
            key, transform = measures[measure]
            label = ("WLD" if area == "G20" else area) + "_" + key
            if label not in required or label in series:
                continue
            x = f.OBS_VALUE.set_axis(pd.PeriodIndex(f.TIME_PERIOD, freq=freq).to_timestamp())
            memo = "OECD KEI " + measure
            if measure in ("P6_Q", "P7_Q"):
                memo += " goods and services volume proxy"
            if area == "G20":
                memo += " G20 world proxy"
            add(label, freq, x, url(name), memo, transform)

    missing = sorted(required - set(series))
    print("Missing", missing)
    panel = pd.concat(series.values(), ignore_index=True).sort_values(["series","date"])
    cols = ["series","economy","date","available","value","freq","vintage","eligible","source","clock"]
    panel = panel[cols]
    assert panel.date.le(panel.available).all() and panel.available.le(END).all()
    assert not panel.duplicated(["series", "date"]).any()
    meta = []
    for sid, x in panel.groupby("series"):
        assert x.freq.nunique() == 1
        meta.append(dict(official=sid, official_freq=x.freq.iat[0], official_transform="level",
                         official_source=x.source.iat[-1], official_notes=notes[sid],
                         official_first=x.date.min().date(), official_last=x.date.max().date(), official_n=len(x)))
    return panel, links.merge(pd.DataFrame(meta), how="left", on="official", validate="m:1")


if __name__ == "__main__":
    matches = pd.read_csv(BASE / "alt_map.csv", keep_default_na=False)
    panel, labels = official_panel(matches)
    print(panel.shape, panel.series.nunique())
    print("Different frequencies",
          labels[labels.a69_freq != labels.official_freq][["official", "a69_freq", "official_freq"]].drop_duplicates())
    panel.to_csv(CACHE / "official.csv", index=False)
    labels.to_csv(ROOT / "alt_map.csv", index=False)
