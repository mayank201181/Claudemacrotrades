"""Harmonise public cash, scheduled dates and hypotheses. No price data or results."""

from __future__ import annotations

from io import BytesIO

import numpy as np
import pandas as pd

import anchors
import providers as p
from providers import OUT, WORK, CUTOFF

SRC = OUT / "sources"
START = "2026-12-28"
STOP = "2027-02-27"
CUT = CUTOFF[:10]
ASSETS = ["fx", "bond", "equity", "commodity"]
# These are repeated legs, post-release context, obsolete dates or listings
# without evidence of an actual series. Still show the tape for every row.
INVENTORY = {
    "index_roll_variant",
    "bond_buyback_month",
    "buyback_month",
    "cb_purchase_month",
    "cb_schedule",
    "cb_window_start",
    "cb_window_end",
    "index_rename",
    "reserve_capacity_bids",
    "reserve_capacity_notice",
    "spr_week",
    "gold_import_month",
    "cb_superseded",
    "bond_schedule_revision",
    "spx_weekly",
    "options_weekly",
    "takeover_proxy",
    "takeover_disclosure",
    "takeover_cancel",
    "lock_conditional",
    "official_empty_tender",
}
GOV = [
    "official_" + k
    for k in (
        "coupon",
        "initial_coupon",
        "bill",
        "redemption",
        "linked_redemption",
        "variable_coupon",
        "coupon_anniversary",
    )
]


def read(name):
    fn = SRC / (name + ".csv")
    x = pd.read_csv(fn, dtype=str, keep_default_na=False)
    assert x.event_id.is_unique, name
    x["origin"] = name
    x["link_id"] = x.event_id
    if "asset_class" not in x:
        x["asset_class"] = "fx"
        if "ccy" in x:
            x["market"] = x.ccy
    return x


def imported_gold():
    raw = pd.read_csv(BytesIO(p.get(anchors.TRADE, timeout=150)))
    sel = raw[(raw.flow == "imports") & (raw.commodity == "GOLD") & (raw.unit == "KGS")].sort_values(
        "month"
    )
    assert sel.month.is_unique and len(sel) > 40
    rows = []
    for r in sel.itertuples():
        dt = pd.Period(r.month, freq="M").end_time.date().isoformat()
        if dt > CUT:
            continue
        ref = "in_gold_" + r.month
        rows.append(
            dict(
                event_id=ref,
                link_id=ref,
                origin="trade",
                family="holiday",
                kind="gold_import_month",
                label="India gold imports, reporting month",
                ccy="INR",
                sign=0,
                date=dt,
                knowledge="post",
                asset_class="fx",
                market="INR",
                scale_basis="none",
                amount=str(int(r.value_usd)),
                unit="USD",
                usd_m=str(r.value_usd / 1e6),
                quantity_kg=str(r.quantity),
                source=anchors.TRADE,
                note="Monthly customs total. Date labels month only. Payment and FX dates unknown.",
            )
        )
    return pd.DataFrame(rows)


def bond_cashflows(x):
    s = x[x.kind.isin(GOV)].copy()
    s["event_id"] = "rates_" + s.event_id
    s["asset_class"] = "bond"
    s["family"] = "bonds"
    s["kind"] = s.kind.str.replace("official_", "bond_")
    s["market"] = s.ccy.map(
        {"USD": "US10Y", "JPY": "JP10Y", "GBP": "UK10Y", "AUD": "AU10Y", "CAD": "CA10Y", "NZD": "NZ10Y"}
    )
    s.loc[
        s.label.str.startswith("Germany")
        | s.event_id.str.startswith(("rates_gov_Ge_", "rates_gov_DE_")),
        "market",
    ] = "DE10Y"
    for entity, market in [
        ("Swiss Confederation", "CH10Y"),
        ("Spain", "ES10Y"),
        ("Italy", "IT10Y"),
        ("France", "FR10Y"),
        ("EU ", "EU10Y"),
        ("ESM ", "ESM10Y"),
        ("EFSF ", "EFSF10Y"),
    ]:
        sel = s.label.str.startswith(entity)
        s.loc[sel, "market"] = market
        s.loc[sel & s.kind.eq("bond_bill"), "market"] = market[:-3] + "2Y"
    for c, k in [
        ("USD", "US13W"),
        ("JPY", "JP1Y"),
        ("CHF", "CH1Y"),
        ("CAD", "CA13W"),
        ("NZD", "NZ1Y"),
        ("AUD", "AU2Y"),
    ]:
        s.loc[(s.kind == "bond_bill") & (s.ccy == c) & s.market.notna(), "market"] = k
    s.loc[s.kind.eq("bond_bill") & s.market.eq("DE10Y"), "market"] = "DE2Y"
    s["sign"] = np.where(s.sign.astype(int).eq(0), 0, 1)
    s["note"] += " Same cash as FX entry. Reinvestment hypothesis on issuer curve, no measured order."
    return s


def indices():
    x = read("indices")
    x["amount_known"] = x.known_date.where(x.scale_basis.eq("estimate"), "")
    s = x.copy()
    s["event_id"] = "local_" + s.event_id
    stocks = s.kind == "index_equity"
    s["asset_class"] = np.where(stocks, "equity", "bond")
    s["kind"] = s.kind.map({"index_equity": "index_local", "index_bond": "bond_inclusion"})
    s["market"] = s.ccy.map({"TWD": "TAIEX", "JPY": "N225", "CNH": "CSI300"}).where(stocks, "")
    s["note"] += " Same review as FX entry. Country effect where covered."
    a = read("indices_components")
    a["market"] = a.ticker
    a["asset_class"] = "equity"
    a["family"] = "index"
    a["kind"] = "index_constituent"
    a["ccy"] = "JPY"
    a["scale_basis"] = "none"
    a["link_id"] = a.review_id
    a["repeat"] = a.duplicated(["market", "date", "sign"]).map({True: "overlapping review", False: ""})
    return [x, s, a]


def assemble():
    base = read("official")
    follow = read("official_schedule")
    follow = follow[~follow.event_id.isin(base.event_id)].copy()
    follow["repeat"] = "programme continuation"
    pool = [
        read(k)
        for k in (
            "calendar",
            "notices",
            "bonds",
            "rbnz",
            "equities",
            "equities_extra",
            "expiry",
            "commodities",
            "dividends",
            "auctions",
            "auctions_revisions",
            "deals",
        )
    ]
    pool.extend([base, follow, bond_cashflows(base), *indices(), imported_gold()])
    for name in (
        "indices_buybacks",
        "indices_blackouts",
        "indices_tenders",
        "indices_offers",
        "official_empty_tenders",
        "auctions_loans",
    ):
        pool.append(read(name))
    df = pd.concat(pool, ignore_index=True).fillna("")
    # Transaction screens and consideration do not reveal hedge tickets.
    deal_info = pd.read_csv(SRC / "deals_evidence.csv", dtype=str, keep_default_na=False).set_index(
        "label"
    )
    assert deal_info.index.is_unique
    t = df.family.eq("takeover")
    for name in (
        "case",
        "screen_usd_m",
        "screen_basis",
        "terms_by",
        "terms",
        "financing",
        "screen_source",
    ):
        df["deal_" + name] = ""
        df.loc[t, "deal_" + name] = df.loc[t, "label"].map(deal_info[name])
    assert df.loc[t, "deal_case"].notna().all()
    df.loc[df.kind.isin(["bond_debt_service", "official_debt_service"]), "link_id"] = "arg_2027-01-11"
    df["asset_class"] = df.asset_class.replace({"government_bonds": "bond", "government_loans": "bond"})
    df["source_market"] = df.market
    df["market"] = df.market.replace({"META_PREF": "", "XU100": ""})
    # Avoid symbol reuse across the four market directories (e.g. COP).
    df.loc[(df.asset_class == "equity") & df.market.eq("SHEL.L"), "scale_basis"] = "none"
    df["market"] = df.market.replace(
        {
            "DE12M": "DE1Y",
            "DE6M": "DE26W",
            "JPTB1Y": "JP1Y",
            "CA12M": "CA52W",
            "NZ52W": "NZ1Y",
            "FR52W": "FR1Y",
            "ES52W": "ES1Y",
            "IT52W": "IT1Y",
            "US42D": "US6W",
            "US119D": "US17W",
            "US56D": "US8W",
        }
    )
    df["sign"] = df.sign.astype(int)
    df["amount_known"] = df.amount_known.mask(df.amount_known.eq(""), df.metric_known)
    df["flow_status"] = df.flow_status.str.strip()
    df["inventory_reason"] = df["repeat"]
    # Programme starts count once, in line with official_schedule.csv. Avoid
    # treating overlapping windows on a daily mandate as unrelated trials.
    df.loc[
        df.event_id.str.startswith("norges_daily_") & ~df.date.str.endswith("-01"), "inventory_reason"
    ] = "programme continuation"
    df.loc[df.kind.isin(INVENTORY), "inventory_reason"] = "context or superseded"
    df.loc[pd.to_numeric(df.leg, errors="coerce") > 1, "inventory_reason"] = "later roll leg"
    df.loc[df.flow_status.eq("cancelled"), "inventory_reason"] = "cancelled"
    df.loc[df.origin.eq("official_empty_tenders"), "inventory_reason"] = "zero allocation"
    df.loc[df.origin.eq("auctions_loans"), "inventory_reason"] = "untraded loan"
    df.loc[df.family.eq("funding"), "inventory_reason"] = "funding context"
    df["upcoming"] = df.date.between(START, STOP) & ~df.flow_status.eq("cancelled")
    check(df)
    return df.sort_values(["date", "asset_class", "kind", "market", "event_id"]).reset_index(drop=True)


def check(df):
    assert df.event_id.is_unique, df.loc[df.event_id.duplicated(), "event_id"].head(12).tolist()
    assert df.asset_class.isin(ASSETS).all()
    assert df.knowledge.isin(["rule", "by", "exact", "unknown", "post"]).all()
    assert df.sign.isin([-1, 0, 1]).all()
    assert df.source.str.startswith("https://").all(), df.loc[
        ~df.source.str.startswith("https://"), "event_id"
    ].head()
    assert df.date.ne("").all()
    assert not (df.knowledge.isin(["exact", "by"]) & df.known_date.eq("")).any()
    for field in ["amount", "foreign_share", "proxy_share", "usd_m", "planned_amount"]:
        y = pd.to_numeric(df.loc[df[field].ne(""), field])
        assert np.isfinite(y).all()
        if field.endswith("share"):
            assert y.between(0, 1).all(), y[~y.between(0, 1)]
    for field in ["date", "known_date", "amount_known", "proxy_known", "planned_known"]:
        vals = df.loc[df[field].ne(""), field]
        pd.to_datetime(vals, format="%Y-%m-%d")
        if field != "date":
            assert vals.max() <= CUT, (field, vals.max())


def main():
    d = assemble()
    d.to_parquet(WORK / "ledger.parquet", index=False)
    p.receipts().to_csv(WORK / "ledger_receipts.csv", index=False)
    print("Inventory verified", len(d), "records in", d.origin.nunique(), "ledgers", flush=True)


if __name__ == "__main__":
    main()
