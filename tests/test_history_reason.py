"""A fetch failure may supply a safe reason to the private detail banner."""
from datetime import UTC, datetime
from urllib.error import HTTPError

from history import run
from history.catalog import universe
from history.store import unpack


def test_failure_reason_is_current_specific_and_message_free(monkeypatch):
    specs = [s for s in universe() if s["feed"] == "investing"][:3]

    def timed(item, expected, forward, *, now=None):
        # Simulate the upgraded reader/writer in either rollout order.
        return dict(item, cadence="daily", failure_code="old", stale=0)

    class Fixture:
        def prepare(self, *args):
            return self

        def fetch(self, ctx, spec, lower, expected):
            if spec == specs[0]:
                raise HTTPError("internal", 403, "private diagnostic", {}, None)
            return dict(primary=[[expected, None, None, None, 1]])

        def transfer(self, payload=None, **params):
            if params.get("id") == specs[1]["id"]:
                raise HTTPError("internal", 403, "private store", {}, None)
            if "previous" in params:
                self.series = unpack(payload)["series"]

    fixture = Fixture()
    monkeypatch.setattr(run, "freshness", timed)
    run.refresh(fixture, specs, fixture, "full", "1-1", datetime(2026,12,13,11,tzinfo=UTC))
    assert [s.get("failure_code") for s in fixture.series] == ["http_403", "stage", None]
    assert "private diagnostic" not in str(fixture.series)
