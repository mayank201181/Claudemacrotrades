"""Exchange deadlines, index rolls, OPEC and crude reserve tenders.

All dates are scheduled, announced, or reported. Do not interpret the end
of a delivery window as the date on which barrels must have traded.
"""

from __future__ import annotations
from io import BytesIO
import re

import numpy as np
import pandas as pd
import exchange_calendars as xc
import QuantLib as ql

from anchors import row, GIT, FROM, UNTIL, FIELDS
from bond_events import business, QL
from providers import OUT, get

EIA = "https://www.eia.gov/"
CFTC = "https://www.cftc.gov/filings/"
PET = EIA + "dnav/pet/tbldefs/pet_pri_fut_tbldef2.asp"
GAS = EIA + "dnav/ng/tbldefs/ng_pri_fut_tbldef2.asp"
BARRELS = EIA + "outlooks/steo/special/pdf/2009_sp_05.pdf"
NYMEX = GIT + (
    "QuantConnect/Lean/b8e3449b351389bdec58cd12b4c8995c02cef98e/"
    "Common/Securities/Future/FuturesExpiryFunctions.cs"
)
TTF = CFTC + "ptc/ptc062617nymexdcm014.pdf"
TTP = CFTC + "ptc/ptc01082513251.pdf"
TTP2 = CFTC + "orgrules/rules12092534136.pdf"
GSCI = (
    GIT
    + "8W9aG/open-familyoffice/bc81e2d63d0d729a4c460aed48c1594e9bcc0b29/docs/literature/goldman-roll.md"
)
ROLL = GIT + "hoff01/roll-tracker/0483624aabfbbfcdcb1db12c0323b622339d2652/roll_tracking/calendars.py"
EARLY = "https://github.com/mayank201181/Claudemacrotrades/blob/b4c4555ac7683de6496729f564091696234231bc/research/c23/code/sources.py"
SPR = GIT + "Data4ThePeople/spr-exchange/f46fa7d299c9ec0074b43a9c851eaa23b70e227e/"
DOE = SPR + "data/processed/"
REF = SPR + "data/reference/"
STOCKS = EIA + "dnav/pet/hist_xls/WCSSTUS1w.xls"
KAE = (
    GIT
    + "dkaenzig/oilsupplynews/3496b6e848ba760d4be25289fc68c1e989998790/oilSupplyNewsShocks_2025M12.xlsx"
)
STE = EIA + "outlooks/steo/archives/"
OPECNOV = GIT + (
    "arvinkil2/news/3486e9b444fe95ea21aaec59de8a632b7c7a95e2/content/stories/"
    "2026-11-29-opec-plus-in-principle-keep-quotas-2027.md"
)
HC = QL + "unitedstates.cpp"
LC = QL + "unitedkingdom.cpp"
ENERGY = ["WTI", "BRENT", "NATGAS", "HO", "RBOB"]
METALS = ["GOLD_FUT", "SILVER_FUT", "COPPER"]
EXTRA = [
    "flow_status",
    "programme_start",
    "programme_end",
    "fraction",
    "amount_type",
    "contract",
    "filing",
    "leg",
]


def flow(kind, market, day, label, url, note, sign=0, *, amount="", unit="", **kw):
    return row(
        kind,
        "EUR" if market in ("TTF", "TTP") else "USD",
        sign,
        day,
        label,
        url,
        note,
        family="commodities",
        asset="commodity",
        market=market,
        amount=amount,
        unit=unit,
        scale_basis="gross" if amount != "" else "none",
        **kw,
    )


def us_calendar():
    # Full-session settlement holidays, a public proxy for NYMEX unscheduled closures.
    return ql.UnitedStates(ql.UnitedStates.NYSE)


def contracts():
    for url in [NYMEX, GAS, PET, TTF, TTP, TTP2, HC, LC]:
        get(url)
    us, uk = us_calendar(), ql.UnitedKingdom(ql.UnitedKingdom.Settlement)
    for p in pd.period_range(FROM, UNTIL, freq="M"):
        month = pd.date_range(p.start_time, p.end_time)
        usa = [d for d in month if business(us, d)]
        lon = [d for d in month if business(uk, d)]
        pair = [d for d in lon if business(us, d)]
        oil = max(d for d in usa if d.day <= 25)
        rows = [
            ("WTI", usa[usa.index(oil) - 3], 1, PET, "Three business days before adjusted 25th"),
            ("NATGAS", usa[-3], 1, GAS, "Three business days before delivery month"),
            ("HO", usa[-1], 1, PET, "Last business day before delivery month"),
        ]
        if p.year >= 2007:
            rows.append(("RBOB", usa[-1], 1, PET, "Last business day before delivery month"))
        if p >= pd.Period("2016-01"):
            rows.append(
                (
                    "BRENT",
                    lon[-2 if p.month == 12 else -1],
                    2,
                    NYMEX + "|" + LC,
                    "BZ last London business day two months before delivery, penultimate for February",
                )
            )
        else:
            anchor = (p + 1).start_time - pd.Timedelta(days=15)
            rows.append(
                (
                    "BRENT",
                    [d for d in lon if d <= anchor][-2],
                    1,
                    EARLY + "|" + LC,
                    "Legacy Brent proxy, business day before adjusted T minus 15",
                )
            )
        for m in METALS:
            rows.append(
                (m, usa[-3], 0, NYMEX, "Third last business day. Includes serial delivery months")
            )
        if p >= pd.Period("2017-07"):
            last = max(d for d in pair if d <= lon[-2])
            rows.append(
                (
                    "TTF",
                    last,
                    1,
                    TTF + "|" + LC,
                    "Chapter 1159. Second last London day, prior joint NYMEX day if necessary",
                )
            )
        if p >= pd.Period("2025-02"):
            days = pair if p >= pd.Period("2026-01") else lon
            early = max(d for d in days if d <= (p + 1).start_time - pd.Timedelta(days=5))
            if early == lon[-2]:
                early = days[days.index(early) - 1]
            rows.append(
                (
                    "TTP",
                    early,
                    1,
                    TTP + "|" + TTP2 + "|" + LC,
                    "Separate early financial TTF. Joint business rule from 12 January 2026",
                )
            )
        for m, d, delta, src, description in rows:
            if d.date() <= UNTIL:
                yield flow(
                    "futures_expiry",
                    m,
                    d,
                    f"{m} {p + delta}",
                    src + "|" + HC,
                    description + ". Rule calendar, not a vendor splice or position amount.",
                    contract=str(p + delta),
                    flow_status="calendar rule",
                )


def index_rolls():
    get(GSCI)
    get(ROLL)
    ny = xc.get_calendar("XNYS", start="1999-12-01", end="2027-03-01")
    for p in pd.period_range(FROM, UNTIL, freq="M"):
        days = ny.sessions_in_range(p.start_time, p.end_time.normalize())
        for m in [*ENERGY, "GASOIL"]:
            if m == "GASOIL" and p < pd.Period("2026-08"):
                continue
            if m == "RBOB" and p.year < 2007:
                continue
            for index, start in [("gsci", 5), ("bcom", 6)]:
                if index == "bcom":
                    # The retrieved BCOM energy table changes contracts in alternating months.
                    # Do not propagate today's table into unverified historical BCOM vintages.
                    if p < pd.Period("2026-08") or (p.month % 2 != (1 if m == "BRENT" else 0)):
                        continue
                    note = (
                        "BCOM projected active change. Includes the coincident energy and component subindex rolls. "
                        "US business-day proxy. Annual revisions possible."
                    )
                else:
                    note = (
                        "GSCI standard monthly energy roll. Rule window only. Annual contract weights, "
                        "holiday modifications and actual fund trades unverified."
                    )
                window = days[start - 1 : start + 4]
                for n, d in enumerate(window):
                    if d.date() > UNTIL:
                        continue
                    yield flow(
                        index + "_roll",
                        m,
                        d,
                        f"{index.upper()} | {m} | {n + 1}/5",
                        GSCI
                        + "|"
                        + ROLL
                        + "|"
                        + ROLL.split("roll_tracking/")[0]
                        + "public_roll/config/index_methodologies.json",
                        note + " First date tests the window. Later dates are inventory only.",
                        -1,
                        fraction=0.2,
                        leg=n + 1,
                        programme_start=str(window[0].date()),
                        programme_end=str(window[-1].date()),
                        flow_status="index rule"
                        if index == "bcom" or p.year <= 2026
                        else "2027 weights unverified",
                    )


def supplementary_rolls():
    """Further public index calendars. These do not supply extra independent votes."""
    import json

    ref = ROLL.split("roll_tracking/")[0] + "public_roll/config/index_methodologies.json"
    rules = {x["id"]: x for x in json.loads(get(ref))["indexes"]}
    ny = xc.get_calendar("XNYS", start="1999-12-01", end="2027-03-01")
    lon = ql.UnitedKingdom(ql.UnitedKingdom.Exchange)
    url = ref + "|" + ROLL
    for p in pd.period_range("2026-08", UNTIL, freq="M"):
        us = ny.sessions_in_range(p.start_time, p.end_time.normalize())
        energy = [*ENERGY, "GASOIL"]
        for index, markets in [
            ("SPGSCI_DR", energy),
            ("BCOMF3", energy),
            ("BCLMT4T", ["WTI"]),
            ("BEMEWTR", ["WTI", "BRENT", "NATGAS", "GASOIL"]),
            ("BCBCLI", ["WTI"]),
            ("DBIQ_OY_ENERGY", energy),
        ]:
            rule = rules[index]
            daily = rule["cumulative_roll_in_pct"]
            grid = [d for d in us if index != "BEMEWTR" or business(lon, d)]
            window = [grid[t - 1] for t in rule["roll_business_days"]]
            for m in markets:
                # A three-month look-forward changes the parity of active BCOM months.
                if index == "BCOMF3" and (p + 3).month % 2 != (1 if m == "BRENT" else 0):
                    continue
                notes = {
                    "BEMEWTR": "Equal-weight energy and metals. London and US joint proxy, days 1–4.",
                    "BCOMF3": "Three-month forward BCOM. Not the front contract.",
                    "BCLMT4T": "WTI three-tenor basket. Table 1 days 5–9, prose differs. One line across sleeves.",
                    "BCBCLI": "Monthly sleeve. September also includes the annual December reset.",
                    "SPGSCI_DR": "GSCI Dynamic Roll. Selected destination not fixed by the schedule.",
                    "DBIQ_OY_ENERGY": "DBIQ Optimum Yield energy and diversified. Only if first-day test requires a roll."
                    + (" Includes the crude subindex." if m == "WTI" else ""),
                }
                for j, d in enumerate(window):
                    if d.date() > UNTIL:
                        continue
                    share = daily[j]
                    if share is not None:
                        share = (share - (daily[j - 1] if j else 0)) / 100
                    yield flow(
                        "index_roll_variant",
                        m,
                        d,
                        f"{index} | {m} | {j + 1}/{len(window)}",
                        url,
                        notes[index] + " Projected calculation day, no new dated position inferred.",
                        event_id=f"{index}_{m}_{d.date()}",
                        fraction=share if share is not None else "",
                        leg=j + 1,
                        programme_start=str(window[0].date()),
                        programme_end=str(window[-1].date()),
                        flow_status="conditional" if index.startswith("DBIQ") else "calculation window",
                        filing=rule["source_url"],
                    )


def read(url):
    return pd.read_csv(BytesIO(get(url)), dtype=str, keep_default_na=False)


def reserves():
    get(BARRELS)
    get(SPR + "DATASETS.md")
    for path, dt, sign, kind in [
        ("spr_2021_22_exchange", "signed", -1, "spr_exchange"),
        ("spr_2022_sale_awards", "run_date", -1, "spr_sale"),
        ("spr_2026_exchange_awards", "award_date", -1, "spr_exchange"),
        ("spr_purchases", "as_of", 1, "spr_purchase"),
    ]:
        url = DOE + path + ".csv"
        records = read(url)
        for i, r in records.iterrows():
            if not r[dt] or r[dt] > "2026-12-26":
                continue
            key = (
                r.get("agreement_no") or r.get("contract_no") or r.get("rfp_no") or r.get("solicitation")
            )
            published = (
                "2026-10-29"
                if path == "spr_2026_exchange_awards" and r["round"] in ("4", "FY27-1")
                else ""
            )
            yield flow(
                kind,
                "WTI",
                r[dt],
                str(key) + " | " + r["company"],
                url,
                "DOE transcription. Contract or award sheet as-of date. "
                "Publication can lag. Volume is not same-day physical delivery.",
                sign,
                how="post",
                amount=int(r["barrels"]),
                unit="bbl",
                known=published,
                metric_known=published,
                flow_status="reported",
                filing=key,
                amount_type="award barrels",
                event_id=f"{path}_{i}",
            )
    for dt, q, doc in [("2022-03-01", 30000000, "51538"), ("2022-10-18", 15000000, "54359")]:
        url = EIA + "todayinenergy/detail.php?id=" + doc
        get(url)
        yield flow(
            "spr_offer",
            "WTI",
            dt,
            "US SPR | announced release",
            url,
            "Ceiling, not an award.",
            -1,
            amount=q,
            unit="bbl",
            known=dt,
            metric_known=dt,
            how="exact",
            amount_type="offer",
        )
    yield flow(
        "spr_bids",
        "WTI",
        "2022-10-19",
        "US SPR | sale for December delivery",
        EIA + "todayinenergy/detail.php?id=54359",
        "Offer ceiling, repeated from the notice.",
        -1,
        amount=15000000,
        unit="bbl",
        known="2022-10-18",
        how="exact",
        metric_known="2022-10-18",
    )
    plans = read(REF + "rounds.csv")
    documents = read(REF + "rfp_terms.csv")
    for r in plans.itertuples():
        lots = documents[documents["round"] == r.round]
        assert pd.to_numeric(lots.offered_bbl).sum() == int(r.offered_bbl)
        for key, d in [("spr_offer", r.rfp_issued), ("spr_bids", r.bids_due)]:
            yield flow(
                key,
                "WTI",
                d,
                r.release_name,
                REF + "rounds.csv",
                "DOE RFP ceiling. Bids and award overlap the same release.",
                -1,
                how="by",
                known=r.rfp_issued,
                metric_known=r.rfp_issued,
                amount=int(r.offered_bbl),
                unit="bbl",
                filing=r.rfp_no,
                amount_type="offered",
            )
        for i, lot in lots.iterrows():
            months, year = lot.delivery_period.split()
            start = pd.to_datetime(months.split("-")[0] + " " + year, format="%b %Y")
            end = (
                pd.to_datetime(months.split("-")[-1] + " " + year, format="%b %Y")
                + pd.offsets.MonthEnd()
            )
            for key, d in [("start", start), ("end", end)]:
                yield flow(
                    "spr_window_" + key,
                    "WTI",
                    d,
                    lot.rfp_no + " | " + lot.site + " " + lot.stream,
                    REF + "rfp_terms.csv|" + REF + "rounds.csv",
                    "Full delivery window ceiling. Awards by site and month unavailable. "
                    "Both edges refer to one offer. Never infer a daily draw.",
                    -1,
                    how="by",
                    known=r.rfp_issued,
                    metric_known=r.rfp_issued,
                    amount=int(lot.offered_bbl),
                    unit="bbl",
                    programme_start=str(start.date()),
                    programme_end=str(end.date()),
                    amount_type="offered over window",
                    flow_status="delivery window",
                    event_id=f"spr_window_{key}_{i}",
                )
    get(DOE + "spr_2021_22_exchange_mods.csv")
    returns = DOE + "spr_2021_22_return_delays.csv"
    for r in read(returns).itertuples():
        if re.fullmatch(r"\d{4}-\d\d-\d\d", r.last_return_on_file):
            yield flow(
                "spr_return",
                "WTI",
                r.last_return_on_file,
                "Last return | " + r.agreement_no,
                returns,
                "Last return in file. Final-lot volume not identified.",
                1,
                how="post",
                event_id=f"spr_return_{r.agreement_no}",
            )
        if not r.latest_window:
            continue
        for n, window in enumerate(r.latest_window.split("; ")):
            left, right = window.split(" to ")
            yr = right.split()[-1]
            a, b = pd.Timestamp(left + " " + yr), pd.Timestamp(right)
            if len(right.split()) == 2:
                b += pd.offsets.MonthEnd()
            for key, day in [("start", a), ("end", b)]:
                by = "2026-11-03" if day >= pd.Timestamp("2026-11-03") else ""
                yield flow(
                    "spr_return_" + key,
                    "WTI",
                    day,
                    "SPR return | " + r.agreement_no,
                    returns + "|" + DOE + "spr_2021_22_exchange_mods.csv",
                    "Latest return window in DOE transcription. Principal and premium can be split or redacted. "
                    "Amendment signature "
                    + r.latest_change_signed
                    + " does not date public disclosure.",
                    1,
                    how="post" if not by else "by",
                    known=by,
                    flow_status="delivery window",
                    programme_start=str(a.date()),
                    programme_end=str(b.date()),
                    event_id=f"spr_return_{r.agreement_no}_{key}_{n}",
                )


def stock_changes():
    """All weekly EIA inventory observations, even unchanged stocks. Never used as announced events."""
    data = pd.read_excel(BytesIO(get(STOCKS)), sheet_name="Data 1", header=2, index_col=0)
    assert "SPR" in data.columns[0] and "Thousand Barrels" in data.columns[0]
    for dt, value in data.iloc[:, 0].sort_index().diff().loc["2000-01-01":"2026-12-24"].items():
        if pd.isna(value):
            continue
        yield flow(
            "spr_week",
            "WTI",
            dt,
            "EIA | week ending | "
            + ("stock build" if value > 0 else "stock draw" if value < 0 else "unchanged"),
            STOCKS,
            "EIA net weekly SPR change. Publication later. Includes adjustments. "
            "No attribution to a particular purchase, exchange or release.",
            int(np.sign(value)),
            amount=int(abs(value) * 1000),
            unit="bbl",
            how="post",
            flow_status="inventory",
            amount_type="net stock change",
        )


def quotas():
    """Sourced policy changes. Monthly targets are never added to estimated physical liftings."""
    data = pd.read_excel(BytesIO(get(KAE)), sheet_name="Daily", usecols=[0])
    assert data.columns[0] == "Date/Contract"
    for d in data.iloc[:, 0]:
        if d.date() >= FROM:
            yield flow(
                "opec_news",
                "BRENT",
                d,
                "OPEC news date | Känzig",
                KAE,
                "Announcement-day field only. Schedule and unexpected component unknown in advance.",
                how="post",
                flow_status="retrospective news",
            )
    oct20 = EIA + "petroleum/weekly/archive/2020/200610/includes/analysis_print.php"
    july23 = EIA + "petroleum/weekly/archive/2023/230712/includes/analysis_print.php"
    items = [
        (
            "2017-01-01",
            "2016-11-30",
            1,
            1200000,
            EIA + "petroleum/weekly/archive/2016/161207/includes/analysis_print.php",
            "OPEC cut from October baseline",
        ),
        (
            "2021-02-01",
            "2021-01-05",
            1,
            1000000,
            STE + "Feb21.pdf",
            "Additional Saudi cut, February–March",
        ),
        (
            "2021-03-01",
            "2021-01-05",
            1,
            1000000,
            STE + "Feb21.pdf",
            "Continuation of February Saudi cut",
        ),
        ("2022-07-01", "2022-06-02", -1, "", STE + "jun22.pdf", "July increase in production targets"),
        ("2022-08-01", "2022-06-02", -1, "", STE + "jun22.pdf", "August increase in production targets"),
        ("2025-05-01", "2025-04-03", -1, "", STE + "apr25.pdf", "May acceleration"),
        ("2025-07-01", "2025-05-31", -1, "", STE + "Jun25.pdf", "July increase"),
        ("2025-08-01", "2025-07-05", -1, "", STE + "Jul25.pdf", "August increase"),
        ("2025-09-01", "2025-08-03", -1, "", STE + "Aug25.pdf", "Unwind completed by September"),
        ("2025-11-01", "2025-10-05", -1, "", STE + "Oct25.pdf", "November increase"),
        ("2025-12-01", "2025-11-02", -1, "", STE + "Nov25.pdf", "December increase confirmed"),
        ("2026-04-01", "2026-03-01", -1, 206000, STE + "Mar26.pdf", "Agreed April increase"),
        (
            "2026-05-01",
            "2026-04-28",
            0,
            "",
            EIA + "TodayinEnergy/detail.php?id=67804",
            "UAE exit. No automatic production change",
        ),
        ("2019-01-01", "2018-12-07", 1, 1200000, STE + "jan19.pdf", "Cut versus October 2018"),
        (
            "2020-01-01",
            "2019-12-06",
            1,
            500000,
            STE + "dec19.pdf",
            "Target deepens from 1.2m to 1.7m b/d",
        ),
        (
            "2020-05-01",
            "2020-04-12",
            1,
            9700000,
            oct20 + "|" + STE + "may20.pdf",
            "Initial May–June cut",
        ),
        (
            "2020-06-01",
            "2020-06-10",
            1,
            1200000,
            oct20,
            "Additional June Gulf cuts, retrospective amount",
        ),
        ("2020-07-01", "2020-06-06", 1, 9700000, oct20, "July extension of existing ceiling cut"),
        ("2021-05-01", "2021-04-01", -1, "", STE + "apr21.pdf", "Easing starts"),
        ("2022-11-01", "2022-10-05", 1, 2000000, STE + "Nov22.pdf", "Headline cut versus target"),
        (
            "2023-05-01",
            "2023-04-03",
            1,
            1200000,
            STE + "may23.pdf",
            "Voluntary reduction. EIA announcement date",
        ),
        ("2023-07-01", "2023-06-04", 1, 1000000, july23, "Saudi additional voluntary cut"),
        ("2023-08-01", "2023-07-12", 1, 1000000, july23, "August maintenance of Saudi cut"),
        ("2024-01-01", "2023-11-30", 1, "", STE + "dec23.pdf", "Q1 voluntary cuts"),
        ("2024-07-01", "2024-06-02", 1, "", STE + "jun24.pdf", "Q3 extension"),
        ("2025-01-01", "2024-12-05", 1, "", STE + "dec24.pdf", "Increases deferred"),
        ("2025-04-01", "2024-12-05", -1, "", STE + "dec24.pdf", "Scheduled resumption"),
        ("2025-06-01", "2025-05-03", -1, "", STE + "may25.pdf", "Announced increase for June"),
        ("2025-10-01", "2025-09-07", -1, 137000, STE + "sep25.pdf", "Announced increase"),
        ("2026-01-01", "2025-11-02", 0, "", STE + "Nov25.pdf", "Q1 pause, no incremental order"),
        (
            "2027-01-01",
            "2026-11-29",
            0,
            "",
            OPECNOV,
            "Rollover reported. No new required level, next ministerial in June",
        ),
    ]
    for d in pd.date_range("2021-08-01", "2022-04-01", freq="MS"):
        items.append(
            (
                str(d.date()),
                "2021-07-18",
                -1,
                400000,
                EIA + "todayinenergy/detail.php?id=49196",
                "Original monthly staircase subject to ongoing reviews",
            )
        )
    for d, known, sign, q, refs, note in items:
        for u in refs.split("|"):
            get(u)
        yield flow(
            "opec_target",
            "BRENT",
            d,
            "OPEC+ | " + note,
            refs,
            "First calendar day of implementation month. Target or continuation. "
            "Do not infer production, compliance or realised exports.",
            sign,
            amount=q,
            unit="bbl/d",
            known=known,
            how="by" if d > known else "post",
            metric_known=known if q else "",
            amount_type="target change or extension",
            flow_status="policy window",
        )
    yield flow(
        "opec_news",
        "BRENT",
        "2026-11-29",
        "OPEC+ | 42nd ministerial",
        OPECNOV,
        "No new production number in the public account.",
        known="2026-11-29",
        how="by",
    )


def save():
    records = [
        r
        for builder in (contracts, index_rolls, supplementary_rolls, reserves, stock_changes, quotas)
        for r in builder()
    ]
    data = pd.DataFrame(records).reindex(columns=FIELDS + EXTRA)
    assert data.event_id.is_unique, data.loc[data.event_id.duplicated(), "event_id"].tolist()[:5]
    assert data.date.between(FROM.isoformat(), UNTIL.isoformat()).all()
    data.sort_values(["date", "event_id"]).to_csv(OUT / "sources/commodities.csv", index=False)
    print(data.groupby("kind").size())
    print("Forward dates", data.date.ge("2026-12-28").sum())


if __name__ == "__main__":
    save()
    import providers as inputs

    inputs.receipts().to_csv(inputs.WORK / "commodity_events_receipts.csv", index=False)
