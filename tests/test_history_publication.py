"""Exercise session clocks and refresh outcomes without any network, SQL or disk cache."""
from datetime import UTC, date, datetime, timedelta
from functools import lru_cache

import pytest

from history.blocked import SourceBlocked
from history.engine import blank, freshness, observation
from history.extensions import universe
from history.feed_tapes import NoPrints
from history.publication import policy
from history.run import refresh
from history.store import unpack
from scripts.freshness import lag

SUNDAY = datetime(2026, 12, 13, 11, tzinfo=UTC)


@lru_cache(maxsize=1)
def registry():
    return {r["id"]: r for r in universe()}


def grade(key, last, now=SUNDAY):
    row = registry()[key]
    return freshness(dict(blank(row), last=last), *observation(row, now))


@pytest.mark.parametrize("key", [
    "CRV_JP_GOV_10Y", "CRV_UK_GOV_10Y", "CRV_EU_GOV_10Y", "CRV_NO_GOV_10Y",
    "BAMLH0A0HYM2", "DCPF3M", "CORRA", "MY2Y", "AUON", "DIFF_EUR", "DIFF_JPY",
    "CRV_KR_GOV_10Y", "EU2Y",
])
def test_one_session_lag_and_late_as_soon_as_overdue(key):
    m = grade(key, "2026-12-10")
    assert (m["expected"], m["raw_lag"], m["normal_lag"], m["stale"]) == ("2026-12-11", 1, 1, 0)
    assert grade(key, "2026-12-11")["stale"] == 0
    assert grade(key, "2026-12-09")["stale"] == 1
    missed = datetime.fromisoformat(m["next"][0]) + timedelta(seconds=1)
    assert grade(key, "2026-12-10", missed)["stale"] == 1


def test_same_day_and_delayed_releases_stay_separate():
    for key in ("SONIA", "CRV_AU_GOV_10Y"):
        m = grade(key, "2026-12-09")
        assert m["stale"] == 0 and m["raw_lag"] == m["normal_lag"] == 2
        assert grade(key, "2026-12-08")["stale"] == 1
    for key in ("USDJPY", "CRV_US_GOV_2Y", "IORB", "T10YIE", "US2Y10Y", "FWD_USDJPY_1M_O"):
        assert grade(key, "2026-12-10")["stale"] == 1
    archive = grade("FWD_GBPUSD_3M_B", "2021-06-30")
    assert archive["cadence"] == "archive" and archive["next"] == [] and archive["stale"] == 0
    assert grade("FWD_GBPUSD_3M_B", "2021-06-29")["stale"] == 1
    assert policy({"source":"unknown"}) == ("daily", 0)


def test_t_plus_one_does_not_spend_its_allowance_on_christmas():
    uk = "CRV_UK_GOV_10Y"
    now = datetime(2026, 12, 28, 22, tzinfo=UTC)
    row = grade(uk, "2026-12-23", now)
    assert row["expected"] == "2026-12-24" and row["stale"] == 0
    assert grade(uk, "2026-12-23", now + timedelta(days=1))["stale"] == 1


@pytest.mark.parametrize("key", ["BRENT_SPOT", "WTI_SPOT", "NATGAS_SPOT"])
def test_eia_weekly_release_and_holiday_thursday(key):
    friday = grade(key, "2026-12-08")
    assert (friday["cadence"], friday["raw_lag"], friday["normal_lag"], friday["stale"]) == ("weekly", 3, 3, 0)
    assert friday["allowances"][:3] == [4, 5, 1]
    assert grade(key, "2026-12-07")["stale"] == 1
    assert grade(key, "2026-12-08", datetime(2026, 12, 16, 23, tzinfo=UTC))["stale"] == 5
    # The MLK holiday moves the following release to Thursday.
    wed = datetime(2027, 1, 20, 23, tzinfo=UTC)
    assert grade(key, "2027-01-12", wed)["stale"] == 0
    assert grade(key, "2027-01-12", wed + timedelta(days=1))["stale"] > 0
    assert grade(key, "2027-01-19", wed + timedelta(days=1))["stale"] == 0


def test_snb_month_end_preserves_daily_raw_age_and_six_closure():
    key = "CRV_CH_GOV_10Y"
    row = grade(key, "2026-11-30")
    assert (row["cadence"], row["raw_lag"], row["normal_lag"], row["stale"]) == ("monthly", 9, 9, 0)
    assert grade(key, "2026-11-27")["stale"] == 1
    now = datetime(2027, 1, 4, 21, tzinfo=UTC)
    assert grade(key, "2026-11-30", now - timedelta(days=1))["stale"] == 0
    assert grade(key, "2026-11-30", now)["stale"] > 0
    assert grade(key, "2026-12-30", now)["stale"] == 0


def test_projected_clocks_match_recomputation_after_a_missed_run():
    for key in ("WTI_SPOT","BRENT_SPOT","CRV_CH_GOV_2Y","CRV_US_GOV_10Y","IT10Y","TW10Y","USDJPY_IV_1M","CORRA"):
        original = grade(key, "2026-11-30")
        for i, instant in enumerate(original["next"], 1):
            recalculated = grade(key, "2026-11-30", datetime.fromisoformat(instant))
            assert recalculated["normal_lag"] == original["allowances"][i-1]
            assert recalculated["raw_lag"] == original["raw_lag"] + i
    print_ids = {r["id"] for r in registry().values() if policy(r)[0] == "print"}
    tw = {"TW2Y", "TW5Y", "TW10Y", "TW30Y"}
    assert tw <= print_ids and len(print_ids - tw) == 440  # 445 less the five USDTRY tenors dropped 19 Dec 2026


@pytest.mark.parametrize("key", ["USDJPY_IV_1M", "MYR5YKLIBOR3M", "CRV_US_SWAP_2Y", "FWD_USDKRW_1Y_T"])
def test_sparse_dates_do_not_become_missing_sessions(key):
    mark = grade(key, "2026-04-01")
    assert mark["cadence"] == "print" and mark["raw_lag"] > 60 and not mark["stale"]
    assert mark["raw_lag"] == lag(mark["calendar"], date(2026,4,1), date.fromisoformat(mark["expected"]))


class Store:
    index = None

    def transfer(self, payload=None, **params):
        if payload is None:
            return self.index
        if "previous" in params:
            self.index = payload
        elif "receipt" in params:
            self.receipt = unpack(payload)
        else:
            self.shard = payload

    def load(self, item):
        return unpack(self.shard)


class Provider:
    initial = True

    def prepare(self, *args):
        return self

    def fetch(self, ctx, spec, start, end):
        if spec["id"] == "NZON":
            raise SourceBlocked("http_403", "private")
        if spec["feed"] == "sdr":
            raise NoPrints("below_depth")
        if spec["id"] == "USDJPY_IV_1M" and self.initial:
            return dict(primary=[[end, None, None, None, len(spec)]])
        if spec["id"] == "CRV_US_SWAP_2Y":
            raise TimeoutError
        raise NoPrints()


def test_successful_dry_tape_is_not_an_outage_and_preserves_prior_file():
    specs = [registry()[k] for k in ("USDJPY_IV_1M","MYR5YKLIBOR3M","FWD_USDKRW_1Y_T","NZON","CRV_US_SWAP_2Y")]
    store, provider = Store(), Provider()
    first = refresh(store, specs, provider, "full", "1-1", SUNDAY)
    assert first["failed"] == 2 and first["stale"] == 0
    rows = unpack(store.index)["series"]
    assert [s["status"] for s in rows] == ["ok","below_depth","no_prints","blocked","unavailable"]
    provider.initial = False
    second = refresh(store, specs, provider, "append", "2-1", SUNDAY+timedelta(days=120))
    current = unpack(store.index)["series"]
    assert second["failed"] == 2 and second["stale"] == 0
    assert current[0]["sha256"] == rows[0]["sha256"] and current[0]["raw_lag"] > 60
    assert store.receipt["series_updated"] == 0
    assert [i["id"] for i in store.receipt["series"] if "failure" in i] == ["NZON","CRV_US_SWAP_2Y"]


def test_sparse_swap_tape_keeps_prior_daily_spread_and_allows_publication(monkeypatch):
    from history import feed_tapes, sources
    from technicals.real_rates import SPREAD
    ctx = sources.Context([], "2026-01-01", "2026-12-11", True)
    ctx.tapes = {"sdr": feed_tapes._Tape({"USDSOFR": {"2026-12-10": 91}})}
    ctx.tape_warnings = {"sdr": []}
    monkeypatch.setattr(sources, "prepare", lambda *args: ctx)
    monkeypatch.setattr("history.curves.treasury_panel", lambda *args: {5: {"2026-12-10": 100}})
    class PairedStore(Store):
        def __init__(self):
            self.shards = {}

        def transfer(self, payload=None, **params):
            if "id" in params:
                self.shards[params["id"]] = payload
            else:
                return super().transfer(payload, **params)

        def load(self, item):
            return unpack(self.shards[item["id"]])

    specs, store = [registry()[SPREAD], registry()["USD5YSOFR"]], PairedStore()
    first = refresh(store, specs, sources, "full", "1-1", SUNDAY)
    prior, _ = unpack(store.index)["series"]
    assert first["failed"] == 0 and prior["cadence"] == "daily" and prior["stale"] == 1
    for i, (values, below) in enumerate(((ctx.tapes["sdr"].values, {"USDSOFR"}), ({"USDSOFR": {}}, set()))):
        ctx.tapes["sdr"] = feed_tapes._Tape(values, below)
        summary = refresh(store, specs, sources, "append", f"{i+2}-1", SUNDAY+timedelta(days=i+1))
        current, raw = unpack(store.index)["series"]
        assert raw["cadence"] == "print" and raw["stale"] == 0
        assert summary["failed"] == 1 and current["status"] == "failed"
        assert current["stale"] >= prior["stale"] and current["sha256"] == prior["sha256"]
