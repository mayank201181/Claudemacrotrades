"""Source checks and unscored evidence. This script does not modify the feature panel.

Run after asia_data.py. --check-all also verifies every optional receipt,
including mutable PIHPS Parquet files. If an upstream file changed, the
digest check fails and the checked-in extracts remain untouched.
"""
from __future__ import annotations

import argparse
import json
import re
from urllib.parse import urlparse

import numpy as np
import pandas as pd

from asia_data import ASOF, I, T, SOURCE, archive, price_summary, prices, save, utc


def receipts(check_all=False):
    assert SOURCE.index.is_unique
    for name, receipt in SOURCE.iterrows():
        stamp = pd.Timestamp(receipt.dated)
        if stamp.tzinfo is None:
            stamp = stamp.tz_localize("UTC")
        assert stamp <= ASOF
        assert re.fullmatch("[0-9a-f]{64}", receipt.sha256)
        url = urlparse(receipt.url)
        assert url.scheme == "https" and url.hostname in {
            "www.rba.gov.au", "raw.githubusercontent.com", "github.com"}
        if url.hostname == "raw.githubusercontent.com":
            assert re.fullmatch("[0-9a-f]{40}", url.path.split("/")[3])
            assert utc(receipt.pinned_commit_utc) <= ASOF
        if check_all:
            archive(name)

    panel = pd.read_csv(I / "asia_features.csv")
    assert not panel.duplicated(["series", "period"]).any()
    assert pd.to_datetime(panel.time_utc, utc=True).le(ASOF).all()
    foods = pd.read_csv(T / "asia_food.csv")
    rice = foods[(foods.country == "kr") & (foods.group == "rice")]
    assert list(rice.period) == list(pd.period_range("2007-01", "2026-09", freq="M").astype(str))
    caps = pd.read_csv(I / "asia_kr_caps.csv")
    assert list(caps.number) == list(range(3, 15))
    for fuel in ["gasoline_krw_l", "diesel_krw_l"]:
        assert np.array_equal(np.sign(caps[fuel].diff().iloc[1:]), caps.decision.iloc[1:])
    assert "8차" in archive("kr55_1.txt").read_text()
    assert "1934" in archive("caps0619.json").read_text().replace(",", "")


def report_clocks():
    """Distinguish a report's own dateline from independent archival timing."""
    events = pd.read_csv(I / "events.csv").set_index(["release", "period"])
    panel = pd.read_csv(I / "asia_features.csv").set_index(["series", "period"])
    out = []

    def check(series, period, files):
        reported = utc(panel.at[(series, period), "time_utc"])
        archive_time = max(utc(SOURCE.at[f, "pinned_commit_utc"]) for f in files)
        target = utc(events.at[(series[:2], period), "time_utc"])
        out.append([series, period, "+".join(files), reported, archive_time, target,
                    int(reported < target), int(archive_time < min(ASOF, target))])

    for r in pd.read_csv(I / "asia_bsp.csv").itertuples():
        check("ph_mid", r.period, [r.source.split()[0]])
    for code in ["cn_orders_first", "cn_epmi", "jp_sched_first"]:
        for p, rec in panel.loc[code].iterrows():
            check(code, p, [rec.source.split()[-1]])
    check("jp_keidanren", "2021-11", ["nikkei_2021-12-22-17-20-03.csv"])
    check("jp_keidanren", "2026-11", ["jp6_1.txt"])
    for p, g in pd.read_csv(I / "asia_kr_caps.csv").groupby("period"):
        check("kr_policy", p, list(g.file))
    for cc, prefix in [("th", "thailand-diesel"), ("id", "indonesia-subsidized"),
                       ("ph", "philippines-eo-132")]:
        f, = [key for key in SOURCE.index if key.startswith(prefix)]
        check(cc + "_policy", "2026-12", [f])
    cols = ("series period files dated_report_bound_utc pinned_commit_utc target_utc "
            "report_before_target pin_before_target_and_cutoff")
    save(pd.DataFrame(out, columns=cols.split()), T / "asia_clock_checks.csv")


def current_food():
    """December versus November within the same day window. Include failed matches."""
    # Labels transcribed from dim_commodity.parquet. Original line identifiers remain
    # the join keys so the default replay needs no mutable assets.
    id_names = {
        "com_1": "Beras Kualitas Bawah I", "com_2": "Beras Kualitas Bawah II",
        "com_3": "Beras Kualitas Medium I", "com_4": "Beras Kualitas Medium II",
        "com_5": "Beras Kualitas Super I", "com_6": "Beras Kualitas Super II",
        "com_11": "Bawang Merah Ukuran Sedang", "com_12": "Bawang Putih Ukuran Sedang",
        "com_13": "Cabai Merah Besar", "com_14": "Cabai Merah Keriting",
        "com_15": "Cabai Rawit Hijau", "com_16": "Cabai Rawit Merah",
    }
    categories = pd.read_csv(T / "asia_food.csv")
    categories = categories[categories.period.eq("2026-12")].set_index(["country", "vintage", "group"])
    out = []
    for cc, f, version, minimum, currency in [
        ("id", "price.parquet", "bound", 5, "IDR"),
        ("id", "price.parquet", "revised", 5, "IDR"),
        ("kr", "v_kr_2026-12.csv", "bound", 5, "KRW"),
        ("ph", "v_ph_2026-12.csv", "bound", 5, "PHP"),
        ("th", "th_pig_long.csv", "revised", 2, "THB"),
    ]:
        if cc == "id":
            g = pd.read_csv(I / "asia_id_lines.csv")
            g = g[(g.vintage == version) & g.date.ge("2026-11")].copy()
            assert set(g.line) == set(id_names)
            names = {code: (label, "kg") for code, label in id_names.items()}
        else:
            panel = prices(f)
            panel = panel[(panel.date >= "2026-11-01") & (panel.date <= "2026-12-21")]
            names = {}
            for x in panel.drop_duplicates("line").itertuples():
                if cc == "kr":
                    names[x.line] = (" ".join((x.item_name, x.kind_name, x.rank)), x.unit)
                elif cc == "ph":
                    names[x.line] = (x.commodity, x.unit)
                else:
                    names[x.line] = ("Live pig " + x.region, "kg")
            g = price_summary(panel)
            g["date"] = g.date.astype(str)
        g["mean"] = g["sum"] / g["count"]
        for (basket, line), pair in g.groupby(["basket", "line"]):
            pair = pair.set_index("date").reindex(["2026-11", "2026-12"])
            n, m = pair["count"].fillna(0).astype(int)
            a, b = pair["mean"]
            matched = min(n, m) >= minimum
            change = 100 * (b / a - 1) if matched else np.nan
            out.append([cc, version, f, basket, line, *names[line], currency, n, m, a, b,
                        minimum, int(matched), change])
    cols = ("country vintage file group line item unit currency nov_count dec_count "
            "nov_mean dec_mean minimum included mom_pct")
    data = pd.DataFrame(out, columns=cols.split())
    checks = data[data.included == 1].groupby(["country", "vintage", "group"]).mom_pct.agg(["median", "size"])
    for key, row in checks.iterrows():
        assert row["size"] == categories.at[key, "matched_lines"]
        assert abs(row["median"] - categories.at[key, "mom_pct"]) < 1e-9
    assert data.loc[data.country.eq("th"), "included"].sum() == 0
    save(data, T / "asia_food_current.csv")


def korean_base():
    """Mechanical roll using the old official basket. No projection or data splice."""
    old = "old_kr_cpi_vintage.json"
    latest = "vintage_macro_latest.csv"
    o = json.loads(archive(old).read_bytes())
    assert o["base"] == "2020=100" and o["weight_year"] == "2022"
    assert o["months"][-13:] == list(pd.period_range("2025-11", "2026-11", freq="M").astype(str))
    compared = pd.read_csv(archive(latest), index_col="series_id")
    change = archive("kr_dec19.md").read_text()
    assert all(x in change for x in ("458", "455", "46.6→37.5", "44.9→49.3", "54.2→55.9"))
    weights = {item["code"]: item["weight"] for item in o["items"]}
    weights["QB"] = o["core"]["weight"]
    out = []
    for code, label in [
        ("0", "All items"), ("QB", "Ex agriculture and petroleum"),
        ("A01101", "Rice"), ("A01203", "Pork"), ("A017", "Vegetables and seaweed"),
        ("G02101", "Gasoline"), ("G02102", "Diesel"),
        ("D01101", "Jeonse"), ("D01102", "Monthly rent"),
    ]:
        levels = o["core"]["monthly"] if code == "QB" else o["monthly"][code]
        a, b, c = levels[-13], levels[-12], levels[-1]
        nov_yoy = 100 * (c / a - 1)
        old_yoy, new_yoy = np.nan, np.nan
        if code in ("0", "QB"):
            key = "CPI_YOY" if code == "0" else "CORE_CPI_YOY"
            pair = compared.loc[[key, "KOSIS_" + key]]
            assert pair.date.astype(str).eq("202611").all()
            old_yoy, new_yoy = pair.value.astype(float)
            assert abs(nov_yoy - old_yoy) <= 0.005
        out.append([code, label, weights[code], a, b, c, 100 * (b / a - 1),
                    nov_yoy, 100 * (c / b - 1), old_yoy, new_yoy, old, latest])
    names = ("code component weight_per_1000_2022 old_nov25 old_dec25 old_nov26 "
             "old_dec25_mom_pct old_nov26_yoy_pct old_flat_dec26_yoy_pct "
             "asof_20261225_ecos_nov26_pct asof_20261225_kosis_nov26_pct levels_file comparison_file")
    save(pd.DataFrame(out, columns=names.split()), T / "asia_kr_base.csv")


def thai_context():
    """Dated snapshots with no usable matched prior month. Keep unscored."""
    periods = pd.read_csv(I / "events.csv").query("release == 'th'").set_index("period")
    for file, month in [("th_pco.csv", "2026-08"), ("th_wk.xlsx", "2026-09")]:
        assert utc(SOURCE.at[file, "dated"]) > utc(periods.at[month, "time_utc"])
    assert "Current shop prices are mock" in archive("th52_7.txt").read_text()
    p = pd.read_csv(archive("th_pco.csv"))
    p = p[p.item_en.str.startswith("pork") | p.category.eq("veg")]
    assert len(p) == 30 and p.price_date.eq("2026-08-28").all()
    out = []
    for obs in p.itertuples():
        out.append(["th_pco.csv", SOURCE.at["th_pco.csv", "dated"], obs.price_date,
                    obs.item_en, obs.unit, obs.price_min_thb, obs.price_max_thb,
                    obs.price_mid_thb, 1, "One provincial snapshot"])
    # Use only product and price fields. No microdata or shop identifiers
    # are retained. Collapse matched products at a constant 5 kg pack size.
    wk = pd.read_excel(archive("th_wk.xlsx"), sheet_name=1, usecols=[1, 2, 3, 6, 10])
    wk.columns = ["month", "year", "week", "product", "price"]
    rice = wk[wk["product"].str.startswith("ข้าว", na=False) &
              wk["product"].str.contains(r"5\s*กก", na=False)].copy()
    assert rice.month.eq(9).all() and rice.year.eq(2569).all()
    wide = rice.pivot_table(index="product", columns="week", values="price", aggfunc="median")
    both = wide.dropna(subset=["สป1", "สป3"])
    assert len(both) == 18
    for col in wide:
        prices = both[col].dropna()
        out.append(["th_wk.xlsx", SOURCE.at["th_wk.xlsx", "dated"], "2026-09-W" + col[-1],
                    "Rice", "5kg", prices.min(), prices.max(), prices.median(),
                    len(prices), "After September CPI"])
    changes = 100 * (both["สป3"] / both["สป1"] - 1)
    out.append(["th_wk.xlsx", SOURCE.at["th_wk.xlsx", "dated"], "2026-09-W3 vs W1",
                "Rice", "% change per matched 5kg line", changes.min(), changes.max(),
                changes.median(), len(changes), "After September CPI"])
    names = "file archive_utc observation product unit min max midpoint_or_median lines excluded"
    save(pd.DataFrame(out, columns=names.split()), T / "asia_th_context.csv")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-all", action="store_true", help="Check all receipts, including mutable releases")
    receipts(parser.parse_args().check_all)
    report_clocks()
    current_food()
    korean_base()
    thai_context()
