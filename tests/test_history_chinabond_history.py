"""Synthetic MOF-China YTM date-series checks."""
from datetime import datetime
import json

import pytest

from history import chinabond_history as cn, sources


START, END = "2006-03-01", "2006-03-03"


def context():
    return sources.prepare([], START, END, True)


def stamp(day):
    return int(datetime(2006, 3, day, tzinfo=cn.BEIJING).timestamp() * 1000)


def node(tenor):
    return dict(ycDefId=cn.CURVE_ID, ycDefName=f"{tenor}Yr", dcq=tenor,
                seriesData=[[stamp(1), tenor / 10], [stamp(2), None], [stamp(3), 0]])


def test_all_ytm_tenors_share_request_and_preserve_beijing_dates(monkeypatch):
    calls = []

    def load(url, **kwargs):
        calls.append(url)
        return json.dumps([node(t) for t in cn.YEARS.values()]).encode()

    monkeypatch.setattr(cn.transport, "get_bytes", load)
    ctx = context()
    assert cn.read(ctx, "2Yr", "1800-01-01", "2006-02-28") == {}
    for code, years in cn.YEARS.items():
        assert cn.read(ctx, code, "1800-01-01", END) == {START: years / 10, END: 0}
    assert calls == [f"{cn.URL}?zblx=yz&gjqx=0&startTime={START}&endTime={END}&locale=en_US&qxmc=1"]


@pytest.mark.parametrize("bad", [
    {"ycDefId": "other-issuer"},
    {"dcq": 3},
    {"seriesData": [[stamp(3), 1], [stamp(3), 2]]},
    {"seriesData": [[stamp(4), 1]]},
    {"seriesData": [[stamp(1), float("nan")]]},
])
def test_wrong_or_ambiguous_curve_is_rejected(monkeypatch, bad):
    raw = json.dumps([{**node(5), **bad}]).encode()
    monkeypatch.setattr(cn.transport, "get_bytes", lambda *a, **kw: raw)
    with pytest.raises(ValueError):
        cn.read(context(), "5Yr", START, END)


def test_missing_node_is_never_interpolated(monkeypatch):
    raw = json.dumps([node(2), node(10)]).encode()
    monkeypatch.setattr(cn.transport, "get_bytes", lambda *a, **kw: raw)
    assert cn.read(context(), "5Yr", START, END) == {}
