"""Dated cross-checks and current conditions. These do not create forecasts."""
from io import BytesIO
import json
import re
import tarfile

import pandas as pd

from krin import _mirror, ROOT, COLS, ASOF, _fetch, KCS, CACHE, _calendars
from krin_india import _issues
from krin_korea import _prices

GRID = ("Deducinnamoroll/Grid-Sentinel", "1358db34b524ee0349b96cb688813c32584f4d7f",
        "Dataset/study1_daily.csv", "grid.csv",
        "c8fc0bf589e22a37249d0d7c6791f48505322f9cd4062541ab657f92520052ea")
RAIL = ("jyotishman888/PIB-Direct", "e1cbf3107a7b3fd801184a10e4ad455470b016d8",
        "frontend/public/data/index.json", "pib.json",
        "09cb652a16240196036009c497b8e3567300d0cd374bd1af189a85027ff8394d")
KAMIS = ("baebong3/fruitbasket", "1bc9eb46288a325ce1b4e78e083111c92d9cc65d",
         "data/prices.csv", "fruit.csv",
         "1b4396be06ff088dd5257e89fedc2dbf2ab6f94507c6c1ba226b5693146b77d1")


DRAM = ("joyglobal-ux/semiconductor-cycle", "952ef973aace0dfb1fab84d19fda92caea419420",
        "data.json", "semi.json",
        "62b8a63e53880e5eb215e2049ed068bb803c4723137a8015a886d6f8553f164a")
FUEL = ("seoljaeyeon/oil", "e199148e98b80a28be1f505ceca1e735deeff754",
        "data/prices.json", "fuel.json",
        "4227e6f37cedbe7b23e397f3a38ed7a552f756cdcf3c3bf0d9e1d4e58a7c239b")


VINTAGES = (
    "https://sdmx.oecd.org/public/rest/data/"
    "OECD.SDD.STES,DSD_STES_REVISIONS@DF_STES_REVISIONS,4.0/"
    "KOR.M.CP.IX._Z.?startPeriod=2014-01&endPeriod=2026-11&format=csvfile"
)


def _cpi_audit():
    """Verify historical reported CPI against the first OECD edition that includes each month."""
    v = pd.read_csv(BytesIO(_fetch("kr_cpi_all_vintages.csv", VINTAGES)))
    v = v[v.EDITION <= 202612]
    assert v.BASE_PER.eq(2015).all()
    levels = v.pivot(index="TIME_PERIOD", columns="EDITION", values="OBS_VALUE")
    assert list(levels.index) == list(pd.period_range("2014-01", "2026-11", freq="M").astype(str))
    assert (levels.loc["2025-12", 202601:] == 123.94).all()
    assert (levels.loc["2025-11", 202601:] == 123.55).all()
    old = _calendars()
    keep = old.series.isin(["kr_cpi", "kr_mom"]) & old.actual.notna()
    data = old[keep].pivot(index="period", columns="series", values="actual")
    current, _ = _prices(_mirror)
    for (name, period), (_, value, _, _) in current.items():
        if name in data.columns:
            data.loc[period, name] = value
    rows = []
    for month in levels.index[12:]:
        p = pd.Period(month, "M")
        vintage = levels.loc[month].first_valid_index()
        series = levels[vintage]
        row = {"period": month, "earliest_oecd_edition": vintage,
               "level": series[month], "prior_month": series[str(p - 1)],
               "prior_year": series[str(p - 12)]}
        for name, lag, suffix in (("kr_mom", 1, "mom"), ("kr_cpi", 12, "yoy")):
            ratio = 100 * (series[month] / series[str(p - lag)] - 1)
            reported = data[name].get(month, float("nan"))
            row["oecd_" + suffix] = ratio
            row["calendar_" + suffix] = reported
            row["rounded_gap_" + suffix + "_pp"] = round(ratio, 1) - reported
            # The OECD vintage panel rounds both levels to two decimal places.
            x, y = series[month], series[str(p - lag)]
            low = 100 * ((x - .005) / (y + .005) - 1)
            high = 100 * ((x + .005) / (y - .005) - 1)
            row["compatible_" + suffix] = (
                low <= reported + .05 and high >= reported - .05 if pd.notna(reported) else None)
        rows.append(row)
    pd.DataFrame(rows).to_csv(ROOT / "tables" / "krin_cpi_vintages.csv",
                              index=False, float_format="%.6f")


def _dram():
    record = next(x for x in json.loads(_mirror(*DRAM))["indicators"] if x["id"] == "dram_price")
    assert record["unit"] == "MoM" and record["asOf"] == "2026-11"
    return [["kr_dram_mom", pd.Timestamp("2026-12-26T02:06:25Z"), i["t"], i["v"], float("nan"),
             "Bank of Korea ECOS 402Y016/30911201AA • DRAM export price index"]
            for i in record["history"] if i["t"] in ["2026-10", "2026-11"]]


def _fuel():
    record = json.loads(_mirror(*FUEL))["history"]
    # The common November history begins on day 17. Require all eight paired days.
    prices = {r["date"]: r["avg"]["전국"] for r in record}
    output = []
    for key, label in (("B027", "gasoline"), ("D047", "diesel")):
        costs = [sum(prices[f"2026-{m}-{d}"][key] for d in range(17, 25)) for m in (11, 12)]
        output.append(["kr_" + label, pd.Timestamp("2026-12-25T16:41:51Z"), "2026-12",
                       100 * (costs[1] / costs[0] - 1), 8, "KNOC Opinet " + key + " • national pump prices • days 17–24"])
    return output


def _power():
    """National energy served. Retain only complete months and complete prior-year months."""
    raw = pd.read_csv(BytesIO(_mirror(*GRID)), parse_dates=["date"],
                      usecols=["date", "energy_met_total_mu"])
    assert raw.date.is_unique
    group = raw.groupby(raw.date.dt.to_period("M")).energy_met_total_mu
    months = group.agg(["count", "sum", "min"])
    keep = (months["count"] == months.index.days_in_month) & (months["min"] > 0)
    total = months.loc[keep, "sum"]
    rows = []
    for p in total.index:
        if p - 12 not in total.index or p > pd.Period("2026-11", "M"):
            continue
        # Daily PSP covers the day before publication. Wait through the next full local day.
        date = (p.end_time.normalize() + pd.Timedelta(days=2)).tz_localize("Asia/Kolkata")
        change = 100 * (total[p] / total[p - 12] - 1)
        rows.append(["in_power", date.tz_convert("UTC"), str(p), change, float("nan"),
                     "Grid India • NLDC daily PSP • national energy met YoY"])
    return rows


def _core_power():
    # OEA Annexure I. Reconstruct contributions using the published rounded levels.
    pib = _issues(_fetch, CACHE / "pib74.json")
    doc = pib["2352445"]
    table = " ".join(doc["body"].split()).split("Annexure-II")[0]
    assert "Steel Cement Electricity Iron Ore Overall Index Weight" in table

    def levels(key):
        return tuple(map(float, table.split(key + " ")[1].split()[:10]))

    weight = levels("Weight")[7] / 100
    prev, now = levels("Nov-25"), levels("Nov-26 (P)")
    contribution = 100 * weight * (now[7] - prev[7]) / prev[-1]
    ex_power = 100 * ((now[-1] - weight * now[7]) / (prev[-1] - weight * prev[7]) - 1)
    assert "Electricity & Gas Supply 10.865" in " ".join(pib["2343772"]["body"].split())
    stamp = pd.Timestamp("2026-12-21T11:30:00Z")
    return [["in_power_contribution_pp", stamp, "2026-11", contribution, float("nan"),
             "OEA • PIB 2352445 • electricity contribution to core growth"],
            ["in_core_ex_power", stamp, "2026-11", ex_power, float("nan"),
             "OEA • PIB 2352445 • core excluding electricity YoY"]]


def _freight():
    entries = json.loads(_mirror(*RAIL))
    item = next(x for x in entries if x["prid"] == 2345945)
    assert item["ministry"]["name"] == "Ministry of Railways"
    matched = re.fullmatch(r"Indian Railways Records (\d+\.\d+) MT Freight Loading in November 2026, "
                           r"Up (\d+\.\d+)% Over November 2025", item["title"])
    if matched is None:
        raise ValueError("Unexpected PIB release title")
    date = pd.Timestamp(item["release_datetime"], tz="Asia/Kolkata").tz_convert("UTC")
    return [["in_rail", date, "2026-11", float(matched[2]), float("nan"),
             "PIB 2345945 • Ministry of Railways • freight tons YoY"]]


def _farm():
    """Median percentage change in like-for-like Korean produce retail quotes."""
    f = pd.read_csv(BytesIO(_mirror(*KAMIS)), parse_dates=["date"])
    f = f.loc[(f.cls_code == 1) & (f.date.dt.day <= 24) & (f.price > 0)]
    keys = ["cat_code", "item_code", "kind_code", "rank_code", "unit"]
    assert not f.duplicated(keys + ["date"]).any()
    grouped = f.groupby(keys + [f.date.dt.strftime("%Y-%m")]).price.agg(["mean", "count"])
    prices = grouped.loc[grouped["count"] >= 5, "mean"].unstack()
    rows = []
    for base, horizon in [("2026-11", "mom"), ("2025-12", "yoy")]:
        changes = 100 * (prices["2026-12"] / prices[base] - 1).dropna()
        # Delay availability to the commit that preserves all daily observations.
        rows.append(["kr_farm_" + horizon, pd.Timestamp("2026-12-25T16:25:02Z"), "2026-12",
                     changes.median(), len(changes), "KAMIS • retail vegetables and fruit • days 1–24"])
    return rows


def _chips():
    rows = []
    with tarfile.open(fileobj=BytesIO(_fetch("kcs.tar.gz", KCS)), mode="r:gz") as f:
        for file in f:
            if "/data/korea/releases/" not in file.name or not file.name.endswith(".json"):
                continue
            rec = json.load(f.extractfile(file))
            if rec["period"] != "2026-12" or rec["span"] not in ("1-10", "1-20"):
                continue
            world = rec["totals"]["exports"]
            chip = next(x for x in rec["items"]["exports"] if x["name"] == "반도체")
            chip_base = chip["value"] / (1 + chip["yoy"] / 100)
            growth = chip["value"] - chip_base
            values = {
                "chip_yoy": chip["yoy"],
                "chip_growth_share_pct": 100 * growth / (world["cur"] - world["py_cur"]),
                "chip_contribution_pp": 100 * growth / world["py_cur"],
                "ex_chip_yoy": 100 * ((world["cur"] - chip["value"]) / (world["py_cur"] - chip_base) - 1),
            }
            clock = (pd.Timestamp(rec["published"], tz="Asia/Seoul")
                     + pd.Timedelta(days=1)).tz_convert("UTC")
            for k, v in values.items():
                rows.append([f"kr_{rec['span'][-2:]}d_{k}", clock, "2026-12", v, float("nan"),
                             "KCS " + rec["id"] + " • USD customs values"])
    return rows


def build_context():
    rows = _power() + _core_power() + _freight() + _farm() + _chips() + _dram() + _fuel()
    output = pd.DataFrame(rows, columns=[*COLS[:4], "matched_quotes", "source"])
    assert output.time_utc.max() <= ASOF
    output = output.sort_values(["time_utc", "series"])
    (ROOT / "tables").mkdir(exist_ok=True)
    output.to_csv(ROOT / "tables" / "krin_context.csv", index=False, float_format="%.6f")
    _cpi_audit()
    return output


if __name__ == "__main__":
    build_context()
