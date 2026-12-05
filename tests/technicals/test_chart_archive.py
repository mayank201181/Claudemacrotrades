"""Private chart windows, retained rate provenance, and complete activation ordering."""
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

import pandas as pd

from technicals import chart_archive as charts


class ChartArchiveTests(TestCase):
    def test_server_manifest_allowlist_matches_the_data_catalogue(self):
        path = Path(__file__).resolve().parents[2] / "site" / "lib" / "chart-assets.json"
        self.assertEqual(json.loads(path.read_text()), sorted(charts.feeds.assets()))

    def test_export_refuses_real_checkouts_including_data_only_branches(self):
        with TemporaryDirectory() as directory:
            base = Path(directory)
            marker = base / ".git"
            marker.mkdir()
            charts.private_dir(base / "before-checkout")
            (marker / "HEAD").write_text("ref: refs/heads/technicals-data")
            with self.assertRaises(ValueError):
                charts.private_dir(base / "private")
            (marker / "HEAD").unlink()
            marker.rmdir()
            marker.write_text("gitdir: /other/repo/.git/worktrees/data")
            with self.assertRaises(ValueError):
                charts.private_dir(base / "private")

    def test_calendar_windows_and_short_history(self):
        dates = pd.bdate_range("2021-01-01", "2023-01-02")
        rows = [[str(day.date())] for day in dates]
        windows = charts.window_dates(rows)
        self.assertEqual(windows["2Y"], [1, "2021-01-04"])
        self.assertEqual(windows["1M"][1], "2022-12-02")
        self.assertNotIn("5Y", windows)
        self.assertEqual(charts.window_dates(rows[-5:]), {"ALL": [0, rows[-5][0]]})
        self.assertEqual(charts.window_dates([]), {})

    def test_retained_rates_require_identical_indicator_card_and_native_cache(self):
        with TemporaryDirectory() as directory:
            root = Path(directory) / "private"
            public = Path(directory) / "public"
            cards = public / "indicator-assets"
            cards.mkdir(parents=True)
            symbol = sorted(charts.BONDS)[0]
            path = cards / (symbol + ".json")
            path.write_text('{"rows":{}}')
            dates = pd.bdate_range("2025-01-01", periods=200)
            frame = pd.DataFrame({k: range(len(dates)) for k in ("open", "high", "low", "close")}, index=dates)
            weekly = frame[frame.index.weekday == 4]
            meta = {"id": symbol, "barType": "ohlc", "daily": str(dates[-1].date()),
                    "weekly": str(weekly.index[-1].date()), "weeklySession": str(weekly.index[-1].date()),
                    "name": symbol, "status": "fresh", "weeklyStatus": "fresh"}
            with mock.patch.object(charts, "load_frames", return_value={"D": frame, "W": weekly}):
                original = charts.make_shard(root, public, {"unit": "bp"}, meta)
            meta.update(status="stale", weeklyStatus="stale", retained=True)
            with mock.patch.object(charts, "load_frames", return_value={"D": None, "W": None}):
                retained = charts.make_shard(root, public, {"unit": "bp"}, meta)
                self.assertEqual(retained["bars"], original["bars"])
                self.assertEqual(retained["status"], {"D": "stale", "W": "stale"})
                path.write_text('{"rows":{"changed":true}}')
                missing = charts.make_shard(root, public, {"unit": "bp"}, meta)
                self.assertEqual(missing["bars"], {"D": [], "W": []})
                self.assertEqual(missing["status"], {"D": "unavailable", "W": "unavailable"})

    def test_corrupted_generation_never_activates(self):
        with TemporaryDirectory() as directory:
            public, output = (Path(directory) / p for p in ("public", "private"))
            public.mkdir()
            build = "e" * 20
            generation = output / build
            generation.mkdir(parents=True)
            assets = sorted(charts.feeds.assets())
            snapshot = "2026-12-04T20:00:00+00:00"
            index = {"schema": 1, "build_id": build, "snapshot_utc": snapshot, "assets": [{"id": a} for a in assets]}
            (public / "indicators.json").write_text(json.dumps(index))
            hashes = {}
            for asset in assets:
                body = gzip.compress(asset.encode())
                hashes[asset] = charts.digest(body)
                (generation / (asset + ".json.gz")).write_bytes(body)
            (generation / "manifest.json").write_text(json.dumps({"build": build, "snapshot": snapshot, "assets": hashes}))
            with mock.patch.object(charts, "oidc_token", return_value="fixture"), mock.patch.object(charts, "send") as send:
                self.assertEqual(charts.upload(public, output)["assets"], len(assets))
                self.assertEqual(send.call_count, len(assets) + 1)
                self.assertEqual(send.call_args_list[-1].args[0]["op"], "activate")
                self.assertEqual(json.loads(send.call_args_list[-1].args[2]), {"assets": hashes})
                send.reset_mock()
                (generation / (assets[0] + ".json.gz")).write_bytes(b"damaged")
                with self.assertRaises(ValueError):
                    charts.upload(public, output)
                self.assertTrue(all(call.args[0]["op"] != "activate" for call in send.call_args_list))


    def test_study_parts_are_staged_by_digest_before_activation(self):
        with TemporaryDirectory() as directory:
            public, output = (Path(directory) / p for p in ("public", "private"))
            public.mkdir()
            build, snapshot = "a" * 20, "2026-12-04T20:00:00+00:00"
            release = output / build
            (release / "parts").mkdir(parents=True)
            assets = sorted(charts.feeds.assets())
            index = {"schema": 1, "build_id": build, "snapshot_utc": snapshot, "assets": [{"id": a} for a in assets]}
            (public / "indicators.json").write_text(json.dumps(index))
            body = b"generated study fixture"
            fingerprint = charts.digest(body)
            hashes, parts = {}, {}
            for asset in assets:
                encoded = gzip.compress(asset.encode())
                (release / (asset + ".json.gz")).write_bytes(encoded)
                hashes[asset] = charts.digest(encoded)
                parts[asset] = [fingerprint]
            study_file = release / "parts" / (fingerprint + ".gz")
            study_file.write_bytes(body)
            (release / "manifest.json").write_text(json.dumps({
                "build": build, "snapshot": snapshot, "assets": hashes, "parts": parts,
            }))
            with mock.patch.object(charts, "oidc_token", return_value="fixture"), mock.patch.object(charts, "send") as send:
                charts.upload(public, output)
                self.assertEqual(len(send.call_args_list), len(assets) * 2 + 1)
                self.assertEqual(send.call_args_list[-1].args[0]["op"], "activate")
                self.assertEqual(json.loads(send.call_args_list[-1].args[2])["parts"], parts)
                for asset in assets:
                    ops = [call.args[0]["op"] for call in send.call_args_list if call.args[0].get("asset") == asset]
                    self.assertEqual(ops, ["stage-study", "stage"])
                study_file.write_bytes(b"corrupt")
                send.reset_mock()
                with self.assertRaisesRegex(ValueError, "Study object failed integrity"):
                    charts.upload(public, output)
                self.assertFalse(send.called)
