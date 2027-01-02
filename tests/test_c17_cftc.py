"""C17 A4. Exercise the full table, chart, attention and digest on fabricated positions."""
import datetime as dt
import json
from random import Random
from statistics import mean, stdev
from types import SimpleNamespace

import pandas as pd
import pytest

from cftc_live import attention, build as writer
from cftc_live.schedule import SEMIWEEKLY_FROM as SWITCH, release_utc
from scripts.bundle import bundle
from scripts.deskpack import deskpack


def edition(tmp_path, monkeypatch, weekday, *, weeks=9, skip=None):
    rng = Random(20261219)
    end = SWITCH + dt.timedelta(weeks=weeks, days=weekday)
    until = release_utc(end)
    tape = {SWITCH + dt.timedelta(weeks=-k, days=1): rng.randrange(-40, 40)
            for k in range(270, 0, -1)}
    for k in range(weeks+1):
        for offset in (0, 2):
            d = SWITCH + dt.timedelta(weeks=k, days=offset)
            if d <= end and d != skip:
                tape[d] = 8 + k % 3 if offset == weekday else -500-k
    market = next(row for row in writer.MARKETS if row[0] == "JPY")

    class Frozen(dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return until.astimezone(tz)

    def fetch(report, codes, sets=None):
        rows = []
        for d, net in tape.items():
            row = {writer.DATE: str(d), writer.CODE: market[2], "open_interest_all": 5000}
            for source, long, short, _ in writer.GROUPS.values():
                if source == report:
                    row.update({long: 1000+net, short: 1000})
            rows.append(row)
        return pd.DataFrame(rows)

    monkeypatch.setattr(writer.dt, "datetime", Frozen)
    monkeypatch.setattr(writer, "MARKETS", [market])
    monkeypatch.setattr(writer, "fetch", fetch)
    writer.build(tmp_path)
    table = json.loads((tmp_path / "cftc.json").read_text())
    chart = json.loads((tmp_path / "hist.json").read_text())["JPY"]
    m = table["rows"][0]
    g = m["g"]["lev"]
    r = attention._candidate(m, chart, "lev", g, m["d"], m["d"], include_quiet=True)
    assert attention.net_change(m, chart, "lev", g) is None
    assert r and not r["x"]["flip"]
    return table, tape, g, r


@pytest.mark.parametrize("weekday,leg", [(0, "Mon vs Mon"), (2, "Wed vs Wed")])
def test_matched_flows_and_dispersion(tmp_path, monkeypatch, weekday, leg):
    table, tape, g, r = edition(tmp_path, monkeypatch, weekday)
    # Independently construct each distribution, with the cadence break omitted.
    old = [v for d, v in tape.items() if d < SWITCH]
    new = [v for d, v in tape.items() if d >= SWITCH and d.weekday() == weekday]

    def moves(n, lag, current):
        return [b-a for seq in (old[-(n-len(new)):], new if current else new[:-1])
                for a, b in zip(seq, seq[lag:])]

    sample = moves(157, 1, True)
    assert g["flow_n"] == len(sample) == 155
    assert g["fz"] == round((sample[-1] - mean(sample)) / stdev(sample), 2)
    assert g["chg"] == sample[-1] and g["chg_last"] > 500
    assert r["x"]["flow_leg"] == leg and leg in r["reason"]
    for lag, field in [(1, "chg_1w_sd"), (4, "chg_1m_sd")]:
        expected = (new[-1] - new[-1-lag]) / stdev(moves(156, lag, False))
        assert r[field] == pytest.approx(expected, abs=.00051)

    monkeypatch.setattr(deskpack, "get", lambda *a, **k: table)
    now = release_utc(max(tape))
    line = deskpack.cftc_line(now, include_flow=True).splitlines()[-1]
    assert str(max(tape)) in line and leg in line and "155 weekly changes" in line
    fake = SimpleNamespace(main=lambda: print("2 VOL\n" + line))
    monkeypatch.setattr(bundle, "_deskpack_module", lambda: fake)
    assert line in bundle.deskpack()
    due = dt.datetime.fromisoformat(table["meta"]["next_release_utc"])
    assert "withheld" in deskpack.cftc_line(due, include_flow=True)


@pytest.mark.parametrize("weekday", [0, 2])
def test_first_or_missing_same_weekday_withholds_change(tmp_path, monkeypatch, weekday):
    for weeks in (0, 9):
        skip = SWITCH + dt.timedelta(weeks=weeks-1, days=weekday)
        table, _, g, r = edition(tmp_path, monkeypatch, weekday, weeks=weeks, skip=skip)
        assert g["fz"] is None and r["chg_1w_sd"] is None
        if weeks:
            assert table["rows"][0]["wk_ago"] is None and g["chg"] is None
        else:
            assert "transition" in r["reason"] and r["chg_1m_sd"] is None


@pytest.mark.parametrize("weekday", [0, 2])
def test_standalone_scanner_four_week_change_requires_same_weekday(monkeypatch, weekday):
    from scripts.scanner import scanner
    monkeypatch.setattr(scanner, "CFTC", [("Synthetic", "test", "ABC", "kind", "JPY", 1)])
    end = SWITCH + dt.timedelta(weeks=9, days=weekday)
    target = end - dt.timedelta(weeks=4)
    raw = {str(d): [i if d.weekday() == weekday else -1000, 2000] for i in range(10)
           for d in (SWITCH + dt.timedelta(weeks=i), SWITCH + dt.timedelta(weeks=i, days=2)) if d <= end}
    cache = {"test:ABC:kind": raw}
    first, = scanner.cftc_scan(cache, {})
    assert first["chg4_from"] == str(target) and first["chg4"] == 4
    del raw[str(target)]
    second, = scanner.cftc_scan(cache, {})
    assert second["chg4_from"] is None and second["chg4"] is None
