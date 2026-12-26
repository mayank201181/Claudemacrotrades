"""Build source-checked prefixes for research only. Nothing here feeds the dashboard."""
import argparse
from collections import defaultdict
import csv
import datetime as dt
import io
import json
from pathlib import Path

from asiaflows import context
from . import fetch as f
from .fetch import number, require

HERE = Path(__file__).parent
GITHUB = "https://raw.githubusercontent.com/"
ARCHIVES = {
    "KRX": GITHUB + "yongsoo-choi0214/stock-dashboard/a2c29e9d7eed957bf306522eb2fd70be3fe2a5ed/data/flows.parquet",
    "KRX-check": GITHUB + "jungrlee/krw-fx-monitor/062b41ce90fd8f55dcdd0cb25a618484d591b5b9/data/cache_krx_foreign_daily.csv",
    "TW-old": GITHUB + "raylia529/market-indicators-dashboard/63f6b4c22d712d1af98315a0429ba73b6bccfee9/data/taiwan-foreign-investor-net-buying.csv",
    "TW-ex": GITHUB + "TrieKai/ptt-indicator/b95660b0f605da3e6a7699ab9425b48ce1956269/data/foreign_inst.csv",
    "TW-all": GITHUB + "wayne1204/tw-stock-flow/4fe94cd6772549a3c2ba57e799194cde35656c2a/web/data/taiex-daily.json",
    "IN-equity": GITHUB + "thandav27/nse-fpi-flows/72e28aa442299065619806dbea36d77ab714c274/data/fpi_equity_daily.csv",
    "IN-debt": GITHUB + "vrushank15/FII_Dashboard/5d1adf8604680352d82f16519583008a1dcbae75/data/nsdl_actual.csv",
}
# Use state units. KRX raw amounts are KRW, its state equivalents in KRW 100 mn.
KOREA = {
    "kr_foreign_kospi": ("kospi", "외국인합계", "foreign", "2005-01-03", 0.02),
    "kr_foreign_kosdaq": ("kosdaq", "외국인합계", "foreign", "2005-01-03", 0.02),
    "kr_retail_kospi": ("kospi", "개인", "personal", "2009-03-23", 0.01),
    "kr_inst_kospi": ("kospi", "기관합계", "institutional", "2009-03-23", 0.08),
}
TW, EQUITY, DEBT = "tw_foreign", "in_fpi_equity", "in_fpi_debt"


def observation(key, known, value, source):
    trade = context.trade_day(known) if key in (EQUITY, DEBT) else known
    return dict(id=key, date=trade, known=known, value=round(number(value), 8), source=source)


def unique(table, key, value):
    require(key not in table, f"duplicate source day {key}")
    table[key] = value


def compare(audit, key, source, reference, unit, deltas, tolerance, exceptions=()):
    """Deltas are in the unit named here. No tolerance inferred from returns."""
    bad = sorted(d for d, v in deltas.items() if abs(v) > tolerance + 1e-8)
    require(deltas and bad == list(exceptions), f"overlap check {key}, {source}: {bad[:5]}")
    audit.append(dict(id=key, source=source, reference=reference, unit=unit, first=min(deltas),
                      last=max(deltas), n=len(deltas), max_abs_difference=round(max(map(abs, deltas.values())), 8),
                      tolerance=tolerance, exceptions="|".join(bad)))


def krx_table(rows):
    boards = {"kospi": defaultdict(dict), "kosdaq": defaultdict(dict)}
    for r in rows:
        d = r["date"].date().isoformat()
        if d >= "2025-03-04":  # NXT enters state coverage. Stop the overlap before that date.
            continue
        cell = boards[r["market"].lower()][d]
        unique(cell, r["investor"], number(r["net_value"]))
    for board, data in boards.items():
        for d, r in data.items():
            require(set(r) == {"개인", "기관합계", "기타법인", "외국인합계"} and sum(r.values()) == 0,
                    f"incomplete or unbalanced KRX categories {board} {d}")
    require(boards["kosdaq"].keys() == boards["kospi"].keys(), "KRX dates differ")
    return boards


def korean(files, raw, audit):
    import pyarrow.parquet as pq

    boards = krx_table(pq.read_table(io.BytesIO(files["KRX"])).to_pylist())
    other = {}
    for r in f.csv_rows(files["KRX-check"]):
        unique(other, r["date"], r)
    for key, (board, category, field, start, tolerance) in KOREA.items():
        data = boards[board]
        state = raw[board]
        stop = min(state)
        shared = {d for d in state if d < "2025-03-04"}
        require(shared == {d for d in data if d >= stop}, "KRX state overlap dates")
        compare(audit, key, "KRX", "state pre-NXT", "KRW 100 mn",
                {d: data[d][category] / 1e8 - number(state[d][field]) for d in shared}, tolerance)
        prefix = {d: r[category] for d, r in data.items() if start <= d < stop}
        if field == "foreign":
            require(set(prefix) == {d for d in other if start <= d < stop}, "KRX cross-check dates")
            compare(audit, key, "KRX", "KRX-check", "KRW",
                    {d: v - round(1e9 * number(other[d][board])) for d, v in prefix.items()}, 0)
        else:
            # The earlier history displays a flat, unseparated corporate series.
            require(min(d for d in data if data[d]["기타법인"] != 0) == start, "KRX scheme change")
        for d, value in prefix.items():
            yield observation(key, d, value / 1e8, "KRX")


def tw_source(day):
    if day < "2013-01":
        return "TW-old", 500
    if day < "2018-01":
        return "TW-ex", 0
    return "TW-all", 500_000


def taiwan(files, state, monthly, audit, checks):
    tables = {"TW-old": {}, "TW-ex": {}, "TW-all": {}}
    for key, field, scale in (("TW-old", "value", 1e6), ("TW-ex", "foreign_net", 1)):
        for row in f.csv_rows(files[key]):
            unique(tables[key], row["date"], round(number(row[field]) * scale))
    for row in json.loads(files["TW-all"]):
        # Only the foreign total enters the panel. Ignore all price fields.
        unique(tables["TW-all"], row["date"], round(number(row["foreignNetYi"]) * 1e8))
    old, ex, gross = (tables[k] for k in ("TW-old", "TW-ex", "TW-all"))
    for key, series in tables.items():
        first, last = min(series), max(series)
        require(set(series) == {d for d in old if first <= d <= last}, f"TWSE dates {key}")
    require(set(state) <= set(ex), "TWSE state dates")
    compare(audit, TW, "TW-old", "TW-ex", "TWD", {d: old[d] - v for d, v in ex.items()}, 500)
    compare(audit, TW, "TW-ex", "state less foreign dealers", "TWD",
            {d: ex[d] - (r["foreign"] - r["foreign_dealers"]) for d, r in state.items()}, 0)
    # The rounded archive disagrees with a single later state day. That archive
    # contributes only 2018–23, which is checked against BFI82U month by month.
    compare(audit, TW, "TW-all", "state", "TWD",
            {d: gross[d] - state[d]["foreign"] for d in set(gross) & set(state)},
            500_000, ("2026-11-20",))
    by_month = defaultdict(list)
    stop = min(state)
    for d in sorted(old):
        if "2004-05" <= d < stop:
            src, _ = tw_source(d)
            by_month[d[:7]].append(tables[src][d])
            yield observation(TW, d, tables[src][d], src)
    for m in f.months("2004-05", "2023-12"):
        rows = by_month[m]
        require(rows, f"missing TWSE month {m}")
        _, tolerance = tw_source(m)
        delta = sum(rows) - round(monthly["tw_foreign_monthly", m] * 1e6)
        checks.append(f.check_record(TW, m, len(rows), delta, "TWD", tolerance * len(rows)))


def twse_spots(rows, state, audit, read):
    """Validate source transitions and two report discrepancies directly."""
    history = {r["date"]: r["value"] for r in rows if r["id"] == TW}
    groups = defaultdict(dict)
    dates = ("2004-05-03", "2013-01-02", "2017-12-29", "2018-01-02",
             "2020-12-30", "2020-12-31", "2023-12-29", "2026-11-20")
    for d in dates:
        code = d.replace("-", "")
        doc = json.loads(read("BFI82U-" + d, f.TWSE_DAY.format(code)))
        require(doc.get("stat") == "OK" and doc.get("date") == code
                and doc.get("fields") == ["Item", "Total Buy", "Total Sell", "Difference"]
                and doc.get("hints") == "(NT$)", f"TWSE daily date, scope or units {d}")
        if d in state:
            key, value = ("state", 0), state[d]["foreign"]
        else:
            key, value = tw_source(d), history[d]
        groups[key][d] = value - f.twse_net(doc, d)
    for (src, tolerance), deltas in groups.items():
        compare(audit, TW, src, "BFI82U daily", "TWD", deltas, tolerance)


def checked_net(day, purchase, sale, local, usd, tolerance=0.011, rate=None):
    purchase, sale, local, usd = map(number, (purchase, sale, local, usd))
    require(min(purchase, sale) >= 0 and abs(purchase - sale - local) <= tolerance
            and local * usd >= 0, f"FPI purchases less sales {day}")
    if rate is not None:
        require(number(rate) > 0 and abs(local * 10 / number(rate) - usd) <= 0.02, f"FPI FX {day}")
    return local, usd


def early_equity(data):
    out = {}
    for r in f.csv_rows(data):
        d = dt.datetime.strptime(r["reporting_date"], "%d-%b-%Y").date().isoformat()
        if d < "2010":
            continue
        legs = []
        for route in ("Equity_Stock_Exchange_", "Equity_Primary_market_and_others_"):
            legs.append(checked_net(d, r[route + "Gross_Purchases_Rs_Crore"],
                                    r[route + "Gross_Sales_Rs_Crore"],
                                    r[route + "Net_Investment_Rs_Crore"],
                                    r[route + "Net_Investment_USD_million"], tolerance=0.101))
        # Ignore the transcription's debt and hybrid fields altogether.
        unique(out, d, tuple(map(sum, zip(*legs))))
    return out


def daily_debt(data, equity, audit):
    by_date = defaultdict(dict)
    required = {"Debt-General Limit", "Debt-VRR"}
    allowed = required | {"Debt-FAR"}
    for row in f.csv_rows(data):
        cat = row["category"]
        if row["route"] != "Sub-total" or cat not in allowed | {"Equity"}:
            continue
        d = row["date"]
        require(row["source"] in ("CDSL", "NSDL"), "FPI source")
        amounts = checked_net(d, row["gross_purchase"], row["gross_sales"],
                              row["net_rs_crore"], row["net_usd_million"], rate=row["rate"])
        unique(by_date[d], cat, amounts)
    require(set(by_date) == {d for d in equity if d >= "2021-04-05"}, "NSDL debt dates")
    out = {}
    for d, cats in by_date.items():
        require(required | {"Equity"} <= set(cats), f"missing NSDL route {d}")
        if d >= "2024-09":
            require("Debt-FAR" in cats, f"missing FAR {d}")
        if d < "2024-09" and "Debt-FAR" in cats:
            require(cats["Debt-FAR"] == (0, 0), f"unexpected pre-split FAR {d}")
        out[d] = tuple(map(sum, zip(*(cats[k] for k in sorted(cats) if k in allowed))))
    compare(audit, EQUITY, "IN-debt equity subtotal", "IN-equity", "USD mn",
            {d: cats["Equity"][1] - equity[d][1] for d, cats in by_date.items()}, 0.02)
    return out


def india(files, state, monthly, audit, checks):
    early = early_equity(files["NSDL-layout"])
    later = {}
    for row in f.csv_rows(files["IN-equity"]):
        d = row["report_date"]
        unique(later, d, checked_net(d, row["buy_cr"], row["sell_cr"], row["net_cr"], row["net_usd_mn"]))
    shared = {d for d in early if d >= "2017"}
    last = max(early)
    require(shared == {d for d in later if d <= last}, "NSDL early overlap dates")
    compare(audit, EQUITY, "NSDL-layout", "IN-equity", "USD mn",
            {d: early[d][1] - later[d][1] for d in shared}, 0.02)
    debt = daily_debt(files["IN-debt"], later, audit)
    combined = {d: x for d, x in early.items() if d < "2017"}
    combined.update(later)
    for key, series, field, start, tag in ((EQUITY, combined, "equity", "2010-01", "IN-equity"),
                                           (DEBT, debt, "debt", "2021-04", "IN-debt")):
        stop = min(state)
        require(set(state) == {d for d in series if d >= stop}, "NSDL state overlap dates")
        require(all(row.get("nsdl_v2") is True for row in state.values()), "NSDL legacy state rows")
        compare(audit, key, tag, "state", "USD mn",
                {d: series[d][1] - row[field] for d, row in state.items()}, 0.02)
        totals = defaultdict(list)
        for d, (local, usd) in sorted(series.items()):
            if d < stop:
                totals[d[:7]].append(local)
                yield observation(key, d, usd, "NSDL-layout" if d < "2017" else tag)
        for m in f.months(start, "2023-12"):
            rows = totals[m]
            require(rows, f"missing NSDL reports {m}")
            delta = sum(rows) - monthly[key + "_monthly", m] / 10
            if key == DEBT:  # General and VRR in the prefix, FAR separately reported later.
                tolerance = 1 + 0.01 * len(rows)
            else:
                tolerance = 0.5 + (0.5 if m < "2017" else 0.005) * len(rows)
            checks.append(f.check_record(key, m, len(rows), delta, "INR crore", tolerance))


def twse_dates(doc, month):
    """Use only the date column of the TWSE session list."""
    end = f.month_end(month).strftime("%Y%m%d")
    require(doc.get("stat") == "OK" and doc.get("date") == end
            and doc.get("title", "").startswith(month.replace("-", "/") + " ")
            and doc.get("fields", [])[:1] == ["Date"], f"TWSE trading record {month}")
    dates = [dt.datetime.strptime(r[0], "%Y/%m/%d").date().isoformat() for r in doc["data"]]
    require(dates and dates == sorted(set(dates)) and all(d.startswith(month) for d in dates),
            f"TWSE trading dates {month}")
    return set(dates)


def calendar_gaps(rows, raw, read):
    """No zero filling. Record trading sessions lacking a distinct report."""
    for key in sorted({row["id"] for row in rows}):
        subset = [row for row in rows if row["id"] == key]
        dates = {row["date"] for row in subset}
        require(len(dates) == len(subset), f"multiple reports mapped to a single {key} session")
        if key in KOREA:
            calendar, stop = "XKRX", min(raw[KOREA[key][0]])
        elif key == TW:
            calendar, stop = "XTAI", min(raw["twse"])
        else:
            calendar, stop = "XNSE", context.trade_day(min(raw["nsdl"]))
        require(max(dates) < stop, f"prefix overlaps the state {key}")
        day = dt.date.fromisoformat(min(dates))
        expected = set()
        while day.isoformat() < stop:
            if context._open(day, calendar):
                expected.add(day.isoformat())
            day += dt.timedelta(days=1)
        official = {}
        for d in sorted(dates ^ expected):
            require(calendar != "XKRX", f"KRX date discrepancy {d}")
            if calendar == "XNSE":
                require(d not in dates, f"report mapped outside XNSE {d}")
                kind, evidence = "missing_report", "XNSE prior session"
            else:
                m = d[:7]
                evidence = "FMTQIK-" + m
                if m not in official:
                    end = f.month_end(m).strftime("%Y%m%d")
                    page = read(evidence, f.TWSE_SESSIONS.format(end))
                    official[m] = twse_dates(json.loads(page), m)
                    require({t for t in dates if t.startswith(m)} <= official[m],
                            f"flow on a non-trading day {m}")
                if d not in official[m]:
                    kind = "verified_closed"
                else:
                    kind = "verified_open" if d in dates else "absent_from_mirror"
            yield dict(id=key, date=d, kind=kind, evidence=evidence)


def build(work, state_file, offline=False, verify=False):
    # Rebuild before reconciliation. Verify the actual bytes of the monthly
    # sources and state even if the derived monthly output is already present.
    f.build(work, state_file, offline, HERE / "receipts.csv" if verify else None)
    raw = json.loads(state_file.read_bytes())["raw"]
    monthly = {}
    with (work / "series.csv").open(encoding="utf-8") as stream:
        for r in csv.DictReader(stream):
            unique(monthly, (r["id"], r["period"]), number(r["flow"]))
    receipts = []
    files = {"NSDL-layout": f.download(work, f.ARCHIVES["NSDL-layout"], True)[0]}

    def read(key, url):
        data, info = f.download(work, url, offline)
        receipts.append(dict(id=key, url=info["url"], sha256=info["sha256"],
                             captured_utc=info["fetched_utc"], clock="fetch"))
        return data

    files.update({key: read(key, url) for key, url in ARCHIVES.items()})
    audit, checks = [], []
    rows = list(korean(files, raw, audit))
    rows.extend(taiwan(files, raw["twse"], monthly, audit, checks))
    rows.extend(india(files, raw["nsdl"], monthly, audit, checks))
    require(set(r["id"] for r in rows) == {*KOREA, TW, EQUITY, DEBT}, "missing prefix")
    gaps = list(calendar_gaps(rows, raw, read))
    twse_spots(rows, raw["twse"], audit, read)
    if verify:
        f.verify(receipts, HERE / "extension_receipts.csv")
    f.write_csv(work / "extension_receipts.csv", receipts)
    f.write_csv(work / "extension_overlap.csv", audit)
    f.write_csv(work / "extension_checks.csv", checks)
    f.write_csv(work / "extension_calendar.csv", gaps)
    f.write_csv(work / "extensions.csv", sorted(rows, key=lambda r: (r["id"], r["date"])))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, default=Path("/workspace/scratch/c31/monthly"))
    parser.add_argument("--state", type=Path, help="asiaflows_state.json, default one directory above --work")
    parser.add_argument("--offline", action="store_true", help="require all cached public captures")
    parser.add_argument("--verify", action="store_true", help="compare content with committed receipts")
    args = parser.parse_args()
    build(args.work, args.state or args.work.parent / "asiaflows_state.json", args.offline, args.verify)
