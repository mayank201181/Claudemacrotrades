"""Synthetic BNM fixtures. Keep indicative yields separate from traded closes."""
import pytest

from history import curves, engine, malaysia_benchmarks as mgs, sources


START, END = "2000-01-03", "2000-01-05"
HEADER = "date,instrument,tenure,close,volume\n"


def spec(key="MY5Y"):
    return dict(id=key, unit="bp", asset_class="Rates", **mgs.route(key))


def context():
    return sources.prepare([], START, END, True)


def test_traded_mgs_filters_and_indicative_crosscheck(monkeypatch):
    assert mgs.route("MY2Y") is None and mgs.route("SG5Y") is None
    assert spec()["bar_type"] == "close" and spec()["second_feed"] == "curve"
    raw = (HEADER + f"{END},mgs,5y,2,10\n{START},gii,5y,99,1\n"
           f"{START},mgs,10y,4,1\n{START},mgs,30y,5,1\n"
           f"{START},mgs,5y,1,10\n2000-01-04,mgs,5y,33,0\n"
           "2000-01-06,mgs,5y,44,1\n").encode()
    indicative = ("date,description,tenor,category,yield\n" + "".join(
        f"{day},MGS,5 YEARS,Government Securities (Conventional) New,{value}\n"
        for day, value in [(START, 1.02), ("2000-01-04", 7), (END, 2.03)])).encode()
    calls = []

    def load(url, **kwargs):
        calls.append(url)
        return {mgs.URL: raw, spec()["second_source_url"]: indicative}[url]

    monkeypatch.setattr(curves.transport, "get_bytes", load)
    ctx = context()
    batch = mgs.fetch(ctx, spec(), START, END)
    assert batch["primary"] == [[START, None, None, None, 100], [END, None, None, None, 200]]
    assert not batch["prefix"] and not batch["rolls"]
    assert batch["warnings"] == ["mgs_no_traded_close_1"]
    check = engine.compare(spec(), engine.normal(batch["primary"], END), engine.normal(batch["secondary"], END))
    assert check["overlap"] == 2 and check["dates"] == [END]
    for key, bp in (("MY10Y", 400), ("MY30Y", 500)):
        packet = mgs.fetch(ctx, spec(key), START, END)
        assert packet["primary"] == [[START, None, None, None, bp]]
        assert packet["warnings"] == ["no_second_observations"]
    assert calls == [mgs.URL, spec()["second_source_url"]]


def test_indicative_cannot_replace_missing_trade(monkeypatch):
    raw = (HEADER + f"{START},mgs,5y,,\n{END},mgs,5y,1,10\n").encode()

    def load(ctx, url):
        if url != mgs.URL:
            raise TimeoutError()
        return raw

    monkeypatch.setattr(curves, "_get", load)
    batch = mgs.fetch(context(), spec(), START, END)
    assert batch["primary"] == [[END, None, None, None, 100]]
    assert not batch["secondary"] and "second_unavailable" in batch["warnings"]
    with pytest.raises(ValueError, match="No dated"):
        mgs.fetch(context(), spec(), START, START)
    with pytest.raises(ValueError, match="Unrecognised"):
        mgs.fetch(context(), dict(spec(), symbol="gii 5y"), START, END)


def test_bad_or_ambiguous_mgs_data_are_rejected():
    with pytest.raises(ValueError, match="columns"):
        mgs._panel(b"date,price\n")
    with pytest.raises(ValueError, match="Duplicate"):
        mgs._panel((HEADER + f"{START},mgs,5y,1,1\n" * 2).encode())
    with pytest.raises(ValueError, match="Invalid"):
        mgs._panel((HEADER + f"{START},mgs,5y,nan,1\n").encode())
