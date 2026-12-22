"""Exercise the embedded read-only expressions on generated rows without a server."""
from pathlib import Path
import re
import sqlite3


def test_lookback_is_in_closes_per_asset():
    prompt = Path("scripts/macro_sleeve/task_prompt.txt").read_text()
    sql = next(q for q in prompt.split("`") if q.startswith("select asset_id, d, value from"))
    # Use a fixed Sunday and every other day, making the series deliberately sparse.
    sql = sql.replace("dash.trend_px", "sparse").replace("current_date - 130", "300 - 130")
    with sqlite3.connect(":memory:") as db:
        rows = db.execute("""
            with recursive idx(n) as (values(0) union all select n+2 from idx where n < 300),
            sparse(asset_id, d, value) as (
              select 'a', n, nullif(n, 298) from idx
              union all select 'b', n, n from idx where n < 16)
        """ + sql).fetchall()
    assert [d for key, d, v in rows if key == "a"] == [*range(100, 298, 2), 300]
    assert [d for key, d, v in rows if key == "b"] == list(range(0, 16, 2))
    assert "fewer than 100" in prompt


def test_fallback_uses_valid_contract_codes_and_the_price_sign():
    sql = Path("scripts/weekly_review/trend_cut.sql").read_text()
    projection = sql.split("t.first_seen::date d, t.meta,", 1)[1].split("from dash.trades", 1)[0]
    with sqlite3.connect(":memory:") as db:
        db.create_function("regexp", 2, lambda pattern, symbol: bool(re.search(pattern, symbol)))
        def read(symbol):
            return db.execute("select " + projection.replace(" ~ ", " regexp ") +
                              " from (select ? proxy) t", (symbol,)).fetchone()
        for root, label in (("NG", "NATGAS"), ("CL", "WTI"), ("BZ", "BRENT")):
            for month in ("F27", "G27", "H27", "Z28"):
                assert read(root + month + ".NYM") == (label, 1)
        # all_ens is in bond-price terms: long the future is with a plus, long the yield is against it (22 Dec 2026)
        assert read("ZNM27.CBT") == ("UST10Y", 1)
        assert read("^TNX") == ("UST10Y", -1)
        assert read("EURUSD=X") == ("EURUSD", 1)
        assert read("ESM27.CME") == ("SPX", 1)
        for invalid in ("CLG27.CBT", "CLA27.NYM", "CLG2.NYM", "CL.NYM", "CLG27xNYM", "ZNG27.CBT"):
            assert read(invalid)[0] is None
