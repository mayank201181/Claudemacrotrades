"""Estimate size without treating a financing amount as a currency order.

Multiples are dimensionless. Only measurements published before the relevant
entry may enter the study. A separate display column can be retrospective.
"""

from __future__ import annotations

from io import BytesIO
import re
from bs4 import BeautifulSoup

import numpy as np
import pandas as pd

from providers import ASOF, OUT, WORK, BIS, get, receipts
from ledger import CUT, SRC
from commodity_events import BARRELS
from market_data import CACHE, load

EARLY_FED = "https://www.federalreserve.gov/pubs/bulletin/1999/1299lead.pdf"
SUPPLEMENT = "https://www.federalreserve.gov/pubs/supplement/{}/06/table1_42.htm"
RBA = "https://www.rba.gov.au/publications/rdp/2025/pdf/rdp2025-07.pdf"
TRACE = "https://www.federalreserve.gov/econres/notes/feds-notes/breaking-down-trace-volumes-further-20181129.html"
TREAS = "https://home.treasury.gov/news/press-releases/sb0314"
FSOC = "https://home.treasury.gov/system/files/261/FSOC2026AnnualReport.pdf"
GILT = "https://www.bankofengland.co.uk/-/media/boe/files/working-paper/2016/liquidity-determinants-in-the-uk-gilt-market.pdf"
BINS = [0.001, 0.01, 0.1, 1.0]
LABELS = ["<0.1%", "0.1–1%", "1–10%", "10–100%", "≥100%"]
MISSING = -1000000
FAR = 1000000


def days(v):
    return np.asarray(v, dtype="datetime64[D]").astype("i4")


def iso(v):
    a = np.array(v)
    return np.where((a > 0) & (a < FAR), a.astype("datetime64[D]").astype(str), "")


def known(v):
    return np.where(v.eq(""), FAR, days(v.replace("", "2099-01-01")))


def dates_known(d):
    # Deterministic rules can be known before a first release is archived.
    return np.where(
        d.knowledge.eq("rule") & d.known_date.eq(""),
        MISSING,
        np.where(d.knowledge.isin(["by", "exact", "rule"]), known(d.known_date), FAR),
    )


def bins(arr):
    x = np.asarray(arr, dtype=float)
    return np.where(np.isfinite(x) & (x > 0), np.digitize(x, BINS), -1)


def turnover():
    ys = list(map(str, range(1989, 2026, 3)))
    raw = pd.read_csv(BytesIO(get(BIS, timeout=120)), compression="zip", usecols=["Series", *ys])
    raw["ccy"] = raw.Series.str.extract(r"^A:U:A:B:5J:A:5J:A:TO1:([A-Z]{3}):A:A:3:C$")
    table = raw[raw.ccy.notna()].set_index("ccy")[ys]
    assert table.index.is_unique and "TWD" in table.index and table.loc["USD", "2025"] > 1e6
    rows = []
    for c in table.index:
        for y in ys:
            size = table.at[c, y]
            if np.isfinite(size) and size > 0:
                by = f"{int(y) + 1}-12-31" if y != "2025" else "2025-12-31"
                rows.append(("fx", c, by, size, "USD million", y + " BIS net-net, all instruments", BIS))
    for year in range(2004, 2009):
        link = SUPPLEMENT.format(year)
        src = get(link)
        html = " ".join(BeautifulSoup(src, "lxml").stripped_strings)
        updated = re.search(r"Last update:\s*([a-zA-Z]+ \d+, \d+)", html)[1]
        tab = pd.read_html(BytesIO(src))[1]
        num = pd.to_numeric(tab.iloc[:, 0], errors="coerce")
        rows_s = tab[num.between(1, 6)]
        assert len(rows_s) == 6 and "Treasury bills" in str(rows_s.iloc[0, 1])
        values = rows_s.iloc[:, 2].astype(str).str.replace(r"[, r]", "", regex=True).astype(float)
        rows.append(
            (
                "bond",
                "USD",
                pd.Timestamp(updated).date().isoformat(),
                values.sum() * 1e6,
                "USD",
                f"June {year} FRB 1.42 rows 1–6. Prior December dealer transactions. Proxy",
                link,
            )
        )
    for url in [TRACE, TREAS, GILT, FSOC, BARRELS, RBA, EARLY_FED]:
        get(url)
    rows.extend(
        [
            (
                "bond",
                "USD",
                "1999-12-31",
                190e9,
                "USD",
                "Jan–Sep 1999 primary dealers. FRB December p1. Proxy",
                EARLY_FED,
            ),
            ("bond", "USD", "2018-11-29", 575e9, "USD", "Treasuries, cash. TRACE FEDS Notes", TRACE),
            ("bond", "USD", "2025-11-12", 1e12, "USD", "Treasuries, cash. Treasury conference", TREAS),
            (
                "bond",
                "USD",
                CUT,
                1.1e12,
                "USD",
                "FSOC 2026 §3.2. Approved 10 Dec. Use at snapshot only",
                FSOC,
            ),
            ("bond", "AUD", "2025-10-31", 5e9, "AUD", "AGS outright benchmark, RBA RDP 2025-07 p1", RBA),
            (
                "bond",
                "GBP",
                "2016-05-31",
                14.5e9,
                "GBP",
                "Gilts, all ISINs, old benchmark. BoE WP600 p20",
                GILT,
            ),
        ]
    )
    for r in pd.read_csv(SRC / "official_jgb_turnover.csv").itertuples():
        rows.append(
            (
                "bond",
                "JPY",
                r.known_date,
                r.total_daily_jpy,
                "JPY",
                f"JGB including bills. MOF FY{r.fiscal_year} / {r.sessions} sessions",
                r.source + "|" + r.known_source,
            )
        )
    t = pd.DataFrame(
        rows, columns=["asset_class", "ccy", "available_by", "average_day", "unit", "scope", "source"]
    )
    t = t.sort_values(["asset_class", "ccy", "available_by"]).reset_index(drop=True)
    t["denominator_id"] = [f"{c}_{k}_{d}" for c, k, d in zip(t.asset_class, t.ccy, t.available_by)]
    t.to_csv(OUT / "turnover.csv", index=False, float_format="%.12g")
    receipts().to_csv(WORK / "turnover_receipts.csv", index=False)
    return t


def lagged(s, query, lag=1, stale=9):
    """Latest observation whose availability lag fits the time budget."""
    s = s.dropna()
    if s.empty:
        return np.full(query.shape, np.nan), np.full(query.shape, MISSING)
    t = days(s.index)
    assert (np.diff(t) > 0).all()
    ix = t.searchsorted(query - lag, side="right") - 1
    ok = (ix >= 0) & ((query - t[ix]) <= stale)
    return np.where(ok, s.values[ix], np.nan), np.where(ok, t[ix], MISSING)


def conversions(ccy, ref, cut):
    if ccy == "USD":
        return np.ones(cut.shape), np.full(cut.shape, -1), np.zeros(cut.shape, "i1")
    val = np.full(cut.shape, np.nan)
    t = np.full(cut.shape, MISSING)
    via = np.zeros(cut.shape, "i1")
    series = []
    if (CACHE / (ccy + ".parquet")).exists():
        series.append((load(ccy).close, 1, 9, 1))
    for key, delay, stale, src in (("ecb", 1, 9, 2), ("fed", 8, 15, 3)):
        if ccy in ref[key]:
            series.append((ref[key][ccy], delay, stale, src))
    for s, lag, stale, src in series:
        rate, day = lagged(s, cut, lag, stale)
        take = day > t
        val[take], t[take], via[take] = rate[take], day[take], src
    return val, t, via


def scale(d, entries, table):
    """Display ratio and a distinct fully prior ratio per entry (N × K).

    The display ratios use the prior economic day's information for markets and
    all disclosed amounts. Never send a hindsight amount to the size tests.
    """
    reference = {k: load(k) for k in ["fed", "ecb"]}
    econ = days(d.date)
    snap = int(days(CUT)) + 1
    cut = np.column_stack([np.minimum(econ, snap), entries])
    cut[d.date.gt(ASOF).values, 0] = snap
    cut = np.minimum(cut, snap)
    shape = cut.shape

    def num(k):
        return pd.to_numeric(d[k], errors="coerce").to_numpy(float, na_value=np.nan)

    original = num("amount")
    owned = num("foreign_share")
    amount = np.broadcast_to(original[:, None], shape).copy()
    released = known(d.amount_known)[:, None] < cut
    # APF allocation is published after bidding. Substitute the announced cap
    # only if separately verified at the particular entry.
    plan = num("planned_amount")[:, None]
    use_plan = (known(d.planned_known)[:, None] < cut) & (plan > 0) & ~released
    use_plan[:, 0] = False
    amount = np.where(use_plan, plan, amount)
    eligible = released | use_plan
    eligible[:, 0] = True
    unit = (d.unit).to_numpy()
    fx = d.asset_class.eq("fx").to_numpy()
    owned_ok = (d.scale_basis.eq("gross").to_numpy() & np.isfinite(owned)) & fx
    amount[owned_ok] *= owned[owned_ok, None]
    strict = fx & (owned_ok | d.scale_basis.isin(["programme", "estimate", "foreign"]).to_numpy())
    val = np.full(shape, np.nan)
    den = np.full(shape, np.nan)
    avail = np.full(shape, MISSING, dtype="i4")
    code = np.full(len(d), "", dtype=object)
    conv_day = np.full(len(d), MISSING, dtype="i4")
    conv_kind = np.zeros(len(d), dtype="i1")
    for (asset, c), ix in d.groupby(["asset_class", "ccy"]).indices.items():
        if asset not in ("fx", "bond"):
            continue
        base = "CNY" if c == "CNH" else c
        rows = table[(table.asset_class == asset) & (table.ccy == base)]
        if rows.empty:
            continue
        times = days(rows.available_by)
        i = times.searchsorted(cut[ix]) - 1
        den[ix] = np.where(i < 0, np.nan, rows.average_day.values[i])
        code[ix] = np.where(i[:, 0] < 0, "", rows.denominator_id.values[i[:, 0]])
        avail[ix] = np.where(i < 0, MISSING, times[i])
        if asset == "bond":
            val[ix] = np.where((unit[ix] == c)[:, None], amount[ix], np.nan)
            continue
        for k in set(unit[ix]) - {""}:
            sub = ix[unit[ix] == k]
            factor, t, via = conversions(k, reference, cut[sub])
            val[sub] = amount[sub] * factor / 1e6
            conv_day[sub], conv_kind[sub] = t[:, 0], via[:, 0]
    for (asset, m), ix in d.groupby(["asset_class", "market"]).indices.items():
        if asset not in ("equity", "commodity") or not m or not np.isfinite(original[ix]).any():
            continue
        if not (CACHE / (m + ".parquet")).exists():
            continue
        x = load(m)
        if x.empty:
            continue
        for u in set(unit[ix]) - {""}:
            loc = ix[unit[ix] == u]
            if (asset, u, m) == ("commodity", "bbl", "WTI"):
                v = x.volume * 1000
                basis = "WTI front volume × 1,000 bbl"
            elif asset == "equity" and u == "shares":
                v = x.volume
                basis = "shares"
            elif (
                asset == "equity"
                and u in ("IDR", "JPY", "TWD", "USD", "KRW", "HKD", "CAD", "EUR")
                and not m.endswith(".L")
            ):
                v = x.volume * x.close
                basis = "close × shares in " + u
            else:
                continue
            # A stale or incomplete trailing window remains missing.
            mean = v.where(v > 0).rolling(21, min_periods=21).mean()
            dv, dt = lagged(mean, cut[loc], 1, 7)
            last, _ = lagged(pd.Series(days(x.index), index=x.index), cut[loc], 1, 7)
            ok = (last == dt) & (dv > 0)
            val[loc] = amount[loc]
            den[loc] = np.where(ok, dv, np.nan)
            avail[loc] = np.where(ok, dt, MISSING)
            code[loc] = np.where(ok[:, 0], m + " | 21 prior " + basis, "")
    multiple = np.divide(val, den, out=np.full(shape, np.nan), where=(den > 0) & eligible)
    multiple[d.family.eq("funding").to_numpy() | d.origin.eq("auctions_loans").to_numpy()] = np.nan
    size = multiple[:, 1:].copy()
    ceiling = np.where((fx & ~strict)[:, None], size, np.nan)
    size[(d.scale_basis.eq("none").to_numpy()[:, None] & ~use_plan[:, 1:])] = np.nan
    size[fx & ~strict] = np.nan
    size[(entries <= 0) | ~(size > 0)] = np.nan
    info = pd.DataFrame(
        dict(
            turnover_multiple=multiple[:, 0],
            denominator_id=code,
            turnover_date=iso(avail[:, 0]),
            fx_conversion_date=iso(conv_day),
            conversion_source=np.array(["", "NY17", "ECB", "H10 delayed"])[conv_kind],
            fx_usd_m=np.where(fx, val[:, 0], np.nan),
            size_population=np.where(
                fx,
                np.where(strict, "foreign or programme", "gross ceiling"),
                np.where(
                    d.asset_class == "bond",
                    "issuer principal or cap",
                    np.where(d.asset_class == "equity", "issuer shares or cap", "barrels"),
                ),
            ),
            known_at_outset=(known(d.amount_known) < cut[:, 0]) & np.isfinite(multiple[:, 0]),
        )
    )
    info.loc[info.turnover_multiple.isna(), "size_population"] = ""
    info["size_bucket"] = np.where(bins(multiple[:, 0]) >= 0, np.array(LABELS)[bins(multiple[:, 0])], "")
    return info, size, ceiling
