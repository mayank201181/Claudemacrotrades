"""Replay the notice ledger and catch direction, clock, calendar and revision errors."""

import csv
import unittest
from collections import Counter
from datetime import date
from pathlib import Path

from .prepare_norway import (
    build,
    check_terms,
    material_change,
    month_before,
    parse_api,
    workdays,
)

SOURCE = Path(__file__).with_name("norway_input.csv")


class TestNorway(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = build(SOURCE)
        cls.by_id = {r["id"]: r for r in cls.records}

    def test_announcements(self):
        groups = Counter((r["release_class"], r["original"]) for r in self.records)
        self.assertEqual(
            groups,
            {
                ("monthly", "yes"): 269,
                ("monthly", "no"): 55,
                ("revision", "yes"): 4,
                ("revision", "no"): 1,
                ("restart", "yes"): 1,
            },
        )
        self.assertEqual(len(self.by_id), 330)
        self.assertEqual(sum(not r["sign"] for r in self.records), 60)
        for r in self.records:
            self.assertLessEqual(r["news"], r["start"])
            self.assertLessEqual(r["start"], r["end"])
            self.assertEqual(r["sign"] * r["daily_m"], r["net_nok_m"])
            self.assertEqual(r["government_nok_m"] + r["funding_nok_m"], r["net_nok_m"])
            self.assertTrue(r["sentence"])
            if r["prior_id"]:
                prior = self.by_id[r["prior_id"]]
                self.assertLess(prior["news"], r["news"])
                self.assertEqual(r["delta_nok_m"], r["net_nok_m"] - prior["net_nok_m"])
            else:
                self.assertIn(r["id"], {"NO199903", "NO200001"})

    def test_schedule(self):
        self.assertEqual(month_before("2016-01"), "2015-12")
        self.assertEqual(workdays("2016-01")[0], date(2016, 1, 4))
        self.assertEqual(len(workdays("2016-03")), 20)
        self.assertEqual(len(workdays("2015-12", last=11)), 9)
        self.assertEqual(self.by_id["NO202605"]["api_start"], "2026-05-01")
        self.assertEqual(self.by_id["NO202605"]["start"], "2026-05-04")
        self.assertEqual(self.by_id["NO202409"]["start"], "2024-09-02")
        self.assertEqual(self.by_id["NO202612"]["end"], "2026-12-11")
        self.assertEqual(self.by_id["NO201712"]["end"], "2017-12-15")
        self.assertEqual(self.by_id["NO200212"]["ex_post_end"], "2002-12-23")

    def test_published_clock_overrides(self):
        corrections = [r["news"] for r in self.records if r["api_mismatch"] == "yes"]
        self.assertEqual(
            corrections,
            [
                "2004-12-30",
                "2009-12-30",
                "2010-12-30",
                "2012-12-28",
                "2013-12-30",
                "2014-12-30",
                "2015-12-30",
            ],
        )
        self.assertEqual(self.by_id["NO201712"]["hour"], "10:37")
        self.assertEqual(self.by_id["NO199903"]["hour"], "")
        self.assertEqual(self.by_id["NO200305R"]["hour"], "")
        self.assertEqual(self.by_id["NO202003R"]["hour"], "08:00")
        self.assertEqual(self.by_id["NO200810R"]["hour"], "15:45")
        self.assertEqual(self.by_id["NO202011R"]["hour"], "09:00")
        self.assertEqual(self.by_id["NO202111R"]["hour"], "12:00")
        self.assertEqual([r["id"] for r in self.records if r["date_conflict"] == "yes"], ["NO200204"])
        self.assertEqual(sum(r["hour"] == "10:00" and r["firm_news"] == "yes" for r in self.records), 268)

    def test_step_changes(self):
        self.assertEqual(material_change(None, 500), "")
        self.assertEqual(material_change(-250, -375), "yes")
        self.assertEqual(material_change(-250, -126), "no")
        self.assertEqual(material_change(100, -100), "yes")
        self.assertEqual(material_change(100, 0), "yes")
        self.assertEqual(material_change(0, -100), "yes")
        self.assertEqual(material_change(0, 0), "no")
        self.assertEqual(self.by_id["NO200408"]["delta_nok_m"], 150)
        self.assertEqual(self.by_id["NO200408"]["change50"], "yes")
        self.assertEqual(self.by_id["NO202209"]["delta_nok_m"], -2000)
        self.assertEqual(self.by_id["NO202202"]["delta_nok_m"], -250)
        self.assertEqual(self.by_id["NO202202"]["start"], "2022-02-01")
        self.assertEqual(self.by_id["NO202202"]["end"], "2022-02-28")

    def test_intra_month_replacements(self):
        self.assertEqual(self.by_id["NO200305"]["net_nok_m"], -130)
        self.assertEqual(self.by_id["NO200305R"]["net_nok_m"], 0)
        self.assertEqual(self.by_id["NO200810"]["ex_post_end"], "2008-10-22")
        self.assertEqual(self.by_id["NO200810"]["end"], "2008-10-31")
        self.assertEqual(self.by_id["NO200811"]["prior_nok_m"], -620)
        self.assertEqual(self.by_id["NO202003R"]["delta_nok_m"], 1100)
        self.assertEqual(self.by_id["NO202004"]["prior_nok_m"], 1600)
        self.assertEqual(self.by_id["NO202011R"]["net_nok_m"], 500)
        self.assertEqual(self.by_id["NO202111R"]["start"], "2021-11-19")
        self.assertEqual(self.by_id["NO202112"]["prior_nok_m"], 0)
        self.assertEqual(sum(bool(r["replaced_on"]) for r in self.records), 5)

    def test_netting(self):
        legs = {r["month"]: r["funding_nok_m"] for r in self.records if r["funding_nok_m"]}
        self.assertEqual(Counter(legs.values()), {126: 12, 124: 10})
        self.assertEqual(self.by_id["NO202504"]["government_nok_m"], -100)
        self.assertEqual(self.by_id["NO202504"]["net_nok_m"], 26)
        self.assertEqual(self.by_id["NO202511"]["net_nok_m"], -24)
        self.assertEqual(self.by_id["NO202603"]["delta_nok_m"], -2)
        self.assertEqual(self.by_id["NO202609"]["delta_nok_m"], -650)
        self.assertEqual(self.by_id["NO202609"]["prior_original"], "yes")

    def test_conflicting_source_fails(self):
        with SOURCE.open(encoding="utf-8") as f:
            doc = next(r for r in csv.DictReader(f) if r["press_day"] == "2026-08-31")
        self.assertEqual(parse_api(doc["api_row"])[-1], -300)
        with self.assertRaises(ValueError):
            parse_api(doc["api_row"].replace("B;Kjøp", "S;Kjøp"))
        with self.assertRaises(ValueError):
            check_terms("2026-09", -300, doc["terms"].replace("176", "177"), doc["other_terms"])
        with self.assertRaises(ValueError):
            check_terms("2026-09", -300, doc["terms"], doc["other_terms"].replace("124", "125"))


if __name__ == "__main__":
    unittest.main()
