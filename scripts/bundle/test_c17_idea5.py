"""Generated point-in-time FX option summaries in each independent reader."""
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
import types

import pytest

from scripts.bundle import bundle
from scripts.deskpack import deskpack
from vol.fx_options import schedule

REPORT = date.fromisoformat("2027-03-15")
NOW = datetime.combine(REPORT + timedelta(days=1), datetime.min.time(), timezone.utc)
COMMON = dict(state="ok", symbol="EURUSD", date=str(REPORT), basis="spot", ndo=False, p=80., prior_n=25, change=0.)
SMILE = dict(COMMON, tenor=21, start=str(REPORT-timedelta(days=6)), n=4, n_call=6, n_put=5)
DATA = dict(due_date=str(REPORT), report_date=str(REPORT), calendar="verified", week_days=5, history_days=160,
            events=schedule(REPORT)[1],
            smile=[dict(SMILE, metric="rr", n_atm=None, value=-1.25), dict(SMILE, metric="bf", n_atm=4, value=0.)],
            moves=[dict(COMMON, events=["FOMC", "ECB"], week_min=7, week_max=7, month_min=28, month_max=28,
                        week_n=3, month_n=4, value=.5)])
BRIEF = dict(as_of=str(REPORT), dtcc_compare=dict(report_date=str(REPORT), due_date=str(REPORT)), fx_options=DATA)


def test_shared_options_digest_and_no_double_counting(monkeypatch):
    for m in (bundle, deskpack):
        monkeypatch.setattr(m, "get", lambda _: BRIEF)
    lines = []
    deskpack.vol(NOW.date(), lines, [], NOW)
    for block in (lines, bundle.vol(NOW.date(), NOW)):
        line, = [s for s in block if s.startswith("FX options")]
        for part in (str(REPORT), "F=spot", "RR25 base C−P -1.25v", "smile BF25 +0.00v", "p80/25", "n 4",
                     "FOMC 03-17+ECB 03-18 excess 1σ 0.50%", "n 3/4 W/M"):
            assert part in line
        assert len(line) <= 280
    fake = types.SimpleNamespace(main=lambda: print("2 VOL\n" + line + "\n3 HYBRID"))
    monkeypatch.setattr(bundle, "_deskpack_module", lambda: fake)
    assert line not in bundle.deskpack()
    assert any("FX options · DTCC unavailable" in r for r in bundle.vol(NOW.date(), NOW))


@pytest.mark.parametrize("fault", ["thin", "future", "short", "missing", "invalid", "conflict", "unranked"])
def test_bad_optional_fields_are_not_passed_to_readers(fault):
    b = deepcopy(BRIEF)
    x = b["fx_options"]
    if fault == "thin":
        x["moves"][0]["week_n"] = 2
    elif fault == "future":
        x["smile"][0]["date"] = str(NOW.date())
    elif fault == "short":
        x["moves"][0]["week_min"] = 3
    elif fault == "missing":
        x["smile"][1].pop("n_atm")
    elif fault == "invalid":
        x["smile"][0]["value"] = float("nan")
    elif fault == "conflict":
        b["dtcc_compare"]["report_date"] = str(REPORT - timedelta(days=1))
    elif fault == "unranked":
        x["smile"][0].update(prior_n=2, p=None, change=None)
    assert "unavailable" in deskpack.fx_option_line(b, NOW.date(), now=NOW)


def test_age_release_and_fallback_change_are_distinct():
    early = NOW - timedelta(seconds=1)
    assert "unavailable" in deskpack.fx_option_line(BRIEF, NOW.date(), now=early)
    cutoff = datetime.fromisoformat(DATA["events"][0]["cutoff_utc"])
    line = deskpack.fx_option_line(BRIEF, cutoff.date(), now=cutoff)
    assert "excess" not in line and "STALE by 1" in line
    b = deepcopy(BRIEF)
    for r in b["fx_options"]["smile"] + b["fx_options"]["moves"]:
        r.update(change=0., p=None, prior_n=2)
    line = deskpack.fx_option_line(b, NOW.date(), now=NOW)
    assert "Δ1W +0.00v" in line and "Δ1W +0.00pp" in line
