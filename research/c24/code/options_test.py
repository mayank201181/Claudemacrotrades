"""Offline synthetic and calendar tests for the public C24 input loaders."""
from __future__ import annotations

from datetime import datetime
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

import pandas as pd

if __package__:
    from . import options, options_cot as cot, options_iv as iv
    from .options_fetch import Inputs, sha
else:
    import options
    import options_cot as cot
    import options_iv as iv
    from options_fetch import Inputs, sha


class MarkTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.closes = iv.us_closes().loc[["2026-07-01", "2026-12-24"]]

    def test_dst_shortened_session_and_cut(self):
        self.assertEqual(self.closes.dt.tz_convert("UTC").dt.strftime("%H:%M").tolist(),
                         ["20:00", "18:00"])
        for symbol, expected in [
            ("VIX1D", ["16:00", "13:00"]), ("OVX", ["14:30", "12:30"]),
            ("GVZ", ["13:30", "11:30"]), ("VXSLV", ["12:30", "11:30"]),
        ]:
            cuts = iv.marks(symbol, self.closes)
            self.assertEqual(cuts.dt.strftime("%H:%M").tolist(), expected)

    def test_reject_later_stub(self):
        for ticker, width in [("VIX", 60), ("VIX1D", 30), ("VXN", 30)]:
            for five, minutes in [(False, width), (True, 5)]:
                start = self.closes - pd.Timedelta(minutes=minutes)
                series = pd.Series([1, 2, 99, 99], index=pd.DatetimeIndex([*start, *self.closes]))
                result = iv.at_cash(series, ticker, self.closes, five=five)
                self.assertEqual(result.tolist(), [1, 2])

    def test_clock_verification(self):
        a = pd.Series(range(20), dtype=float)
        self.assertEqual(iv.verify_cash(a, a, a + 2, [1])["qa_early"], 1)
        with self.assertRaises(ValueError):
            iv.verify_cash(a, a + 1, a + 2, [])
        with self.assertRaises(ValueError):
            iv.verify_cash(a, a, a, [])

    def test_asset_pairing_rejects_late_mark(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "bars").mkdir()
            (root / "bars" / "SPX.csv").write_text(
                "date,zone,cut\n2026-12-24,America/New_York,13:00\n")
            (root / "iv.csv").write_text(
                "date,zone,cut,market,index\n2026-12-24,America/New_York,13:15,SPX,VIX1D_CASH\n")
            with self.assertRaises(ValueError):
                options.check_cuts(root)

    def test_stale_is_forward_only(self):
        values = pd.Series([1, 1, 1, 1, 2, 2, 1])
        mask = iv.stale_marks(values)
        self.assertEqual(mask.tolist(), [False, False, True, True, False, False, False])
        for count in range(1, len(values)):
            self.assertTrue(iv.stale_marks(values[:count]).equals(mask[:count]))

    def test_vendor_symbol_and_date_cutoff(self):
        meta = dict(symbol="^VIX9D", dataGranularity="1d", instrumentType="INDEX",
                    exchangeTimezoneName=iv.NY, longName="9 Day index")
        data = dict(meta=meta, timestamp=[1798140000], indicators={"quote": [{"close": [1]}]})
        self.assertEqual(iv.daily(data, "VIX9D", "1d").index.tolist(), ["2026-12-24"])
        with self.assertRaises(ValueError):
            iv.daily(data, "VIX", "1d")
        series = pd.Series([1, 2], index=["2026-12-24", "2026-12-25"])
        out = iv.frame("VIX", "SPX", series, "13:15", "test")
        self.assertEqual(out.date.tolist(), ["2026-12-24"])


class ReleaseTest(unittest.TestCase):
    def test_no_early_staging(self):
        d = "2026-12-21"
        for minute, expected in [(28, 30), (45, 45)]:
            tick = cot.archive_time(d, f"2026-12-23T15:{minute}:11-05:00")
            self.assertEqual(tick.minute, expected)
            if minute < 30:
                self.assertEqual(tick.second, 0)
        self.assertIsNone(cot.archive_time("2024-01-02", "2024-10-22T15:20:00-04:00"))

    def test_delays_and_cutoff(self):
        self.assertIsNone(cot.release("2004-06-08", {}, {})[0])
        self.assertIsNone(cot.release("2006-12-26", {}, {})[0])
        self.assertIsNone(cot.release("2013-10-01", {}, {})[0])
        self.assertIsNone(cot.release("2019-01-08", {}, {})[0])
        self.assertIsNone(cot.release("2026-12-23", {}, {})[0])
        self.assertEqual(cot.release("2026-12-21", {}, {})[0], "2026-12-23T20:30:00+00:00")
        self.assertEqual(cot.release("2014-07-01", {}, cot.NOTICES)[0], "2014-07-04T19:30:00+00:00")
        obs = datetime.fromisoformat("2025-12-31T15:30:31-05:00")
        value = cot.release("2025-12-23", {"2025-12-23": obs}, {"2025-12-23": "2025-12-29"})
        self.assertEqual(value, ("2025-12-31T20:30:31+00:00", "exception and archive"))

    def test_revisions_market_specific(self):
        x = pd.DataFrame({"code": ["067651", "099741", "1170E1", "099741"],
                          "asof": ["2008-02-12", "2008-02-12", "2009-11-17", "2010-05-18"]})
        self.assertEqual(cot.omit_revisions(x).tolist(), [True, False, True, True])

    def test_zip_layout_and_contract_code(self):
        def payload(n):
            header = ("Market and Exchange Names,x,As of Date in Form YYYY-MM-DD,"
                      "CFTC Contract Market Code,x,x,x,x,Noncommercial Positions-Long (All),"
                      "Noncommercial Positions-Short (All)\n")
            raw = BytesIO()
            with ZipFile(raw, "w") as archive:
                archive.writestr("report.txt", header + n * "Test,x,2010-05-18,099741,x,x,x,x,10,4\n")
            return raw.getvalue()
        self.assertEqual(cot.annual(payload(1), 2010).code.iloc[0], "099741")
        with self.assertRaises(ValueError):
            cot.annual(payload(2), 2010)

    def test_offline_input_integrity(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            source = Inputs(root, offline=True)
            url = iv.YAHOO + "dummy"
            path = root / sha(url.encode())
            path.write_bytes(b"updated")
            path.with_suffix(".json").write_text(json.dumps(
                {"sha256": sha(b"old"), "url": url, "status": 200, "utc": None}))
            with self.assertRaises(ValueError):
                source.get("dummy", url, "test")
            with self.assertRaises(ValueError):
                source.get("unknown", "https://example.invalid", "test")
            with self.assertRaises(FileNotFoundError):
                source.get("missing", url + "x", "test")


if __name__ == "__main__":
    unittest.main()
