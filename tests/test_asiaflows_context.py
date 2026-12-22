"""Synthetic observations only, using publisher field names and report layout."""
import datetime as dt
import json

import pytest

from asiaflows import build as B, context as C, sources as S

TODAY = dt.date.fromisoformat("20261219")
END = TODAY - dt.timedelta(days=1)
WEEK = dt.timedelta(weeks=1)


def fpi(day=END, primary="(1)", general="3", far="(5)", vrr="0", fund=73):
    # A Mutual Funds / Debt schemes line must not attach to the bond bucket.
    cells = [day.strftime("%d-%b-%Y"), "Equity", "Stock Exchange", 20, 0, 20, 2, "Rs.100",
             "Primary market &amp; others", 0, 10, "(10)", primary, "Sub-total", 20, 10, 10, 1,
             "Debt-General Limit", "Sub-total", 30, 0, 30, general,
             "Debt-VRR", "Sub-total", 0, 0, 0, vrr,
             "Debt-FAR", "Sub-total", 0, 50, "(50)", far,
             "Mutual Funds", "Debt schemes", 0, 0, 0, 0,
             "Equity schemes", fund*10, 0, fund*10, fund, "Sub-total", fund*10, 0, fund*10, fund,
             "Total", 50+fund*10, 60, fund*10-10, fund-1]
    return "".join(f"<td>{v}</td>" for v in cells)


def test_nsdl_route_reconciliation_and_funds_classification():
    row = S.parse_nsdl(fpi())[str(END)]
    assert (row["equity"], row["debt"], row["debt_inr"], row["total"]) == (1, -2, -20, 72)
    assert row["_equity"] == dict(secondary=2, primary=-1)
    assert row["_debt"] == dict(general=3, far=-5, vrr=0)
    assert S.parse_nsdl(fpi(fund=103))[str(END)]["debt"] == -2
    assert S.parse_nsdl(fpi() + fpi()) == {}
    assert "_equity" not in S.parse_nsdl(fpi(primary="(10)"))[str(END)]
    assert "_equity" not in S.parse_nsdl(fpi().replace("Stock Exchange", "Other"))[str(END)]
    wrong_unit = S.parse_nsdl(fpi().replace("Rs.100", "Rs.10"))[str(END)]
    assert wrong_unit["equity"] is wrong_unit["debt"] is None
    assert "_equity" not in wrong_unit and "_debt" not in wrong_unit
    with pytest.raises(ValueError):
        S.parse_nsdl("<td>Reporting Date</td><td>Net Investment (USD bn)</td>" + fpi())


def test_nsdl_missing_category_or_unbalanced_total_is_not_a_debt_print():
    page = fpi()
    for start, end in (("Debt-General Limit", "Debt-VRR"), ("Debt-VRR", "Debt-FAR"),
                       ("Debt-FAR", "Mutual Funds")):
        incomplete = page[:page.index(start)] + page[page.index(end):]
        row = S.parse_nsdl(incomplete)[str(END)]
        assert row["debt"] is row["debt_inr"] is None and "_debt" not in row
    altered = page.replace("<td>72</td>", "<td>74</td>")
    assert S.parse_nsdl(altered)[str(END)]["debt"] is None
    abbreviated = (page[:page.index("Debt-VRR")] + page[page.index("Debt-FAR"):page.index("Mutual Funds")]
                   + page[page.index("Total"):])
    assert "_debt" not in S.parse_nsdl(abbreviated)[str(END)]


@pytest.mark.parametrize("bad", ["", "--", "na", "nan", "Inf", "(-1)", "3e5"])
def test_nsdl_bad_leg_never_becomes_zero(bad):
    row = S.parse_nsdl(fpi(general=bad))[str(END)]
    assert row["debt"] is row["debt_inr"] is None and "_debt" not in row
    assert row["equity"] == 1 and "_equity" in row
    assert "_equity" not in S.parse_nsdl(fpi(primary=bad))[str(END)]


def test_legacy_carry_never_in_debt_rank_or_window():
    spec = next(s for s in B.SERIES if s["id"] == "in_fpi_debt")
    raw = {str(END-WEEK): {"equity": 1, "debt": 999}, **S.parse_nsdl(fpi())}
    amounts = B.to_usd(spec, {"nsdl": raw}, {})
    assert amounts == [(str(END), -2)]
    rows, gaps = B.align(spec, amounts, set(), raw)
    assert rows == [(str(END-WEEK), None), (str(END), -2)] and gaps == 1
    stats = B.stats(spec, rows, {}, TODAY)
    assert stats["n_obs"] == 1 and stats["hist_start"] == str(END)
    assert stats["sum_short"] is stats["ytd"] is None
    raw[str(END-WEEK)]["nsdl_v2"] = "false"
    assert B.to_usd(spec, {"nsdl": raw}, {}) == amounts


def test_legacy_month_rechecked_after_fresh_reports(monkeypatch):
    months = [END.replace(month=m, day=1) for m in range(1, 13)]
    calls = []
    raw = {str(m): {"equity": 1, "debt": 999} for m in months}
    monkeypatch.setattr(B, "START", months[0])
    monkeypatch.setattr(B.time, "sleep", lambda *_: None)
    monkeypatch.setattr(S, "nsdl_latest", lambda: S.parse_nsdl(fpi() + fpi(TODAY)))
    def fetch(d, recheck=False):
        calls.append((d.month, recheck))
        return S.parse_nsdl(fpi(d.replace(day=1)))

    monkeypatch.setattr(S, "nsdl_month", fetch)
    done = {str(m)[:7] for m in months}
    B.nsdl_fill(raw, END, done)
    assert calls[:2] == [(12, False), (11, False)]
    assert [m for m, old in calls if old] == [10, 9, 8, 7]
    assert str(TODAY) not in raw and raw[str(END)]["debt"] == -2
    B.nsdl_fill(raw, END, done)
    assert [m for m, old in calls if old][-4:] == [6, 5, 4, 3]
    assert raw[str(months[0])]["debt"] == 999 and raw[str(months[2])]["debt"] == -2
    # A successful archive response that withdraws one or more reports
    # must leave all older, unexamined months eligible for refresh.
    raw = {str(m): {"equity": 1, "debt": 999} for m in months}
    monkeypatch.setattr(S, "nsdl_month", lambda *args, **kwargs: {})
    B.nsdl_fill(raw, END, done)
    B.nsdl_fill(raw, END, done)
    assert sum("nsdl_recheck" in row for row in raw.values()) == 8
    assert B.to_usd(next(s for s in B.SERIES if s["id"] == "in_fpi_debt"), {"nsdl": raw}, {}) == [(str(END), -2)]


def test_optional_legacy_recheck_cannot_block_current_report(monkeypatch, capsys):
    calls = []
    old = END.replace(month=1)
    raw = {str(old): {"debt": 999}}
    monkeypatch.setattr(B, "START", old)
    monkeypatch.setattr(B.time, "sleep", lambda *_: None)
    monkeypatch.setattr(S, "nsdl_latest", lambda: S.parse_nsdl(fpi()))

    def fetch(d, recheck=False):
        if recheck:
            calls.append(d)
            raise PermissionError("must not log response")
        return {}

    monkeypatch.setattr(S, "nsdl_month", fetch)
    B.nsdl_fill(raw, END, {str(old)[:7]})
    assert len(calls) == 1 and "must not log" not in capsys.readouterr().err
    assert raw[str(old)] == {"debt": 999} and raw[str(END)]["debt"] == -2


def tx_row(day, long=111, short=100, net=11, investor="外資及陸資", product="臺股期貨"):
    # Signed trading flow and the signed position deliberately have different signs.
    return f"{day:%Y/%m/%d},{product},{investor},-777,{long},43,{short},88,{net},-45\n"


def tx(*rows):
    header = ("日期,商品名稱,身份別,多空交易口數淨額,多方未平倉口數,多方未平倉契約金額(千元),"
              "空方未平倉口數,空方未平倉契約金額(千元),多空未平倉口數淨額,多空未平倉契約金額淨額(千元)\n")
    return (header + "".join(rows)).encode("cp950")


def hkma(rows):
    records = [dict(end_of_date=str(day), hibor_fixing_1m=hibor, closing_balance=balance, opening_balance=77192,
                    hibor_overnight=13, forecast_aggregate_bal_t1=78012) for day, hibor, balance in rows]
    return json.dumps(dict(header=dict(success=True), result=dict(records=records, datasize=len(rows)))).encode()


def fed(kind, rows):
    return ("Effective Date,Rate Type,Rate (%),30-Day Average SOFR\n" + "".join(
        f"{day:%m/%d/%Y},{kind},{on},{avg}\n" for day, on, avg in rows)).encode()


NOW = dt.datetime.combine(END, dt.time(22), B.SGT)
THU = END - dt.timedelta(days=1)


def examples():
    return {
        C.HKMA: hkma([(END, 4.5, 30_000), (END-WEEK, 5.5, 40_000),
                      (THU, 3.5, 33_000), (THU-WEEK, 3.75, 33_000)]),
        C.FED.format("sofr"): fed("SOFR", [(THU, 4.0, 3), (THU-WEEK, 4.0, 4), (END, 8, 2)]),
        C.FED.format("sofrai"): fed("SOFRAI", [(END, 3, 4.5), (END-WEEK, 1, 5)]),
        C.TAIFEX.format(start=str(END-120*C.DAY).replace("-", "%2F"), end=str(END).replace("-", "%2F")):
            tx(tx_row(END, 40, 50, -10), tx_row(END-WEEK)),
    }


def test_tx_only_open_interest_correct_scope_and_fields():
    data = tx(tx_row(END), tx_row(END, investor="自營商"), tx_row(END, product="小型臺指期貨"),
              tx_row(THU, 10, 10, 0, "外資"))
    expected = {str(END): {"contracts": 11}, str(THU): {"contracts": 0}}
    assert C.parse_tx(data) == C.parse_tx(data.decode("cp950").encode("utf-8-sig")) == expected
    for invalid in (tx(tx_row(END), tx_row(END)), tx(tx_row(THU, 7, 5, 1)), tx(tx_row(THU, "", 0, 0)),
                    tx(tx_row(THU, -1, 0, -1)), tx(tx_row(END, investor="投信")), tx(tx_row(END, 1, 2, "1.0")),
                    data.replace("多方未平倉口數".encode("cp950"), b"volume")):
        with pytest.raises(ValueError):
            C.parse_tx(invalid)


def test_hkma_and_fed_fail_closed_on_schema_or_date_changes():
    assert C.parse_hkma(hkma([(END, "inf", 0), (THU, 0, None)])) == ({str(END): {"hkd_bn": 0}}, {str(THU): 0})
    assert C.parse_sofr(fed("SOFR", [(END, 0, 9), (THU, "NaN", 3)]), "sofr") == {str(END): 0}
    with pytest.raises(ValueError):
        C.parse_hkma(hkma([(END, 1, 2), (END, 2, 3)]))
    for invalid in (fed("SOFRAI", [(END, 1, 2)]), fed("SOFR", [(END, 1, 2), (END, 1, 2)]),
                    fed("SOFR", [(END, 1, 2)]).replace(b"Rate (%)", b"Rate (decimal)")):
        with pytest.raises(ValueError):
            C.parse_sofr(invalid, "sofr")


def test_same_effective_dates_tenors_and_signs():
    all_rows = C.collect(NOW, S.parse_nsdl(fpi() + fpi(END-WEEK)), {}, set(), examples().__getitem__)
    tx_data, = all_rows["tw_foreign"]
    assert tx_data["metrics"]["contracts"] == dict(value=-10, change=-21)
    balance, on, avg = all_rows["hk_southbound"]
    assert balance["metrics"]["hkd_bn"] == dict(value=30, change=-10)
    assert avg["as_of"] == balance["as_of"] == str(END)
    assert on["as_of"] == str(THU) and on["compared_to"] == str(THU-WEEK)
    assert on["metrics"]["bp"] == dict(value=-50, change=-25)
    assert avg["metrics"]["bp"] == dict(value=0, change=-50)
    assert all_rows["in_fpi_debt"][0]["metrics"]["vrr"] == dict(value=0, change=0)
    assert all_rows["in_fpi_equity"][0]["metrics"]["primary"] == dict(value=-1, change=0)


def test_overdue_date_no_future_or_missing_week_fallback():
    samples = examples()
    samples[C.FED.format("sofr")] = fed("SOFR", [(END, 8, 2), (THU-WEEK, 9, 2)])
    samples[C.FED.format("sofrai")] = fed("SOFRAI", [(END, 3, 5), (THU-WEEK, 4, 2)])
    data = C.collect(NOW, {}, {}, (), samples.__getitem__)
    balance, on, avg = data["hk_southbound"]
    assert on["status"] == "behind" and on["as_of"] == str(THU-WEEK)
    assert avg["status"] == "comparison_unavailable" and avg["as_of"] == str(END)
    assert "metrics" not in on and "metrics" not in avg
    assert balance["status"] == "current"
    assert C.collect(NOW, S.parse_nsdl(fpi() + fpi(END-WEEK)), {"nsdl": "down"}, (),
                     None)["in_fpi_equity"][0]["status"] == "unavailable"
    incomplete = S.parse_nsdl(fpi() + fpi(END-WEEK))
    del incomplete[str(END)]["_debt"]["vrr"]
    assert C.collect(NOW, incomplete, {}, ())["in_fpi_debt"][0]["status"] == "behind"


def test_publisher_cutoffs_overnight_us_only_lag_and_holidays():
    assert C.release("tx", END).time() == dt.time(15)
    # https://www.newyorkfed.org/markets/opolicy/operating_policy_260312a
    good_friday = dt.date(2026, 4, 3)
    assert C.release("hibor_sofr", good_friday-C.DAY) == dt.datetime.combine(
        good_friday+3*C.DAY, dt.time(8), C.NY)
    for key in C.VENUES:
        now = C.release(key, END)
        prev = C.schedule(key, now-dt.timedelta(seconds=1))
        current = C.schedule(key, now)
        assert current["expected"] == prev["next_as_of"] == str(END)
        assert prev["expected"] == str(THU)
        assert prev["expires_at"] == current["available_at"] == now.isoformat()
    assert C.release("hibor_sofr", END) == dt.datetime.combine(END+3*C.DAY, dt.time(8), C.NY)
    assert C.release("hibor_sofrai", END).hour == 21
    assert C.release("hibor_sofrai", END.replace(month=6)).hour == 20
    # Hong Kong's banking calendar does not wait for southbound to reopen.
    us_holiday = next(day for day in sorted(C._closed("XSIF", END.year)) if C._open(day, "XHKG"))
    assert C.schedule("hk_balance", C.release("hk_balance", us_holiday))["expected"] == str(us_holiday)
    assert C.schedule("hibor_sofrai", C.release("hibor_sofrai", us_holiday))["expected"] < str(us_holiday)
    closed = {str(END-WEEK)}
    assert C.schedule("tx", NOW, closed)["compared_to"] == str(THU-WEEK)
    assert C.schedule("tx", NOW, {str(END)})["expected"] == str(THU)


def test_nsdl_report_belongs_to_the_session_before_it():
    # The report of Monday 21 December holds Friday's trades; that of Monday 28 December holds Thursday's (Christmas).
    assert [C.trade_day(d) for d in ("2026-12-18", "2026-12-21", "2026-12-28")] == ["2026-12-17", "2026-12-18", "2026-12-24"]
    monday = dt.datetime(2026, 12, 21, 21, tzinfo=C.SGT)
    for key in ("in_equity", "in_debt"):
        clock = C.schedule(key, monday)
        assert (clock["expected"], clock["compared_to"], clock["next_as_of"]) == ("2026-12-18", "2026-12-11", "2026-12-21")
        assert clock["expires_at"] == (monday + C.DAY).isoformat()
        assert C.schedule(key, monday - dt.timedelta(minutes=1))["expected"] == "2026-12-17"
    assert C.release("in_equity", dt.date(2026, 12, 24)) == dt.datetime(2026, 12, 28, 21, tzinfo=C.SGT)


def test_publisher_refusal_or_malformed_data_isolated(monkeypatch):
    calls = []
    def load(url):
        calls.append(url)
        if "newyorkfed" in url:
            raise PermissionError("do not echo")
        return examples().get(url, b"bad")
    data = C.collect(NOW, {}, {}, (), load)
    assert len(calls) == 3 and C.FED.format("sofrai") not in calls
    assert data["tw_foreign"][0]["status"] == "current"
    assert [m["status"] for m in data["hk_southbound"]] == ["current", "blocked", "blocked"]
    assert "do not echo" not in str(data)
    samples = examples()
    samples[C.HKMA] = b"<html>not a report</html>"
    data = C.collect(NOW, {}, {}, (), samples.__getitem__)
    assert {m["status"] for m in data["hk_southbound"]} == {"unavailable"}
    assert data["tw_foreign"][0]["status"] == "current"


def test_publish_only_snapshots_no_input_rates_or_routes(monkeypatch):
    nsdl = S.parse_nsdl(fpi() + fpi(END-WEEK))
    source = dict(nsdl=nsdl, twse={}, hk={})
    monkeypatch.setattr(B, "now_sgt", lambda: NOW)
    monkeypatch.setattr(B, "fetch_all", lambda *_: (source, {}, [], {}, {}, {}))
    monkeypatch.setattr(C, "download", examples().__getitem__)
    doc, state, _ = B.build({})
    assert set(state["raw"]) == {"nsdl", "twse", "hk"}
    assert not any(key.startswith("_") for row in state["raw"]["nsdl"].values() for key in row)
    assert not state["fx"]
    text = json.dumps([doc, state], allow_nan=False)
    assert all(k not in text for k in ("hibor_fixing_1m", "closing_balance", "Rate (%)", "77192", "78012"))
    panels = {p["id"]: p for p in doc["series"]}
    for panel in C.PANELS:
        assert all(metric["status"] == "current" for metric in panels[panel]["context"])
    for panel in ("in_fpi_equity", "in_fpi_debt"):         # Friday's report, Thursday's trades
        assert panels[panel]["as_of"] == panels[panel]["expected"] == panels[panel]["context"][0]["as_of"] == str(THU)
        assert panels[panel]["overdue"] == 0 and panels[panel]["hist"]["d"] == [str(THU-WEEK), str(THU)]
    assert sorted(state["raw"]["nsdl"]) == [str(END-WEEK), str(END)]          # the carry keeps the report dates
    # Missing cash prices cannot cause a wrong as-of on an independent publisher's row.
    assert panels["tw_foreign"]["error"] and panels["tw_foreign"]["context"][0]["as_of"] == str(END)
