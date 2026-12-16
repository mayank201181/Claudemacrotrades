"""Alt data tab: holiday comparator, comparison maths, desk pack parsing, desk health. No network."""
import datetime as dt
import importlib.util
import os
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from altdata import core  # noqa: E402
from altdata.build import ordinal_pct, read  # noqa: E402
from altdata.holidays import comparator, easter  # noqa: E402

D = dt.date


def test_comparator_holidays_and_plain_days():
    assert comparator(D(2026, 12, 8)) == (D(2025, 12, 9), None)            # Tuesday vs Tuesday
    assert comparator(D(2026, 12, 24)) == (D(2025, 12, 24), "Christmas")   # Christmas Eve vs Christmas Eve
    assert comparator(D(2027, 1, 1)) == (D(2026, 1, 1), "Christmas")       # New Year sits in last year's window
    assert comparator(D(2026, 11, 29)) == (D(2025, 11, 30), "Thanksgiving")  # Sunday after vs Sunday after
    assert comparator(D(2026, 4, 5)) == (D(2025, 4, 20), "Easter")
    assert easter(2019) == D(2019, 4, 21) and easter(2026) == D(2026, 4, 5)
    c, _ = comparator(D(2026, 12, 8), 7)  # several years back: same weekday nearest the calendar date
    assert c.weekday() == D(2026, 12, 8).weekday() and abs((c - D(2019, 12, 8)).days) <= 3


def test_aemo_daily_boundaries_and_validation():
    from pathlib import Path
    import pytest
    from altdata.sources import aemo

    # Synthetic settlement intervals. Midnight is the prior day's final interval.
    raw = (Path(__file__).parent / "fixtures" / "aemo_nsw.csv").read_text()
    september = D(2021, 9, 1)
    assert aemo.parse(raw, september).to_dict() == {D(2021, 9, 30): 7024.5}
    assert aemo.parse(raw.rsplit("\n", 2)[0], september).empty
    for corrupt in (raw + raw.splitlines()[1], raw.replace("NSW1", "QLD1", 1),
                    raw.replace("TRADE", "FORECAST", 1), raw.replace("7001", "NaN", 1),
                    raw.replace("00:30", "00:32", 1), raw.replace("7001", "0", 1)):
        with pytest.raises(ValueError):
            aemo.parse(corrupt, september)
    with pytest.raises(ValueError):
        aemo.parse(raw, D(2021, 10, 1))

    stamps = pd.date_range("2021-10-01 00:05", periods=288, freq="5min")
    sample = raw.splitlines()[0] + "\n" + "".join(
        f"NSW1,{t:%Y/%m/%d %H:%M:%S},7500,-2,TRADE\n" for t in stamps)
    assert aemo.parse(sample, D(2021, 10, 1)).to_dict() == {D(2021, 10, 1): 7500.0}
    assert aemo.pct_start(D(2026, 12, 16)) == D(2024, 1, 1)


def test_nsw_power_holidays():
    from altdata.holidays import NSW
    for now, then, name in (
        (D(2026, 1, 26), D(2025, 1, 27), "Australia Day"),
        (D(2026, 1, 1), D(2025, 1, 1), "Christmas / New Year"),
        (D(2026, 4, 3), D(2025, 4, 18), "Easter"),
        (D(2026, 4, 25), D(2025, 4, 25), "Anzac Day"),
        (D(2026, 6, 8), D(2025, 6, 9), "King's Birthday"),
        (D(2026, 10, 5), D(2025, 10, 6), "Labour Day"),
        (D(2026, 11, 26), D(2025, 11, 27), None),
    ):
        assert comparator(now, 1, NSW) == (then, name)


def _synthetic(growth):
    """Weekly pattern x yearly growth, Christmas spike on the 25th: holiday-adjusted YoY must equal the growth."""
    days = pd.date_range("2018-01-01", "2026-12-31").date
    vals = {}
    for d in days:
        base = 2.0e6 * (1 + growth) ** (d.year - 2018) * (1.2 if d.weekday() in (4, 6) else 1.0)
        if d.month == 12 and 20 <= d.day <= 26:
            base *= 1.3
        vals[d] = base
    return pd.Series(vals)


def test_daily_holiday_adjusted_yoy_recovers_growth():
    s = _synthetic(0.03)
    res = core.daily(s[s.index <= D(2026, 12, 24)])
    L = res["latest"]
    assert abs(L["yoy7_adj"] - 0.03) < 1e-9          # holiday-adjusted: clean
    assert abs(L["yoy7"] - 0.03) > 1e-3              # day-aligned: distorted by the shifted Christmas spike
    assert abs(L["yoy91"] - 0.03) < 0.01
    assert L["holiday"] == "Christmas" and L["mtd"]["days"] == 24
    assert res["hist"]["d"][-1] == "2026-12-24"


def test_portwatch_holiday_windows():
    from altdata import holidays as h
    from altdata.registry import SERIES

    for day, prior, window in [
        (D(2026, 11, 3), D(2025, 10, 15), "Diwali"),
        (D(2026, 11, 13), D(2025, 10, 25), "Diwali"),
        (D(2026, 11, 14), D(2025, 11, 15), None),
        (D(2030, 11, 1), D(2029, 11, 2), None),
    ]:
        assert comparator(day, table=h.INDIA) == (prior, window)
    for day in (D(2026, 4, 29), D(2026, 5, 6)):
        assert comparator(day, table=h.JAPAN) == (day.replace(year=2025), "Japan Golden Week")
    assert comparator(D(2026, 5, 7), table=h.JAPAN)[1] is None
    assert comparator(D(2026, 10, 1), table=h.JAPAN)[1] is None
    for iso, table in [("ind", h.INDIA), ("jpn", h.JAPAN), ("chn", h.ASIA)]:
        for flow in ["exp", "imp"]:
            spec = next(p for p in SERIES if p["id"] == f"pw_{flow}_{iso}")
            assert spec["params"]["holidays"] is table


def test_weekly_and_level():
    idx = [D(2010, 1, 1) + dt.timedelta(weeks=i) for i in range(900)]
    s = pd.Series([100.0 * 1.02 ** (i / 52) for i in range(900)], index=idx)
    w = core.weekly(s)["latest"]
    assert abs(w["yoy4"] - 0.02) < 1e-3 and w["seasonal_rank"] == 1
    lv = core.level(s, base=100.0)["latest"]
    assert lv["pct"] >= 99.9 and lv["vs_base"] > 0


def test_ordinal_and_read_never_bare_level():
    assert [ordinal_pct(x) for x in (1, 2, 3, 11, 12, 22, None)] == ["1st pct", "2nd pct", "3rd pct", "11th pct", "12th pct", "22nd pct", "pct n/a"]
    res = core.daily(_synthetic(0.01))
    txt = read(dict(kind="daily"), res)
    assert "YoY" in txt and "holiday-adjusted" in txt


def test_destatis_daily_mileage():
    import io
    from zipfile import ZipFile
    import pytest
    from altdata.sources import destatis

    # Synthetic fragment of 42191-b01. D is raw and F is centred. Only E is valid.
    table = """<worksheet><sheetData>
    <row r="1"><c r="A1" t="s"><v>0</v></c></row><row r="2"/><row r="3"/>
    <row r="4"><c r="A4" t="s"><v>1</v></c><c r="E4" t="s"><v>2</v></c></row>
    <row r="5"><c r="A5"><v>39448</v></c><c r="D5"><v>7</v></c>
    <c r="E5"><v>88.1</v></c><c r="F5"><v>99.2</v></c></row>
    <row r="6"><c r="A6"><v>39449</v></c><c r="E6"><v>95.4</v></c></row>
    <row r="7"><c r="A7" t="s"><v>3</v></c></row></sheetData></worksheet>"""

    def book(fragment):
        b = io.BytesIO()
        with ZipFile(b, "w") as z:
            z.writestr("xl/workbook.xml", '<workbook xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                       '<sheets><sheet name="42191-b01" r:id="id4"/></sheets></workbook>')
            z.writestr("xl/_rels/workbook.xml.rels", '<Relationships><Relationship Id="id4" Target="worksheets/s.xml"/></Relationships>')
            z.writestr("xl/sharedStrings.xml", "<sst><si>Lkw-Maut-Fahrleistungsindex (2021=100)</si><si>Datum</si>"
                       "<si>Kalender- und saisonbereinigt (KSB)</si><si>Ende der Tabelle.</si></sst>")
            z.writestr("xl/worksheets/s.xml", fragment)
        return b.getvalue()

    assert destatis.parse(book(table)).to_dict() == {D(2008, 1, 1): 88.1, D(2008, 1, 2): 95.4}
    for old, bad in [("39449", "39448"), ("39449", "39450"), ("95.4", "nan"), ("88.1", "0"),
                     ('"E4" t="s"><v>2', '"E4" t="s"><v>1')]:
        with pytest.raises(ValueError):
            destatis.parse(book(table.replace(old, bad)))


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


SUMMARY = ("ALT DATA 2026-12-15T04:30Z (built 2026-12-15 SGT) | header\n"
           "tsa | TSA checkpoint throughput (US) | as of 2026-12-13 | max lag 4d | current | 7-day YoY -6.4%\n"
           "jet | Jet fuel (US) | as of n/a | max lag 13d | UNAVAILABLE (HTTPError: 503)\n")


def test_kcs_windows_and_units():
    from pathlib import Path
    import pytest
    from altdata.sources import kcs_flash as source

    text = (Path(__file__).parent / "fixtures/kcs_synthetic.html").read_text(encoding="utf8")
    d = D(2025, 6, 10)
    assert list(source.links(text)) == [d]
    assert source.parse(text, d) == (13511, 11181)
    assert source.parse(text.split("단위:")[0], d) == (13500, 11200)
    with pytest.raises(ValueError):
        source.parse(text, D(2025, 6, 20))
    for original, bad in [("13,511", "310,000"), ("2025.06.11", "2025.05.11"), ("112억", "112만")]:
        with pytest.raises(ValueError):
            source.parse(text.replace(original, bad), d)


def test_kcs_separate_cutoffs(monkeypatch):
    import pytest
    from altdata.sources import kcs_flash as source

    rows = {D(d.year, d.month, day): (day + 1, day + 2)
            for d in pd.date_range("2023-01-01", periods=40, freq="MS") for day in (10, 20)}
    monkeypatch.setattr(source, "_batch", lambda: rows)
    assert source.fetch(10, "export").iloc[-1] == 11
    assert source.fetch(20, "import").iloc[-1] == 22
    rows.pop(D(2024, 3, 10))
    with pytest.raises(ValueError):
        source.fetch(10, "export")


def test_deskpack_recomputes_state():
    dp = _load("scripts/deskpack/deskpack.py", "deskpack_alt")
    dp.get = lambda path, as_json=True, timeout=60: SUMMARY
    out, n, head = dp.alt_data(D(2026, 12, 15))
    assert head == "2026-12-15T04:30Z" and n == 0 and "(current): 7-day YoY -6.4%" in out[0] and "UNAVAILABLE" in out[1]
    out, n, _ = dp.alt_data(D(2026, 12, 19))
    assert n == 1 and "(STALE by 2 days)" in out[0]


def test_bundle_keeps_alt_section(monkeypatch):
    import types
    bundle = _load("scripts/bundle/bundle.py", "bundle_alt")
    fake = types.SimpleNamespace(main=lambda: print("0 INDEX\n\nT TA SUMMARY\nta row\n\nA ALT DATA (x)\n- TSA row\n\nR DESK REFERENCE"))
    monkeypatch.setattr(bundle.importlib.util, "module_from_spec", lambda spec: fake)
    monkeypatch.setattr(bundle.importlib.util, "spec_from_file_location",
                        lambda *a: types.SimpleNamespace(loader=types.SimpleNamespace(exec_module=lambda m: None)))
    out = "\n".join(bundle.deskpack())
    assert "- TSA row" in out and "ta row" not in out


def test_desk_health_alt_tab():
    from scripts import desk_health as h
    now = dt.datetime(2026, 12, 15, 1, 0, tzinfo=dt.timezone.utc)
    doc = dict(built_at="2026-12-14T22:20:00+00:00", errors=[], series=[
        dict(id="tsa", as_of="2026-12-13", max_lag=4), dict(id="jet", as_of="2026-11-20", max_lag=13),
        dict(id="wei", error="HTTPError")])
    t = h.alt_tab(doc, now)
    assert t["status"] == "warn" and t["repair"] is None and t["stale"] == ["jet 2026-11-20", "wei unavailable"]
    t = h.alt_tab(dict(doc, built_at="2026-12-13T08:00:00+00:00"), now)
    assert t["status"] == "fail" and t["repair"] == "alt.yml"


def test_taipower_parser_calendar_and_guards():
    from pathlib import Path
    import pytest
    from altdata.sources import taipower
    from altdata.registry import SERIES

    raw = (Path(__file__).parent / "fixtures/taipower_synthetic.csv").read_bytes()
    assert taipower.parse(b"\xef\xbb\xbf" + raw) == {D(2024, 2, 28): 30000.0, D(2024, 2, 29): 34000.0}
    for src, bad in [(b"10.00", b"0"), (b"10.00", b"nan"), (b"20240229", b"20240228"),
                     (b"20240229", b"20230229"), (b"300.0", b"30000"), (b"%", b"bp")]:
        with pytest.raises(ValueError):
            taipower.parse(raw.replace(src, bad))
    h = next(p for p in SERIES if p["id"] == "tw_peak")["params"]["holidays"]
    assert comparator(D(2026, 2, 17), table=h) == (D(2025, 1, 29), "Lunar New Year")
    assert comparator(D(2026, 10, 1), table=h)[1] is None


def test_taipower_completed_days():
    import pytest
    from altdata.sources.taipower import combine

    days = {t.date(): 35000.0 for t in pd.date_range("2023-01-01", "2025-12-31")}
    today = D(2026, 1, 2)
    assert len(combine(days, {D(2026, 1, 1): 32000.0}, today)) == 1097
    for current in [{today: 34500.0}, {D(2025, 12, 31): 39000.0}]:
        with pytest.raises(ValueError):
            combine(days, current, today)
    days.pop(D(2024, 12, 31))
    with pytest.raises(ValueError):
        combine(days, {}, today)


def test_lunar_new_year_comparator_and_plain():
    from altdata import holidays as h
    assert comparator(D(2026, 2, 20), 1, h.ASIA) == (D(2025, 2, 1), "Lunar New Year")  # LNY+3 vs LNY+3
    assert comparator(D(2026, 6, 1), 1, h.ASIA) == (D(2025, 6, 2), None)
    assert comparator(D(2026, 12, 25), 1, h.PLAIN) == (D(2025, 12, 26), None)          # no US holidays on PLAIN


def _lunar_synthetic(growth):
    from altdata.holidays import LNY
    vals = {}
    for d in pd.date_range("2019-01-01", "2026-12-31").date:
        base = 1.0e6 * (1 + growth) ** (d.year - 2019)
        off = (d - LNY[d.year]).days
        if -7 <= off <= 14:
            base *= 0.4  # factories shut around the holiday
        vals[d] = base
    return pd.Series(vals)


def test_mot_units_and_calendar():
    from pathlib import Path
    import pytest
    from altdata.sources import china_mot as mot

    text = (Path(__file__).parent / "fixtures/china_mot_synthetic.html").read_text(encoding="utf8")
    d = D(2026, 1, 4)
    assert list(mot.links(text)) == [d]
    assert mot.parse(text, d) == {"teu": 5321000, "parcels": 2345000000}
    assert mot.parse(text.replace("揽收量", "投递量"), d)["parcels"] is None
    for old, bad in [("万标箱", "万吨"), ("亿件", "万件"), ("29日", "28日")]:
        with pytest.raises(ValueError):
            mot.parse(text.replace(old, bad), d)
    with pytest.raises(ValueError):
        mot.parse(text, D(2025, 1, 5))


def test_mot_missing_weeks_and_lunar_alignment():
    from altdata import holidays

    end = D(2026, 2, 22)  # five days after LNY. Nearest prior Sunday to Feb 3, 2025 is Feb 2.
    series = pd.Series(100.0, index=pd.date_range(end=end, periods=170, freq="W-SUN").date)
    series[D(2025, 2, 2)] = 200.0
    series.drop(D(2025, 7, 13), inplace=True)  # unrelated gap cannot move the comparison
    r = core.weekly(series, holidays=holidays.ASIA)["latest"]
    assert r["wk_yoy"] == -0.5 and r["yoy4"] == -0.2
    series.drop(D(2025, 2, 2), inplace=True)
    r = core.weekly(series, holidays=holidays.ASIA)["latest"]
    assert r["wk_yoy"] is None and r["yoy4"] is None
    series.drop(D(2026, 2, 15), inplace=True)
    res = core.weekly(series, holidays=holidays.ASIA)
    assert res["latest"]["avg4"] is None and res["latest"]["seasonal_rank"] is None
    assert "4-week rank unavailable" in read(dict(kind="weekly"), res)


def test_daily_asia_lny_adjusted_and_alerts():
    from altdata import holidays as h
    from altdata.build import alerts
    s = _lunar_synthetic(0.05)
    res = core.daily(s[s.index <= D(2026, 2, 28)], holidays=h.ASIA, pct_start=D(2020, 1, 1))
    L = res["latest"]
    assert abs(L["yoy28_adj"] - 0.05) < 1e-9 and L["holiday"] == "Lunar New Year"
    plain = core.daily(s[s.index <= D(2026, 2, 28)], holidays=h.PLAIN, pct_start=D(2020, 1, 1))["latest"]
    assert abs(plain["yoy28_adj"] - 0.05) > 0.05  # LNY 19 days later than 2025: unadjusted YoY is badly distorted
    txt = read(dict(kind="daily", compact=True), res)
    assert txt.startswith("28-day YoY +5.0%")
    p = dict(id="x", name="X", country="KOR", kind="daily", state="current", as_of="2026-02-28", touches="KRW",
             latest=dict(L, pct_yoy28_adj=97.0, pct_yoy91=85.0, flip28=None))
    assert alerts([p]) and "touches: KRW" in alerts([p])[0]
    assert not alerts([dict(p, latest=dict(L, pct_yoy28_adj=97.0, pct_yoy91=50.0, flip28=None))])
    assert not alerts([dict(p, kind="level", latest=dict(pct=1.0, value=70.0))])  # level percentile only with alert=True


def test_deskpack_keeps_alert_lines_and_touches():
    dp = _load("scripts/deskpack/deskpack.py", "deskpack_alt2")
    dp.get = lambda path, as_json=True, timeout=60: (
        "ALT DATA 2026-12-16T22:20Z (built 2026-12-17 SGT) | header\nALERTS (1): text\n"
        "! pw_exp_kor | Korea seaborne exports (KOR) | as of 2026-12-11 | 28-day YoY -9% | touches: KRW\n"
        "pw_exp_kor | Korea seaborne exports (KOR) | as of 2026-12-11 | max lag 12d | current | 28-day YoY -9.0% | touches: KRW, KOSPI\n")
    out, n, _ = dp.alt_data(D(2026, 12, 17))
    assert out[1].startswith("- ! pw_exp_kor") and out[2].endswith("touches: KRW, KOSPI") and n == 0
    out, n, _ = dp.alt_data(D(2026, 12, 25))  # past the 12-day lag: the alert is marked, not presented as today's
    assert n == 1 and out[1].endswith("[STALE today: ignore this alert]")


def test_tw_moea_orders_parser():
    from pathlib import Path
    import pytest
    from altdata.sources import moea_orders

    raw = (Path(__file__).parent / "fixtures/moea_orders_synthetic.csv").read_bytes()
    assert moea_orders.parse(raw).to_dict() == {D(1984, 1, 31): 100, D(2024, 2, 29): 130}
    for src, bad in [(b"11302", b"11313"), (b"11302", b"07301"), (b"11302", b"202402"),
                     (b"130", b"nan"), (b"130", b"0"), ("百萬美元".encode(), b"USD"),
                     ("資料期".encode(), b"Period")]:
        with pytest.raises(ValueError):
            moea_orders.parse(raw.replace(src, bad))


def test_tw_moea_orders_coverage_and_comparators():
    import pytest
    from altdata.sources.moea_orders import validate

    values = pd.Series(range(1, 38), index=pd.date_range("2021-02-28", periods=37, freq="ME").date)
    today = D(2024, 3, 1)
    latest = core.level(validate(values, today))["latest"]
    assert latest["yoy_date"] == "2023-02-28" and latest["chg"] == 3.0
    for bad in [values.drop(D(2023, 2, 28)), values.iloc[-35:]]:
        with pytest.raises(ValueError):
            validate(bad, today)
    with pytest.raises(ValueError):
        validate(values, D(2024, 2, 29))
