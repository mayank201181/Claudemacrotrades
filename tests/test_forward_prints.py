"""Synthetic in-memory DTCC rows only. No report or market history in fixtures."""
import csv
import io
from datetime import date, datetime, timedelta
from types import SimpleNamespace
from zipfile import ZipFile

import pytest

import pytest
pytest.importorskip("history.catalog", reason="Needs the A64 core data PR")

from history import forward_prints as f


DAY = date(2026, 12, 11)
PAIR = {"USDKRW": {"1M"}}


def trade(i=1, **fields):
    row = dict.fromkeys(f._REQUIRED, "")
    row.update({"Dissemination Identifier": str(i), "Action type": "NEWT", "Event type": "TRAD",
                "Execution Timestamp": str(DAY) + "T13:35:00Z", "Expiration Date": str(DAY + 30*f.DAY),
                "Package indicator": "FALSE", "UPI FISN": "NA/Fwd NDF KRW USD",
                "Notional currency-Leg 1": "USD", "Notional currency-Leg 2": "KRW",
                "Notional amount-Leg 1": str(10000*i), "Notional amount-Leg 2": str(10000*i*(10+i/1000)),
                "Exchange rate basis": "USD/KRW", "UPI Underlier Name": "KRW USD",
                "Exchange rate": str(10+i/1000)})
    row.update(fields)
    return row


def report(day, rows):
    raw, stream = io.BytesIO(), io.StringIO()
    writer = csv.DictWriter(stream, sorted(f._REQUIRED))
    writer.writeheader()
    writer.writerows(rows)
    with ZipFile(raw, "w") as archive:
        archive.writestr(f.dtcc.raw_name(str(day))[:-4] + ".csv", stream.getvalue())
    return raw.getvalue()


def spot(pair, timestamp):
    return 10, timestamp.replace(minute=0)


def test_revision_chain_and_weighted_median():
    rows = [trade(i) for i in range(1, 5)]
    rows.append(trade(5, **{"Action type": "EROR", "Original Dissemination Identifier": "4"}))
    acquire = lambda d: report(d, rows if d == DAY else [])
    result = f._daily(PAIR, spot, DAY, DAY, acquire)
    value, matched, count = result["USDKRW", "1M"][str(DAY)]
    assert value == pytest.approx(20) and matched == 10 and count == 3
    rows.append(trade(6, **{"Action type": "CANC", "Original Dissemination Identifier": "3"}))
    assert not f._daily(PAIR, spot, DAY, DAY, acquire)
    with pytest.raises(ValueError, match="archive"):
        f._report(acquire(DAY), str(DAY-f.DAY), PAIR, spot)


def test_no_future_or_stale_spot_and_ny_roll():
    row = trade()
    for minutes in (-1, 121):
        assert f._trade(row, PAIR, lambda p, t: (10, t-timedelta(minutes=minutes))) is None
    assert f._trade(row, PAIR, lambda p, t: None) is None
    evening = trade(**{"Execution Timestamp": "2026-12-10T22:15:00Z"})
    assert f._trade(evening, PAIR, spot) is None  # 22:00 bar ended in the preceding session.
    assert f._session(datetime.fromisoformat("2026-07-13T21:05:00Z")) == date(2026, 7, 14)
    assert f._session(datetime.fromisoformat("2026-12-10T21:05:00Z")) == DAY - f.DAY
    for terms in ({"Package indicator": "TRUE"}, {"UPI FISN": "NA/Swaps NDS KRW USD"},
                  {"UPI FISN": "NA/Fwd KRW USD"}, {"UPI Underlier Name": "USD EUR"},
                  {"Exchange rate": next(iter(f.tape.UNAVAILABLE_EXCHANGE_RATES))}):
        assert f._trade(trade(**terms), PAIR, spot) is None


def test_outlier_removed_before_weighting():
    prints = [(i, i, i, i, "native") for i in range(1, 6)]
    prints.append((6, 6, 200, 10**6, "native"))
    assert f._bar(prints)["print_count"] == 5
    assert f._bar(prints)["close"] == 4
    assert f._bar(prints[:2] + prints[-1:]) is None


def test_year_gate_and_no_reads_before_admission():
    days = [str(d) for i in range(365) if f.is_session("FX", d := DAY-i*f.DAY)]
    n = (4*len(days)+4)//5
    observations = {d: (0., 1., 3) for d in days[:n]}
    assert f._depth(observations, "FX", DAY)
    ctx = SimpleNamespace(full=True, once=lambda key, fn: ({("USDKRW", "1M"): observations}, DAY))
    spec = dict(symbol="USDKRW", tenor="1M", calendar="FX")
    result = f.fetch(ctx, spec, "2025-12-12", str(DAY))
    assert len(result["primary"]) == len(result["spot"]) == n
    observations.pop(days[0])
    with pytest.raises(ValueError, match="A54"):
        f.fetch(ctx, spec, "2025-12-12", str(DAY))


def test_no_private_archive_or_hourly_input_fails_closed(monkeypatch):
    monkeypatch.delenv("A64_VOL_ROOT", raising=False)
    def outage(*args, **kwargs):
        raise OSError("fixture outage")
    monkeypatch.setattr(f.dtcc, "get_bytes", outage)
    with pytest.raises(ValueError, match="hourly"):
        f._spots(PAIR, DAY)


def test_registry_and_source_input():
    rows = f.universe()
    assert len({item["id"] for item in rows}) == len(rows) > 0
    for item in rows:
        assert item["sub_class"] == "TRADED" and item["unit"] == "pips"
        assert item["bar_type"] == "close" and "dtcc.com/" in item["source_url"]
        assert "yahoo.com/" in item["second_source_url"] and item["second"].startswith("Input")
        assert "CNY" not in item["symbol"] and "CNH" not in item["symbol"]
