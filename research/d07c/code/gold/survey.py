"""Align each SPF forecast vintage to both H.15 marks used to classify an entry."""
from datetime import datetime
import re
import warnings
from zipfile import ZipFile

import numpy as np
import pandas as pd

from i03 import market_gold
from inputs import CACHE, RAW, save
from t11 import DAY, april, marks, prior


def nominal_history():
    """D07b H.15 reader, retaining the earlier years as well as the TIPS overlap."""
    block = ZipFile(CACHE / "h15.zip").read("H15_data.xml")
    block = block.split(b'SERIES_NAME="RIFLGFCY10_N.B"', 1)[1].split(b"</kf:Series>", 1)[0]
    pairs = re.findall(rb'OBS_STATUS="A" OBS_VALUE="([-0-9.]+)" TIME_PERIOD="([0-9-]+)"', block)
    series = pd.Series({pd.Timestamp(day.decode()): float(v) for v, day in pairs}).sort_index()
    assert series.index.is_unique and len(pairs) == len(series)
    pd.testing.assert_series_equal(series.loc["1974":"2022"], market_gold.nominal())
    return series


def survey_dates():
    """Missing archival release dates stay missing. 1990Q2 was retrospective."""
    rows = {}
    for line in (RAW / "spf_release_dates.txt").read_text().splitlines():
        match = re.match(r"^\s*(\d{4})?\s*Q([1234])\s+\S+\s+(\d+/\d+/\d+)", line)
        if match:
            y, q, dt = match.groups()
            if y:
                year = y
            key = pd.Period(f"{year}Q{q}")
            assert key not in rows
            rows[key] = pd.Timestamp(datetime.strptime(dt, "%m/%d/%y"))
    dates = pd.Series(rows)
    assert dates.index.equals(pd.period_range("1990Q2", "2026Q3", freq="Q"))
    assert dates.loc["1990Q2"] == dates.loc["1990Q3"] == pd.Timestamp("1990-08-31")
    return dates


def vintages():
    """Forecasts within each edition avoid ratios across different index bases."""
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", "Cannot parse header or footer", UserWarning)
        sheets = pd.read_excel(RAW / "spf_medianLevel.xlsx", sheet_name=["PGDP", "CPI10"])
    table = sheets["PGDP"].merge(sheets["CPI10"], on=["YEAR", "QUARTER"], validate="one_to_one")
    table.index = pd.PeriodIndex.from_fields(year=table.YEAR, quarter=table.QUARTER, freq="Q")
    assert table.index.equals(pd.period_range("1968Q4", "2026Q3", freq="Q"))
    assert table[["PGDP1", "PGDP2", "PGDP5", "PGDP6", "CPI10"]].min().min() > 0
    table["released"] = survey_dates()
    table["lagged"] = table.index.to_timestamp(how="end").normalize() + 63 * DAY
    table["lagged"] = table[["lagged", "released"]].max(axis=1)
    table["pgdp"] = 100 * (table.PGDP6 / table.PGDP2 - 1)
    table["early"] = 100 * (table.PGDP5 / table.PGDP1 - 1)
    assert table.loc["1975":, "pgdp"].notna().all()
    assert table.CPI10.first_valid_index() == pd.Period("1991Q4")
    # Separate Philadelphia Fed workbook from a different archive. Verify every
    # historical quarter to its published four decimals, not just our annual anchors.
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", "Cannot parse header or footer", UserWarning)
        cross = pd.read_excel(RAW / "Inflation.xlsx", sheet_name="INFLATION")
    cross.index = pd.PeriodIndex.from_fields(year=cross.YEAR, quarter=cross.QUARTER, freq="Q")
    np.testing.assert_allclose(table.loc["1975":"1999", "pgdp"], cross.loc["1975":"1999", "INFPGDP1YR"],
                               atol=.00005, rtol=0)
    return table


def snapshot(edition, cutoff, field):
    clock = "released" if field == "CPI10" else "lagged"
    latest = edition[edition[clock].le(cutoff) & edition[field].notna()].iloc[-1]
    assert latest[clock] <= cutoff and (cutoff - latest[clock]).days < 110
    if field == "CPI10":
        return {"edition": str(latest.name), "released": latest.released, "pct": latest[field]}
    a, b = ("PGDP2", "PGDP6") if field == "pgdp" else ("PGDP1", "PGDP5")
    return {"edition": str(latest.name), "released": latest.released, "usable": latest.lagged,
            "from": latest[a], "to": latest[b], "pct": latest[field]}


def earlier(panels, chain):
    h15 = nominal_history()
    vint = vintages()
    pm = panels["LondonPM"]
    fee = market_gold.round_trip()
    rows = []
    for year in range(1969, 2026):
        entry, mid, exit_ = marks(pm if year < 2000 else panels["Gold"], year, 12)
        rates = prior(h15, entry - DAY)
        base, end = rates["real63_date"], rates["real_date"]
        row = dict(year=year, entry=entry, exit=exit_, base=base, end=end, nominal_start=h15.at[base],
                   nominal_end=h15.at[end], nominal_bp63=rates["real63_bp"])
        field = "pgdp" if year >= 1975 else "early"
        row["ratio"] = "PGDP6/PGDP2" if year >= 1975 else "PGDP5/PGDP1"
        for label, day in [("start", base), ("end", end)]:
            vintage = snapshot(vint, day, field)
            assert vintage["edition"] == f"{year}Q{2 if label == 'start' else 3}"
            row.update({f"pg_{label}_{k}": v for k, v in vintage.items()})
            if year >= 1992:
                survey = snapshot(vint, day, "CPI10")
                assert survey["edition"] == f"{year}Q{3 if label == 'start' else 4}"
                row.update({f"cpi10_{label}_{k}": v for k, v in survey.items()})
        for key in ("pg", "cpi10"):
            if f"{key}_start_pct" in row:
                change = row[f"{key}_end_pct"] - row[f"{key}_start_pct"]
                row[f"{key}_bp63"] = round(row["nominal_bp63"] - 100 * change, 7)
        if year >= 1999:
            real = prior(panels["US10R"], entry - DAY)
            row.update(tips_base=real["real63_date"], tips_end=real["real_date"],
                       tips_bp63=real["real63_bp"], pg_agree=(row["pg_bp63"] > 0) == (real["real63_bp"] > 0),
                       cpi10_agree=(row["cpi10_bp63"] > 0) == (real["real63_bp"] > 0))
        if year < 2000:
            first, last = pm.at[entry], pm.at[exit_]
            row.update(pm_entry=first, pm_exit=last, pm_cost_pct=100 * fee / first,
                       pm_net_pct=100 * ((last - fee) / first - 1))
            if year >= 1975:
                try:
                    values, hour, contract = april(chain, year, (entry, mid, exit_))
                except ValueError as exc:
                    if not str(exc).startswith("No complete April triplet"):
                        raise
                else:
                    row.update(april_file_hour=hour, contract=contract,
                               april_entry=values[0], april_exit=values[2],
                               april_net_pct=100 * ((values[2] - fee) / values[0] - 1))
        rows.append(row)
    result = pd.DataFrame(rows)
    save(result, "survey.csv.gz")
    return result


def longer_checks(surveys):
    """Supplemental 5–10y and 10y proxies. Preserve coverage failures and never fill new vintages."""
    from grid import register

    source = pd.read_csv(RAW / "michigan_inflation_expectations.csv")
    source.index = pd.to_datetime(source.Month + " " + source.YYYY.astype(str), format="%B %Y")
    source.index = source.index + pd.offsets.MonthEnd()
    m = source.PX5_MD.dropna().sort_index()
    assert m.index.is_unique and m.index[0] == pd.Timestamp("1979-02-28")
    assert "PX5_MD" in (RAW / "michigan_transform.py").read_text()
    # Use only the workbook text and columns. No downloaded code is executed.
    with ZipFile(RAW / "Additional-CPIE10.xlsx") as book:
        text = book.read("xl/drawings/drawing1.xml").decode()
        assert "March and October" in text and "GNP deflator" in text and "1983:4" in text
    blue = pd.read_excel(RAW / "Additional-CPIE10.xlsx", header=13, index_col="Survey Date")["Blue Chip"]
    assert blue.loc["1979:4":"1991:3"].notna().sum() == 24
    rows = []
    for row in surveys[surveys.year >= 1979].itertuples():
        record = dict(year=row.year, base=row.base, end=row.end, nominal_bp63=row.nominal_bp63,
                      pm_net_pct=row.pm_net_pct, tips_bp63=row.tips_bp63)
        for name, cutoff in [("start", row.base), ("end", row.end)]:
            month = m.index.asof(cutoff - 31 * DAY)
            age = (cutoff - month).days
            record.update({f"mi_{name}": month, f"mi_{name}_age": age, f"mi_{name}_pct": m.at[month]})
        stale = max(record["mi_start_age"], record["mi_end_age"]) > 120
        same = record["mi_start"] == record["mi_end"]
        record["mi_status"] = "stale" if stale else "repeated month" if same else "available"
        if not (stale or same):
            change = record["mi_end_pct"] - record["mi_start_pct"]
            record["mi_bp63"] = round(row.nominal_bp63 - 100 * change, 7)
            if row.year >= 1999:
                record["mi_agree"] = (record["mi_bp63"] > 0) == (row.tips_bp63 > 0)

        early = 1980 <= row.year <= 1982
        if early or 1984 <= row.year <= 1990:
            start = pd.Timestamp(row.year, 6, 30) + 63 * DAY if early else pd.Timestamp(row.year, 3, 31) + 31 * DAY
            end = pd.Timestamp(row.year, 10, 31) + 31 * DAY
            assert start <= row.base < end <= row.end
            initial = blue.at[f"{row.year}:{2 if early else 1}"]
            final = blue.at[f"{row.year}:4"]
            assert np.isfinite([initial, final]).all()
            record.update(bc_status="GNP" if early else "CPI", bc_start_usable=start, bc_end_usable=end,
                          bc_start_pct=initial, bc_end_pct=final,
                          bc_bp63=round(row.nominal_bp63 - 100 * (final-initial), 7))
        else:
            record["bc_status"] = {1979: "missing base", 1983: "concept change",
                                   1991: "missing end"}.get(row.year, "outside period")
        rows.append(record)
    evidence = pd.DataFrame(rows)
    save(evidence, "long_surveys.csv")
    registers = []
    for name, column, subset in [
        ("mi", "mi_bp63", evidence[evidence.mi_status.eq("available") & evidence.year.le(1999)]),
        ("bc_gnp", "bc_bp63", evidence[evidence.bc_status.eq("GNP")]),
        ("bc_cpi", "bc_bp63", evidence[evidence.bc_status.eq("CPI")]),
    ]:
        for tag, mask in [("up", subset[column] > 0), ("other", subset[column] <= 0),
                          ("all", subset[column].notna())]:
            group = subset[mask]
            registers.append(register(f"gold_pre_{name}_{tag}", "supplement", "LondonPM", group.year,
                                      group.pm_net_pct, pre=True, comparison=tag))
    return registers
