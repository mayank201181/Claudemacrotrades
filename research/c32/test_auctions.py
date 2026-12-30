"""Synthetic tests only. No archive, network, market calculations or SQL."""
from hashlib import sha256
import json

import numpy as np
import pandas as pd
import pytest

from research.c32 import auctions as a


def test_nominal_reopening_residual_and_announcement_day():
    def us(maturity, kind="Note", indexed="No", floating="No", announce="2012-01-12"):
        return {"Security Type": kind, "Auction Date": "2012-01-18",
                "Maturity Date": maturity, "Announcement Date": announce,
                "Inflation Index Security": indexed, "Floating Rate": floating,
                "Bid To Cover Ratio": "2.12"}

    result = a._us(pd.DataFrame([
        us("2021-11-15"), us("2042-05-15", kind="Bond"),
        us("2022-03-15", indexed="Yes"), us("2022-03-15", floating="Yes"),
        us("2022-03-15", announce="2012-01-18"), us("2015-01-15"),
        us("2042-01-15", kind="Note"),
    ]))
    assert result.market.tolist() == ["US10", "US30"]
    assert result["tail"].isna().all()
    assert result.cover.tolist() == [2.12, 2.12]


def test_calendar_falls_on_issuer_date_and_never_uses_forecast():
    def entry(title="10-Year Note Auction Bid-to-Cover", actual=2.02):
        return dict(title=title, actual=actual, forecast=2.1, date="2011-02-03T00:30:00Z",
                    source="Department of the Treasury")

    frame = pd.DataFrame([entry(), entry(actual=None), entry("10-Year TIPS Auction Bid-to-Cover")])
    result = a._calendar(frame)
    assert result.date.tolist() == [pd.Timestamp("2011-02-02")]
    assert result.cover.tolist() == [2.02]


def test_archive_extension_checks_overlap_date_value_and_duplicates():
    base = pd.DataFrame(dict(market=["US30"], date=pd.to_datetime(["2010-01-21"]),
                             cover=[2.2], source="original"))
    new = pd.DataFrame(dict(market=["US30", "US30"], date=pd.to_datetime(["2010-01-21", "2010-02-18"]),
                            cover=[2.2, 2.4], source="other"))
    result = a._extend(base, new, ["cover"], "2010-01-01")
    assert result.source.tolist() == ["original", "other"]
    with pytest.raises(ValueError, match="archive mismatch"):
        a._extend(base, new.assign(cover=[2.3, 2.4]), ["cover"], "2010-01-01")
    with pytest.raises(ValueError, match="Date mismatch"):
        a._extend(base, new.iloc[1:], ["cover"], "2010-01-01")
    with pytest.raises(pd.errors.MergeError):
        a._extend(base, pd.concat([new, new]), ["cover"], "2010-01-01")


def _de(isin, bids, award, process="M-A", issue="Bund", mat="2043-01-15"):
    r = [None] * 21
    r[1], r[2], r[3], r[5], r[6] = pd.Timestamp("2013-01-09"), isin, issue, pd.Timestamp(mat), "30 Y"
    r[9], r[10], r[13], r[18] = process, bids, award, round(bids / award, 1)
    return r


def test_german_multi_isin_is_one_tender_weighted_by_allotment():
    tranches = {}
    result = a._germany([
        _de("A", 120, 100), _de("B", 600, 300),
        _de("A", 500, 200, process="OH"), _de("C", 500, 200, process="Syn"),
        _de("D", 400, 200, issue="ILB"), _de("E", 400, 200, mat="2024-04-05"),
    ], tranches)
    assert tranches == {("DE30", pd.Timestamp("2013-01-09")): [1.2, 2.0]}
    assert result.market.tolist() == ["DE30"]
    assert result.cover.item() == 1.8
    assert result["tail"].isna().all()
    with pytest.raises(ValueError, match="Duplicate German issue"):
        a._germany([_de("A", 120, 100)] * 2)
    mislabel = _de("A", 120, 100)
    mislabel[18] = 1.4
    with pytest.raises(ValueError, match="Unexpected Bund"):
        a._germany([mislabel])


def test_gilt_uses_actual_redemption_and_excludes_linkers():
    names = {"A": "2044-05-24", "B": "2022-06-30", "C": "2030-01-15"}
    records = [("2013-04-10", n, 2.1, "0.6") for n in ["A", "B", "C", "INDEX-LINKED"]]
    result = a._gilts(records, names, "test")
    assert result.market.tolist() == ["UK30", "UK10"]
    assert result["tail"].tolist() == [.6, .6]
    with pytest.raises(KeyError):
        a._gilts([("2013-02-13", "unmapped", 1.3, ".4")], names, "test")


def test_mof_tail_uses_percentage_points_and_uniform_auction_is_missing():
    d = "2008-01-23"
    result = a._jgb(d, 20, 1800, 500, "1.28", "1.247", "X")
    assert result[2:4] == [3.6, 3.3]
    assert np.isnan(a._jgb(d, 30, 1800, 500, "1.28", "―", "X")[3])
    assert np.isnan(a._jgb(d, 40, 1800, 500, "1.28", "1.24", "X")[3])
    with pytest.raises(ValueError, match="Negative auction tail"):
        a._jgb(d, 10, 1800, 500, "1.24", "1.28", "X")
    with pytest.raises(ValueError, match="Invalid competitive allotment"):
        a._jgb(d, 10, 300, 500, "1.28", "1.24", "X")


def test_mof_notice_html_strict_security_date_and_main_tender():
    fields = ["Security", "Issue Number", "Auction Date", "Issue Date", "Maturity Date", "Coupon",
              "Amounts of Competitive Bids", "Amounts of Bids Accepted", "Price",
              "Yield at the<br>Lowest Accepted Price", "Allotment", "Average price",
              "Yield at the Average Price", "Non-price competitive auction II"]
    values = ["10-Year", 3, "3/2/2010", "3/3/2010", "3/20/2020", "2.0%",
              "6,250", "2,500", "100", "2.0%", "75%", "101", "1.90%", "500"]
    blob = "".join("<tr>" + "".join(f"<td>{v}</td>" for v in r) + "</tr>"
                   for r in [fields, values]).encode()
    assert a._notice(blob, "20100302", 10)[2:4] == [2.5, 10.0]
    with pytest.raises(ValueError, match="Unexpected MOF date"):
        a._notice(blob, "20100303", 10)
    with pytest.raises(ValueError, match="Changed MOF table"):
        a._notice(blob, "20100302", 30)


def test_cache_outside_repo_preserves_time_and_rejects_tampering(tmp_path, monkeypatch):
    with pytest.raises(ValueError, match="outside"):
        a.fetch(a.REPO)
    raw = b"synthetic auction input"
    digest = sha256(raw).hexdigest()
    monkeypatch.setattr(a, "SOURCES", {"file.csv": ("example", digest)})
    monkeypatch.setattr(a, "_fetch", lambda n, url, pin: (raw, url))
    first = a.fetch(tmp_path)
    assert first.equals(a.fetch(tmp_path))
    folder = tmp_path / "auctions"
    assert json.loads((folder / "file.csv.json").read_bytes())["sha256"] == digest
    (folder / "file.csv").write_bytes(b"modified")
    with pytest.raises(ValueError, match="Changed auction file"):
        a.fetch(tmp_path)


def test_mof_replay_allows_navigation_but_no_table_change(monkeypatch):
    day = "20100302"
    html = b"<tr><td>Issue</td></tr><tr><td>5</td></tr>"
    semantic = sha256(b'[["Issue"],["5"]]').hexdigest()
    monkeypatch.setattr(a, "TABLE_PINS", {day: semantic})
    pin = sha256(html).hexdigest()
    assert a._matches(day + ".html", b"<nav>New</nav>" + html, pin)
    assert not a._matches(day + ".html", html.replace(b"5", b"4"), pin)
    assert not a._matches("unrelated.bin", html + b" ", pin)
