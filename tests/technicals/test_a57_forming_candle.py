"""A57-016: a daily Yahoo candle fetched while its session was still trading is not read back as a close."""
import gzip, json
import pandas as pd

from technicals.feeds import forming_day, yahoo_frame


def _resp(ts, t, start, end):
    return {"chart": {"result": [{
        "meta": {"symbol": "^GDAXI", "exchangeTimezoneName": "Europe/Berlin", "regularMarketTime": t,
                 "currentTradingPeriod": {"regular": {"start": start, "end": end}}},
        "timestamp": ts, "indicators": {"quote": [{k: [100.0] * len(ts) for k in ("open", "high", "low", "close")}]}}]}}


def test_forming_day_and_frame(tmp_path, monkeypatch):
    import technicals.feeds as f
    monkeypatch.setattr(f, "yahoo_matches", lambda s, m: True)
    d10, d11 = 1796889600, 1796976000  # 08:00 UTC on 10 and 11 Dec 2026 (session opens)
    end11 = 1797006600
    during = _resp([d10, d11], end11 - 7200, d11, end11)
    meta = during["chart"]["result"][0]["meta"]
    assert forming_day(meta, "Europe/Berlin", end11 - 7200) == pd.Timestamp("2026-12-11")
    assert forming_day(meta, "Europe/Berlin", end11 + 60) is None  # fetched after the close: kept, even if Yahoo's last trade is earlier
    assert forming_day(meta, "Europe/Berlin", None) is None  # no fetch time: old behaviour
    after = _resp([d10, d11], end11 - 60, d11, end11)
    p = tmp_path / "raw" / "yahoo_day" / "DAX"
    p.mkdir(parents=True)
    (p / "a.json.gz").write_bytes(gzip.compress(json.dumps(during).encode()))
    (p / "a.fetched").write_text(str(end11 - 7200))
    frame, _ = yahoo_frame("DAX", tmp_path, False)
    assert frame.index[-1] == pd.Timestamp("2026-12-10")
    (p / "b.json.gz").write_bytes(gzip.compress(json.dumps(after).encode()))
    (p / "b.fetched").write_text(str(end11 + 600))
    frame, _ = yahoo_frame("DAX", tmp_path, False)
    assert frame.index[-1] == pd.Timestamp("2026-12-11")
