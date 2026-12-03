"""Regression checks for the data-branch boundary. Run from the integrated repo root."""

import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from technicals.audit import audit_output
from technicals.publish import make_brief, publish


class PublicationBoundary(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.private = root / "private"
        self.private.mkdir()
        self.out = root / "out"
        coverage = self.private / "coverage.csv"
        coverage.write_text(
            "asset,asset_class,source,first,last,rows,status,reason,expected,last_week\n"
            "EURUSD,FX G10,,,,0,unavailable,timeout,2025-01-07,\n"
        )
        self.frozen = root / "base_rates.csv"
        self.frozen.write_text(
            "asset,asset_class,signal,timeframe,direction,is_n,is_hit,is_mean,q,"
            "oos_n,oos_hit,oos_mean,label,rc_p,oos_net\n"
            "EURUSD,FX G10,sma50_state,D,long,0,,,,0,,,NO EDGE,,\n"
        )
        publish(self.private, self.out, self.frozen, "2025-01-07")

    def tearDown(self):
        self.tmp.cleanup()

    def test_unavailable_asset_retains_catalogue_and_does_not_fire(self):
        report = audit_output(self.out)
        self.assertGreater(report["signals_per_asset"], 20)
        self.assertEqual(report["live"], 0)
        data = json.loads((self.out / "assets/EURUSD.json").read_text())
        self.assertTrue(all(row[1] is None for row in data["rows"]))

    def test_close_only_fixing_has_live_states_and_no_atr_or_trade_statistics(self):
        directory = self.private / "states"
        directory.mkdir()
        dates = pd.bdate_range(end="2025-01-07", periods=400)
        pd.DataFrame({"date": dates, "close": range(1, len(dates) + 1)}).to_csv(
            directory / "EU2Y.csv", index=False
        )
        (self.private / "coverage.csv").write_text(
            "asset,asset_class,source,first,last,rows,status,reason,expected,last_week,bar_type\n"
            f"EU2Y,Rates,fixing,{dates[0].date()},2025-01-07,400,fresh,,2025-01-07,2025-01-03,close-only\n"
        )
        publish(self.private, self.out, self.frozen, "2025-01-07")
        index = json.loads((self.out / "index.json").read_bytes())
        shard = json.loads((self.out / "assets/EU2Y.json").read_bytes())
        self.assertEqual(shard["state"]["D"]["above50"], "Above")
        self.assertIsNone(shard["state"]["D"]["high52_atr"])
        bullish_sma = next(
            s["id"]
            for s in index["catalog"]
            if s["name"] == "Price vs SMA 50"
            and s["timeframe"] == "D"
            and s["direction"] == "long"
        )
        active = dict(zip(shard["columns"], shard["rows"][bullish_sma]))
        self.assertTrue(active["live"])
        self.assertIsNone(active["stop"])
        self.assertIsNone(active["n"])
        self.assertEqual(active["label"], "NO EDGE")

    def test_extra_hidden_price_payload_rejected(self):
        file = self.out / "assets/EURUSD.json"
        data = json.loads(file.read_text())
        data["state"]["D"]["close"] = 1.05
        file.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            audit_output(self.out)

    def test_hidden_payload_in_allowed_scalar_rejected(self):
        file = self.out / "assets/EURUSD.json"
        data = json.loads(file.read_text())
        data["state"]["D"]["above50"] = [1.04, 1.05]
        file.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            audit_output(self.out)

    def test_unknown_file_is_rejected(self):
        (self.out / "private.csv").write_text("date,price\n")
        with self.assertRaises(ValueError):
            audit_output(self.out)

    def test_brief_keeps_watches_and_passes_separate(self):
        idx = {
            "as_of": "2025-01-07",
            "build_id": "test",
            "catalog": [{"name": "Rule", "timeframe": "D", "direction": "long"}],
            "live": [
                ["EURUSD", 0, 0, 32, 0.625, 0.22, "PASS", 1, 2, "new"],
                ["EURGBP", 0, 0, 4, 0.75, 0.21, "WATCH", 1, 2, None],
                ["EURCHF", 0, 3, 44, 0.5, 0.17, "NO EDGE", 1, 2, None],
            ],
        }
        brief = make_brief(idx)
        self.assertEqual(
            brief["pass"][0]["reading"],
            "EURUSD Rule (D, long) fired 0 bars ago; OOS n=32, hit 62.5%, mean 0.220R; PASS",
        )
        self.assertEqual([r["asset"] for r in brief["watch"]], ["EURGBP"])
        self.assertEqual(len(brief["pass"]), 1)

    def test_existing_output_is_preserved_on_retry(self):
        previous = (self.out / "index.json").read_bytes()
        publish(self.private, self.out, self.frozen, "2025-01-07")
        with self.assertRaisesRegex(ValueError, "older snapshot"):
            publish(self.private, self.out, self.frozen, "2025-01-06")
        self.assertEqual(previous, (self.out / "index.json").read_bytes())
