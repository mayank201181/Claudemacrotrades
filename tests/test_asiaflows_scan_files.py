"""Generated editions only. Exercise the writer, size guard and publication boundary."""
import json
from pathlib import Path

import pytest

from asiaflows import build, history as h, scan as s
from tests.test_asiaflows_scan import controlled

KEY = "kr_foreign_kospi"


def edition(st, key=KEY):
    today = h.iso(st.gate[-1])
    panel = dict(id=key, as_of=h.iso(st.flow.days[-1]), last=float(st.amount[-1]), overdue=0,
                 freq="weekly" if st.weekly else "daily", sum_short=None, sum_mid=None, sum_long=None)
    return dict(built_at=today+"T00:01:00+00:00", today_sgt=today, series=[panel])


def test_row_is_derived_only_fx_quoted_and_text_uses_record():
    st = controlled(asset="fx", side=-1, size=2.5)
    st.amount[-1] = -3100.
    st.gate[-1] += 1
    data = s.make_scan(edition(st), {KEY: [st]})
    assert data["version"] == 1 and data["looks"] == 4
    row, = data["main"]
    assert not data["thin"] and row["id"] == KEY
    assert row["market"] == "USD/KRW" and row["direction"] == -1
    assert row["side"] == "sell" and row["sum"] == -3100
    assert row["known"] > row["as_of"]
    assert row["halves"] == [10, 11] and row["hits"] == 21 and row["n"] == 30
    assert row["gain"] > 0 > row["loss"] and row["worst"] == row["loss"]
    assert row["worst_date"] == h.iso(st.gate[20])
    assert set(row) == {"id", "as_of", "known", "window", "sum", "size", "side", "floor", "market",
                        "next", "direction", "n", "hits", "normal", "halves", "median", "gain", "loss",
                        "worst", "worst_date", "p"}
    data["record"]["main"].update(n=8, hits=5, normal=.55)
    head, line = s.writer_text(data).splitlines()
    assert head.startswith("Background only") and "62.5%" in head and "55.0%" in head
    assert "Foreigners sold USD 3.1bn" in line and "USD/KRW fell" in line
    assert "21 of 30" in line and "70%" in line and "normally 50%" in line
    assert "1x" in line and "2.5x" in line
    assert len(s.encode(data)) < 40_000


def test_chance_is_for_every_eligible_look_and_precedes_selection():
    st = controlled([1.] * 5 + [-1.] * 5)
    data = s.make_scan(edition(st), {KEY: [st]})
    assert not data["main"] and not data["thin"]
    # Moved tape is 50/50. Both signs qualify at 7/10 or better.
    # 2 * (120 + 45 + 10 + 1) / 1024 = 0.34375.
    assert data["chance"] == pytest.approx(.34375, abs=.025)
    assert s.make_scan(edition(st), {KEY: [st]}) == data
    line, = s.writer_text(data).splitlines()
    assert line.startswith("Background only") and "No rows" in line
    assert f'Chance alone would give about {data["chance"]:.1f} thin rows today' in line


def test_thin_and_gain_with_no_losses():
    st = controlled([1.] * 12)
    data = s.make_scan(edition(st), {KEY: [st]})
    row, = data["thin"]
    assert row["loss"] is None and row["worst"] > 0 and row["floor"] == 1
    assert "Thin list" in s.writer_text(data).splitlines()[1]
    assert data["chance"] > 0


def test_weekly_yield_is_in_basis_points_and_checks_the_four_week_sum():
    st = controlled(horizon=5)
    st.weekly, st.length = True, 4
    st.gate[-1] += 5
    key = "jp_nonres_bonds"
    doc = edition(st, key)
    doc["series"][0].update(last=-12, sum_short=-12, sum_mid=1)
    data = s.make_scan(doc, {key: [st]})
    row, = data["main"]
    assert row["market"] == "JP10Y" and row["next"] == 5 and row["window"] == 4
    assert row["gain"] == row["median"] == 1 and row["loss"] == row["worst"] == -1
    line = s.writer_text(data).splitlines()[1]
    assert "4 weeks" in line and "Japan's 10Y yield rose" in line and "released" in line
    doc["series"][0]["sum_mid"] += .01
    assert s.make_scan(doc, {key: [st]})["looks"] == 0


@pytest.mark.parametrize("change", [dict(as_of="2020-01-01"), dict(last=1.01), dict(overdue=1),
                                    dict(next_print_at="2020-02-01T00:00:00Z"), dict(error="missing"),
                                    dict(next_print_at="invalid"), dict(cash_share=[{}]),
                                    dict(cash_share=[{}], cash_expires_at="2020-02-01T00:00:00Z")])
def test_wrong_edition_or_overdue_cannot_enter_files(change):
    st = controlled()
    doc = edition(st)
    doc["series"][0].update(change)
    data = s.make_scan(doc, {KEY: [st]})
    assert not data["main"] and not data["thin"]
    assert data["looks"] == data["chance"] == 0


def test_late_report_hides_only_its_own_rows():
    st = controlled()
    doc = edition(st)
    key = "in_fpi_debt"
    extra = dict(doc["series"][0], id=key, context=[dict(id="in_debt", expires_at=doc["built_at"])])
    doc["series"].append(extra)
    data = s.make_scan(doc, {KEY: [st], key: [st]})
    assert data["looks"] == 4 and [r["id"] for r in data["main"]] == [KEY]
    extra["context"][0]["expires_at"] = "2030-01-01T00:00:00Z"
    assert s.make_scan(doc, {KEY: [st], key: [st]})["looks"] == 8


def test_busy_file_and_hard_size_limit():
    st = controlled()
    data = s.make_scan(edition(st), {KEY: [st]})
    template, = data["main"]
    data["main"] = [
        dict(template, id=spec["id"], window=w, market=m, next=k, sum=-12345.67, size=3.141593,
             median=1.2345, gain=12.3456, loss=-1.2345, worst=-17.0123, p=.00123456, normal=.515621)
        for spec in build.SERIES for w in h.WINDOWS[spec["freq"]]
        for m in (h.REFERENCE[spec["id"]], "USD/" + spec["ccy"]) for k in (2, 5)
    ]
    data["looks"] = len(data["main"])
    assert data["looks"] == 224 and len(h.json_bytes(data)) > 40_000
    blob = s.encode(data)
    assert len(blob) < 40_000
    packed = json.loads(blob)
    assert [dict(zip(packed["rowFields"], row, strict=True)) for row in packed["main"]] == data["main"]
    data["main"] *= 3
    with pytest.raises(ValueError, match="40 KB"):
        s.encode(data)


def test_scan_exception_cannot_interrupt_history_or_restore_old_rows(tmp_path, monkeypatch):
    from tests.test_asiaflows_history import tab_rows, sample_tapes, unpack
    spec = next(item for item in build.SERIES if item["id"] == "kr_res_us_equity")
    panel, state = tab_rows(spec)
    doc = dict(series=[panel], built_at="2026-06-01T00:00:00+00:00", today_sgt="2026-06-01")
    ix, fx = sample_tapes(h.live_flows(spec, panel, state, {}).days)
    markets = h.Markets({}, {"SPX": ix}, {"KRW": fx}, {"KRW": "Fixture"})
    paths = [tmp_path / f"flows_scan.{ext}" for ext in ("json", "txt")]
    for path in paths:
        path.write_text("stale")
    collected, received = [], []
    original = h.Study.payload

    def observe(study):
        collected.append(study)
        return original(study)

    def fail(edition_, studies):
        received.append((edition_, studies))
        raise RuntimeError("synthetic error")

    monkeypatch.setattr(h.Study, "payload", observe)
    monkeypatch.setattr(s, "make_scan", fail)
    h.publish(tmp_path, doc, state, markets)
    assert len(collected) == 4 and not any(path.exists() for path in paths)
    (seen, studies), = received
    assert seen is doc and studies[spec["id"]] == collected
    assert spec["id"] in json.loads((tmp_path/"flows_rank.json").read_bytes())["lines"]
    detail = unpack((tmp_path/"flows_history"/(spec["id"]+".json")).read_bytes())
    assert detail["as_of"] == panel["as_of"]
    monkeypatch.undo()
    h.publish(tmp_path, doc, state, markets)
    assert json.loads(paths[0].read_bytes())["built_at"] == doc["built_at"]
    assert paths[1].read_text().startswith("Background only")
    original_replace = h.replace
    attempts = []

    def fail_json(path, blob):
        attempts.append(path)
        if path == paths[0]:
            raise OSError("interrupted")
        original_replace(path, blob)

    monkeypatch.setattr(h, "replace", fail_json)
    h.publish(tmp_path, doc, state, markets)
    assert attempts[-2:] == paths[::-1] and not any(path.exists() for path in paths)
    assert spec["id"] in json.loads((tmp_path/"flows_rank.json").read_bytes())["lines"]


def test_publication_names_only_both_completed_scanner_files():
    workflow = (Path(__file__).resolve().parents[1] / ".github/workflows/asiaflows.yml").read_text()
    assert "git add -- flows_scan.json flows_scan.txt" in workflow
    assert not any("flows_scan" in name for name in h.filenames())


def test_reusing_output_after_failed_history_load_cannot_reissue_files(tmp_path, monkeypatch):
    for name in ("flows_scan.json", "flows_scan.txt", "flows_rank.json"):
        (tmp_path / name).write_text("old")
    (tmp_path / "asiaflows.json").write_text("{}")
    (tmp_path / "asiaflows_state.json").write_text("{}")
    monkeypatch.setattr("sys.argv", ["asiaflows.history", "--out", str(tmp_path)])
    with pytest.raises(ValueError, match="Missing incremental history"):
        h.main()
    assert not list(tmp_path.glob("flows_scan.*"))
    assert (tmp_path / "flows_rank.json").read_text() == "old"
