"""Readable date index over the final forward CSV. No new empirical calculations."""

from collections import Counter
import csv
from datetime import date
from decimal import Decimal
from itertools import groupby
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLASSES = ["fx", "bond", "equity", "commodity"]
# The state labels compress dated stages only. The order follows the CSV.
GROUPS = {
    "dividend": "dividends",
    "hedge_month": "G10 month",
    "hedge_quarter": "G10 quarter",
    "index_bond": "GBI-EM",
    "index_equity": "Nikkei",
    "lunar": "Lunar New Year",
    "nps_window": "NPS authority",
    "official_bill": "bills",
    "official_coupon": "coupons",
    "official_coupon_anniversary": "anniversaries",
    "official_initial_coupon": "initial coupons",
    "official_variable_coupon": "variable coupons",
    "official_linked_redemption": "linked principal",
    "official_debt_service": "Argentina",
    "official_redemption": "principal",
    "official_repo": "USD repayment",
    "official_repo_empty": "zero allotment",
    "official_repo_scheduled": "BoE repo stages",
    "super_quarter": "super",
    "us_tax": "US tax",
    "year_remit": "year-end",
    "bond_auction": "auctions",
    "bond_settlement": "settlements",
    "bond_bill": "bills",
    "bond_buyback": "US buyback",
    "bond_buyback_month": "MOF plan",
    "bond_buyback_settlement": "buyback settlement",
    "bond_coupon": "coupons",
    "bond_coupon_anniversary": "anniversaries",
    "bond_debt_service": "Argentina",
    "bond_inclusion": "GBI-EM",
    "bond_initial_coupon": "initial coupons",
    "bond_linked_redemption": "linked principal",
    "bond_nonmarket_redemption": "non-market due",
    "bond_redemption": "principal",
    "bond_variable_coupon": "variable coupons",
    "cb_buy": "BoJ offers",
    "cb_purchase_month": "BoJ plan",
    "cb_schedule": "BoJ schedule",
    "cb_window_end": "NY Fed windows end",
    "iltr_maturity": "BoE ILTR",
    "index_extension": "extension",
    "loan_auction": "Japan loan auctions",
    "loan_redemption": "Japan loans due",
    "loan_settlement": "Japan loan settlement",
    "blackout_start": "blackout starts",
    "buyback_end": "buyback ends",
    "buyback_month": "monthly plan",
    "buyback_payment": "tender payments",
    "buyback_start": "buyback starts",
    "buyback_tender_end": "tender deadline",
    "index_constituent": "constituents",
    "index_future_expiry": "index futures",
    "index_local": "Nikkei",
    "lock_end": "lock-ups",
    "options_expiry": "options",
    "options_weekly": "weeklies",
    "preferred_distribution": "preferred cash",
    "preferred_record": "preferred record",
    "preferred_redemption": "preferred due",
    "preferred_subscription": "preferred subscription",
    "share_settlement": "share delivery",
    "share_subscription": "subscriptions",
    "share_tender_settlement": "third-party tenders",
    "spx_eom": "SPX month-end",
    "spx_weekly": "SPX weekly",
    "vix_expiry": "VIX expiry",
    "bcom_roll": "BCOM",
    "futures_expiry": "expiry",
    "gsci_roll": "GSCI",
    "index_roll_variant": "other rolls",
    "opec_target": "OPEC+ target",
    "reserve_capacity_bids": "India storage",
    "spr_return_end": "SPR returns end",
    "spr_window_end": "SPR window ends",
    "spr_window_start": "SPR window starts",
}
DETAIL = {
    "bond_auction",
    "bond_settlement",
    "index_extension",
    "cb_buy",
    "blackout_start",
    "index_future_expiry",
    "options_expiry",
    "options_weekly",
    "futures_expiry",
}
CURRENCY = {
    "dividend",
    "index_bond",
    "bond_inclusion",
    "year_remit",
    "lunar",
    "official_repo",
    "official_redemption",
    "official_linked_redemption",
    "official_coupon",
    "bond_redemption",
    "bond_coupon",
    "bond_linked_redemption",
}


def cell(records):
    if not records:
        return "—"
    groups = []
    for key, n in sorted(Counter(r["kind"] for r in records).items()):
        label = GROUPS[key]
        if key in DETAIL | CURRENCY:
            field = "market" if key in DETAIL else "ccy"
            values = Counter(r[field] for r in records if r["kind"] == key)
            names = []
            for name, count in values.items():
                name = name.removesuffix("_FUT").replace("_", " ")
                if key == "index_extension":
                    name = name.removesuffix("10Y")
                names.append(f"{name} ×{count}" if count > 1 else name)
            label += " " + ", ".join(names)
        elif key in {"bcom_roll", "gsci_roll"}:
            legs = {r["leg"] for r in records if r["kind"] == key}
            assert len(legs) == 1
            label += f" day {int(Decimal(legs.pop()))} ×{n}"
        elif n > 1:
            label += f" ×{n}"
        groups.append(label)
    return f"**{len(records)}** · " + " · ".join(groups)


def percent(value):
    x = Decimal(value) * 100
    if 0 < x < Decimal("0.0001"):
        return "<0.0001%"
    return f"{x:.4f}".rstrip("0").rstrip(".") + "%"


def analogue(r, prefix):
    n = int(r[prefix + "n"])
    if not n:
        return "0 dates"
    return f"{n} · {float(r[prefix + 'gross']):+.2f} / {float(r[prefix + 'cost']):.2f}"


def dividend(r):
    cash = Decimal(r["fx_usd_m"])
    label = r["label"].split(" | ")[0]
    url = r["source"].split("|")[0]
    return [
        r["date"][5:],
        f"[{label}](<{url}>)",
        r["unit"] + " " + f"{Decimal(r['amount']):,.2f}".rstrip("0").rstrip("."),
        percent(r["foreign_share"]),
        f"{cash:,.3f}" if cash >= Decimal("0.001") else "<0.001",
        percent(r["turnover_multiple"]),
        analogue(r, "market_size_"),
        analogue(r, "fix_market_size_"),
    ]


def diary(rows):
    dates = [r["date"] for r in rows]
    assert dates == sorted(dates) and set(r["asset_class"] for r in rows) == set(CLASSES)
    known = [r for r in rows if r["foreign_share"] != "not published"]
    assert all(r["kind"] == "dividend" and r["asset_class"] == "fx" for r in known)
    output = [
        "# Known dates · 28 December 2026 to 27 February 2027",
        "",
        f"[All {len(rows):,} records](upcoming.csv) · [Verdict](verdict.md) · "
        "[Top ten by turnover](today.json) · [All dates by class](#all-dates-by-class)",
        "",
        "Public evidence at 26 December 2026, 16:04 UTC. Dates are local. "
        "Programme caps, settlement values and dates set by rule are distinct from execution. "
        "A payment can appear under both bonds and FX. Never add across stages or views.",
        "",
        "## Dividends with a foreign share",
        "",
        f"These {len(known)} of {sum(r['kind'] == 'dividend' for r in rows)} forward dividends have an "
        "estimate of foreign participation. Foreign cash is before withholding, retention and hedging. "
        "GEMS pays USD. The size denominator still uses IDR turnover. "
        "TSMC includes mainland holders. The [source note](sources/dividends.md) describes the "
        "different ownership categories. Issuer links open the first evidence item. The CSV has all sources.",
        "",
        "The final two columns show **dates · mean gross / cost** in bp for the same currency and "
        "turnover bucket. Positive means local weakness. NY uses the 17:00 close. Reference uses the "
        "designated [official mark](peers.csv). A zero count means no comparable history. "
        "A small sample is descriptive. The reference and NY dates can differ.",
        "",
        "| MM-DD | Payer | Gross in payment currency | Foreign share | Foreign USD m | FX turnover | NY | Reference |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
        *["| " + " | ".join(dividend(r)) + " |" for r in known],
        "",
        "## All dates by class",
        "",
        "Bold figures count records in each asset class. The range below each local date gives "
        "the spreadsheet row numbers in [upcoming.csv](upcoming.csv), with the header on row 1. "
        "The file is sorted by date. These counts include related operations and multiple legs. "
        "An expiry slot, extension date, window or lock-up boundary need not create a trade.",
    ]
    index = 2
    month = ""
    for key, group in groupby(rows, key=lambda x: x["date"]):
        day = date.fromisoformat(key)
        events = list(group)
        if month != key[:7]:
            month = key[:7]
            output.extend(
                [
                    "",
                    "### " + day.strftime("%B %Y"),
                    "",
                    "| Day and rows | FX | Government bonds | Equities | Commodities |",
                    "|---|---|---|---|---|",
                ]
            )
        span = str(index) if len(events) == 1 else f"{index}–{index + len(events) - 1}"
        columns = [day.strftime("%a %d") + "<br>" + span]
        columns += [cell([r for r in events if r["asset_class"] == kind]) for kind in CLASSES]
        output.append("| " + " | ".join(columns) + " |")
        index += len(events)
    assert index == len(rows) + 2
    return "\n".join(output) + "\n"


def main():
    with (ROOT / "upcoming.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    (ROOT / "calendar.md").write_text(diary(rows), encoding="utf-8")


if __name__ == "__main__":
    main()
