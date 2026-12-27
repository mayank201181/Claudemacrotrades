"""C45. Country codes, reference periods and rules fixed before looking at scores."""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
C, I, T = (ROOT / p for p in (".cache", "inputs", "tables"))
ASOF = pd.Timestamp("2026-12-27T00:17:00Z")
LABEL = {
    "es": "Spain flash CPI", "kr": "Korea CPI", "cn": "RatingDog manufacturing",
    "id": "Indonesia CPI", "ph": "Philippines CPI", "th": "Thailand CPI",
    "ch": "Switzerland CPI m/m", "fr": "France flash CPI", "de": "Germany flash CPI",
    "au": "Australia monthly CPI", "ea": "Euro flash HICP", "ec": "Euro flash core",
    "jp": "Japan cash earnings", "ca": "Canada employment"
}
ZONE = dict(zip(LABEL, ("Europe/Madrid", "Asia/Seoul", "Asia/Shanghai", "Asia/Jakarta",
                        "Asia/Manila", "Asia/Bangkok", "Europe/Zurich", "Europe/Paris",
                        "Europe/Berlin", "Australia/Sydney", "Europe/Brussels",
                        "Europe/Brussels", "Asia/Tokyo", "America/Toronto")))
MONTH = {k: "2026-11" if k in ("au", "jp") else "2026-12" for k in LABEL}
UNITS = {k: ("k" if k == "ca" else "index" if k == "cn" else "% m/m" if k == "ch" else "% y/y")
         for k in LABEL}


def save(frame, path):
    frame.to_csv(path, index=False, float_format="%.13g", lineterminator="\n")


def offset(period, months):
    return str(pd.Period(period, "M") + months)

# Order is binding. An audit swaps only vintage fields, never the target or rule.
from lean_engine import Rule


def value(name, *series, minimum=1):
    return Rule(name, "value", series, minimum)


def direct(name, series):
    return Rule(name, "direct", (series,))


def europe(core=False):
    return [value("three","es_news","fr_news","de_news",minimum=3),
            value("available","es_news","fr_news","de_news","it_news","be_change","state_change"),
            value("prices","ea_pump_first","ea_gas","sell_change",
                  "core_unrounded_first" if core else "ea_unrounded_first")]


def cpi(key):
    return [value("fuel",key+"_oil"), direct("base",key+"_roll"),
            value("local",key+"_food_first",key+"_pump_first",key+"_policy")]


RULES = {
    "es": [direct("base","es_roll"), value("pump","es_pump_first"), value("electricity","es_spot_first")],
    "kr": cpi("kr"),
    "cn": [value("official","nbs_news"), value("orders","cn_orders_first"), value("epmi","cn_epmi")],
    "id": cpi("id"),
    "ph": [direct("bsp","ph_mid"), value("fuel","ph_oil"),
           value("local","ph_food_first","ph_pump_first","ph_policy")],
    "th": cpi("th"),
    "ch": [value("franc","ch_fx"),value("rents","ch_rent_first"),value("power","ch_tariff")],
    "fr": [value("spain","es_news"),value("tariff","fr_tariff_first"),direct("base","fr_roll")],
    "de": [direct("states","de_states"),value("spain","es_news"),direct("base","de_roll")],
    "au": [direct("prior_two","au_prior"),value("gauge","mi","nz"),
           value("energy","au_oil","au_rebate")],
    "ea": europe(), "ec":europe(True),
    "jp": [value("days","jp_days"),Rule("scheduled","bridge",("jp_sched_first",)),
           value("bonuses","jp_rengo","jp_keidanren")],
    "ca": [Rule("season","season"),value("earlier_us","nfp_earlier")],
}
AUDIT = {s+"_first":s for s in (
    "es_spot","fr_tariff","es_pump","ea_pump","ea_unrounded","core_unrounded","ch_rent","jp_sched","cn_orders",
    "th_food","id_food","kr_food","ph_food","th_pump","id_pump","kr_pump","ph_pump"
)}
