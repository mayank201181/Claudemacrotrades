"""Offline invariants for Money due. These are publisher checks, not C29 market tests."""
import csv
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from io import BytesIO
import json
import unittest

import openpyxl

from flowcal import build, dividends, feeds, japan, operations, treasury
from flowcal.model import DAY, HERE, TURNOVER, dividend, flow, hand, last_close, number, singapore, size, stamp, website


NOW = datetime(2026, 12, 27, 2, 15, tzinfo=UTC)
TODAY = NOW.date()
DOC = "https://example.org/dividend"


def notice(day="2027-01-08", **kw):
    return dividend("notice", day, "KRW", "Example", DOC, "Exchange", **kw)


def keep(today, get):
    return feeds.Report([dividend("other", "2027-01-08", "USD", "Other", DOC, "Other", amount=1)])


def edition(reader, *, previous=None, now=NOW, notices=None, rates=None, get=None):
    return build.build(now, previous=previous, readers={"test": ("Test", reader), "keep": ("Other", keep)},
                       notices=notices or [], rates={} if rates is None else rates, get=get)


def read(today, get):
    return feeds.Report([notice(amount=900, share=.2, basis="exchange", note="Depository report.")])


def failed(today, get):
    raise TimeoutError("never disclose the response body")


class Reliability(unittest.TestCase):
    def test_outage_does_not_reset_the_clock(self):
        original = edition(read)
        prev = original
        for hours in (1, 72, 168, 169):
            prev = edition(failed, previous=prev, now=NOW + timedelta(hours=hours))
            self.assertEqual(len(prev["rows"]), 2 if hours <= 168 else 1)
            self.assertEqual(prev["sources"]["test"]["state"], "carried" if hours <= 168 else "unavailable")
            self.assertEqual(prev["sources"]["test"]["read_at"], stamp(NOW))
            self.assertNotIn("never disclose", json.dumps(prev))
            for r in prev["rows"]:
                self.assertEqual(r["carried"], r["provider"] == "test")
        self.assertEqual(edition(read, previous=prev, now=NOW + DAY * 8)["sources"]["test"]["state"], "ok")
        self.assertFalse(any(r["carried"] for r in original["rows"]))

    def test_empty_response_is_different_from_no_live_payments(self):
        previous = edition(read)
        for raw in (b"", b"TIME_PERIOD,UNIT\n", b"<html>try later</html>"):
            result = edition(operations.eurosystem, previous=previous, get=lambda url: raw)
            self.assertEqual(result["sources"]["test"]["state"], "carried")
        clean = edition(lambda *_: feeds.Report([]), previous=previous)
        self.assertEqual(clean["sources"]["test"]["state"], "ok")
        self.assertEqual([r["id"] for r in clean["rows"]], ["other"])

    def test_whole_failure_cannot_publish_new_date(self):
        with self.assertRaisesRegex(ValueError, "no automatic reader"):
            build.build(NOW, readers={"test": ("Test", failed)}, notices=[], previous=edition(read), rates={})
        with self.assertRaisesRegex(ValueError, "empty file"):
            build.build(NOW, readers={"test": ("Test", lambda *_: feeds.Report([]))}, notices=[], rates={})

    def test_revised_day_replaces_both_the_prior_edition_and_an_old_hand_date(self):
        prior = edition(read)
        def moved(*_):
            return feeds.Report([notice("2027-01-15", amount=900, share=.1, basis="company", note="Issued.")])

        result = edition(moved, previous=prior)
        self.assertEqual([r["date"] for r in result["rows"] if r["id"] == "notice"], ["2027-01-15"])
        result = edition(moved, previous=prior, notices=[dict(notice(amount=900), checked=str(TODAY))])
        r, = [r for r in result["rows"] if r["id"] == "notice"]
        self.assertEqual(r["date"], "2027-01-15")
        self.assertEqual(r["disagreement"], ["2027-01-08"])
        self.assertIsNone(r["fraction"])
        self.assertEqual(r["status"], "expected")

    def test_superseded_hand_day_cannot_return_during_outage_or_after_payment(self):
        manual = dict(notice("2027-01-15", amount=900), checked=str(TODAY))
        prior = edition(read, notices=[manual])
        self.assertIn("notice", prior["superseded"])
        stale = edition(failed, previous=prior, notices=[manual], now=NOW + DAY)
        r, = [r for r in stale["rows"] if r["id"] == "notice"]
        self.assertTrue(r["carried"])
        self.assertEqual(r["date"], "2027-01-08")
        self.assertEqual(r["disagreement"], ["2027-01-15"])
        expired = edition(failed, previous=stale, now=NOW + DAY * 8, notices=[manual])
        self.assertNotIn("notice", {r["id"] for r in expired["rows"]})
        cleared = edition(lambda *_: feeds.Report([]), previous=expired, now=NOW + DAY * 9, notices=[manual])
        self.assertNotIn("notice", {r["id"] for r in cleared["rows"]})
        checked = dict(manual, checked=str(TODAY + DAY * 9))
        current = edition(lambda *_: feeds.Report([]), previous=cleared, now=NOW + DAY * 9, notices=[checked])
        self.assertEqual(current["superseded"], {})
        self.assertIn("notice", {r["id"] for r in current["rows"]})

    def test_two_published_amounts_conflict(self):
        a = dict(notice(amount=700), provider="a", carried=False)
        b = dict(a, amount=600, provider="b", url="https://example.org/other")
        row, = build.combine([a,b])
        self.assertTrue(row["amount_conflict"])
        self.assertIsNone(row["amount"])
        self.assertEqual(row["links"], [[b["publisher"], b["url"]]])
        b.update(amount=700, date="2027-01-09")
        row, = build.combine([a,b])
        self.assertEqual(row["disagreement"], ["2027-01-09"])

    def test_duplicate_payment_not_summed(self):
        a = dict(notice(amount=400), provider="a", carried=False)
        row, = build.combine([a,a,dict(a, provider="b")])
        self.assertEqual(row["amount"], 400)
        self.assertFalse(row["amount_conflict"])
        self.assertFalse(row["links"])

    def test_matching_notice_and_feed_keep_separate_ages(self):
        hand_row = dict(notice(amount=900, note="Filing."), checked=str(TODAY))
        f = edition(read, notices=[hand_row])
        for days in (1, 2, 6):
            f = edition(failed, notices=[hand_row], now=NOW + days * DAY, previous=f)
            row, = [r for r in f["rows"] if r["id"] == "notice"]
            self.assertEqual(row["note"], "Filing. Depository report.")
            self.assertTrue(row["carried"])
        final = edition(failed, notices=[hand_row], previous=f, now=NOW + 8 * DAY)
        row, = [r for r in final["rows"] if r["id"] == "notice"]
        self.assertEqual(row["provider"], "manual")
        self.assertIsNone(row["fraction"])

    def test_last_good_conversion_cannot_move_to_a_new_amount(self):
        prior = edition(read, rates={"KRW": (.1, "2026-12-24", "Test conversion")})
        same = edition(read, previous=prior, now=NOW + 2 * DAY)
        changed = edition(lambda *_: feeds.Report([notice(amount=901)]), previous=prior, now=NOW + 2 * DAY)
        late = edition(read, previous=prior, now=NOW + 5 * DAY)
        for data, dollars in [(same,90), (changed,None), (late,None)]:
            row, = [r for r in data["rows"] if r["id"] == "notice"]
            self.assertEqual(row["usd"], dollars)
            if dollars:
                self.assertGreater(row["stale_days"], 0)

    def test_singapore_roll_and_expiry(self):
        just_after_midnight = NOW.replace(hour=16,minute=5)
        orig = edition(read, now=just_after_midnight, notices=[
            dict(notice("2026-12-25"), id="third", checked="2026-12-28"),
            dict(notice("2026-12-24"), id="fourth", checked="2026-12-28")])
        build.valid_previous(orig, just_after_midnight)
        self.assertIn("third", {r["id"] for r in orig["rows"]})
        self.assertNotIn("fourth", {r["id"] for r in orig["rows"]})

    def test_bad_or_future_prior_file_is_rejected(self):
        data = edition(read)
        for d in [dict(data,schema=0),dict(data,built_at=stamp(NOW + DAY))]:
            with self.assertRaises(ValueError):
                build.valid_previous(d, NOW)
        for url in ("http://example.org", "javascript:bad()", "https://a@b.c", "https://a\\.b"):
            with self.assertRaises(ValueError):
                website(url)


class AmountsAndCalendar(unittest.TestCase):
    def test_strictly_positive_units(self):
        self.assertEqual(number("1,201.5", "thousands"), 1201500)
        self.assertEqual(number("346.5", "millions"), 346500000)
        self.assertEqual(number("3", "billions"), 3000000000)
        self.assertIsNone(number("not published"))
        for invalid in (0,-4,"nan","inf"):
            with self.assertRaises(ValueError):
                number(invalid)
        with self.assertRaises(ValueError):
            notice(amount=10,share=.9)

    def test_foreign_share_only_and_same_currency_basis(self):
        result = size(notice(amount=13100000000, share=.2, basis="exchange", note="Exchange."),
                      {"KRW": (1,"2026-12-24","Fixture")})
        self.assertEqual(TURNOVER["KRW"], [44000,87000])
        self.assertEqual(result["normal_usd"], 131000000000)
        self.assertEqual(result["pct"], 2)
        self.assertEqual(result["past"]["size"], "foreign")
        self.assertEqual(result["past"]["aligned"], 0)
        missing = size(notice(amount=13100000000), {"KRW":(1,"2026-12-24","Fixture")})
        self.assertIsNone(missing["foreign_usd"])
        self.assertIsNone(missing["pct"])
        self.assertNotIn("rate",result)

    def test_annual_forecasts_need_previous_cash_and_never_have_a_bar(self):
        prior = dict(date="2026-01-08",amount=500)
        r = size(notice(status="expected", prior=prior), {})
        self.assertEqual(r["prior"], prior)
        self.assertIsNone(r["pct"])
        self.assertIsNone(r["amount"])
        for kw in (dict(amount=10, status="expected", prior=prior), dict(prior=prior),
                   dict(status="expected",prior={"date":"2025-03-01","amount":20})):
            with self.assertRaises(ValueError):
                notice(**kw)

    def test_settlement_holidays_and_new_year(self):
        self.assertEqual(feeds.following(date(2026,12,31),"JPY"),date(2027,1,4))
        self.assertEqual(feeds.following(date(2026,12,25),"GBP"),date(2026,12,29))
        self.assertEqual(feeds.following(date(2027,1,31),"USD"),date(2027,2,1))
        self.assertEqual(feeds.following(date(2027,2,15),"USD"),date(2027,2,16))
        self.assertEqual(feeds.following(date(2027,1,1),"EUR"),date(2027,1,4))
        self.assertEqual(last_close(NOW),date(2026,12,24))
        self.assertEqual(last_close(datetime(2027,1,4,21,59,tzinfo=UTC)),date(2026,12,31))
        self.assertEqual(last_close(datetime(2027,1,4,22,tzinfo=UTC)),date(2027,1,4))
        self.assertEqual(last_close(datetime(2027,6,7,21,tzinfo=UTC)),date(2027,6,7))
        self.assertEqual(singapore(date(2026,12,31),"America/New_York"),("2026-12-31","2027-01-01"))
        self.assertEqual(singapore(date(2026,12,31),"America/New_York","10:00"),("2026-12-31",)*2)
        self.assertEqual(singapore(date(2027,1,7),"Asia/Taipei"),("2027-01-07",)*2)

    def test_dollar_set_dividend_paid_in_pounds_is_sized_in_dollars(self):
        row = flow("x", "2027-02-25", "GBP", "dividend", "X", "X", "Holders", "X pays.", "https://example.com/", "X",
                   fixed_usd=824000000, share=1, basis="our estimate", note="The most it can be.", side="buys", reason="Pounds.")
        sized = size(row, {})
        self.assertEqual((sized["usd"], sized["foreign_usd"], sized["conversion_date"]), (824000000, 824000000, None))
        self.assertAlmostEqual(sized["pct"], 100 * 824 / 459000)

    def test_one_review_per_currency_at_quarter_end(self):
        gates = operations.hedges(TODAY)
        self.assertEqual(len({(r["currency"],r["date"]) for r in gates}),len(gates))
        self.assertEqual([r["date"] for r in gates if r["currency"]=="JPY"],["2026-12-31","2027-01-29","2027-02-26"])
        self.assertTrue(all(r["kind"]=="hedge_quarter" for r in gates if r["date"]=="2026-12-31"))
        self.assertTrue(all(r["amount"] is None for r in gates))

    def test_close_never_uses_a_live_hour(self):
        times = [datetime(2026,12,28,h,tzinfo=UTC).timestamp() for h in [21,22,23]]
        payload = {"meta":{"currency":"JPY","symbol":"JPY=X"},"timestamp":times,
                   "indicators":{"quote":[{"close":[2,3,4]}]}}
        def get(_):
            return json.dumps({"chart":{"result":[payload]}}).encode()

        with self.assertRaises(ValueError):
            feeds.conversion(datetime(2026,12,28,21,59,tzinfo=UTC),get,"JPY")
        val, day, _ = feeds.conversion(datetime(2026,12,28,23,tzinfo=UTC),get,"JPY")
        self.assertEqual((val,day),(.5,"2026-12-28"))


class SourceChecks(unittest.TestCase):
    def test_eurosystem_balances_are_one_loan_in_millions(self):
        header = "UNIT,CURRENCY,UNIT_MULT,TIME_PERIOD,TENDER_REF,ALLOTTED_AMOUNT,SETTLEMENT_DATE,MATURITY_DATE\n"
        data = header + "".join(f"USD,USD,6,2026-12-{i},20260111,347,2026-12-23,2027-01-07\n" for i in (23,24))
        rows = operations.eurosystem(TODAY,lambda _: data.encode()).rows
        self.assertEqual([(r["date"],r["amount"]) for r in rows],[("2027-01-07",347000000)])
        with self.assertRaises(ValueError):
            operations.eurosystem(TODAY, lambda _: data.replace("USD,6","USD,3").encode())
        result = edition(operations.eurosystem, get=lambda _: data.encode(), notices=hand(TODAY))
        event, = [r for r in result["rows"] if r["id"]=="ecb:20260111"]
        self.assertEqual(event["amount"],346500000)
        self.assertFalse(event["amount_conflict"])

    def test_sterling_loan_grouping_and_zero_bids(self):
        wb = openpyxl.Workbook()
        sheet = wb.active
        sheet.append(["Operation date","Other","Maturity date","Allotted £mn"])
        for n, amount in enumerate((100, 456.25, 0)):
            sheet.append([datetime(2026,12,21+n),None,datetime(2027,1,7),amount])
        buf = BytesIO()
        wb.save(buf)
        results = operations.short_term(TODAY,lambda _: buf.getvalue())
        self.assertEqual([r["amount"] for r in results.rows],[556250000])

    def test_taiwan_uses_record_ownership_not_a_later_value(self):
        holders = {"stat":"OK","date":"20261216","fields":["","","","發行股數","","全體外資及陸資持有股數"],
                   "data":[["2330","","","100,000","","45,500"]]*501}
        records = ("現金_股利_發放日,stock_code,除息_交易日,現金股利_合計,股東會_日期\n" +
                   "2027-01-07,2330,2026-12-10,1,2026-08-11\n"*1001).encode()
        def get(url):
            if url == dividends.TW_DATES:
                return records
            self.assertIn("date=20261216",url)
            return json.dumps(holders).encode()
        notices = [r for r in hand(TODAY) if r["id"].startswith("tw:2330:")]
        row, = dividends.taiwan(TODAY,get,notices).rows
        self.assertEqual(row["fraction"],.455)
        self.assertEqual(row["amount"],181526590469)
        self.assertEqual(row["date"],"2027-01-07")

    def test_overseas_estimate_weights_remaining_cash_across_reopenings(self):
        lines = [("A", TODAY, 20, 1), ("B", TODAY, 80, 1)]
        allocations = {"A": [(75, 50), (25, 10)], "B": [(100, 10)]}
        self.assertAlmostEqual(treasury.overseas_fraction(lines, allocations), .2)
        for missing in ([], [(10, "unknown")], [(0, 0)], [(10, 12)]):
            self.assertIsNone(treasury.overseas_fraction(lines, dict(allocations, B=missing)))
        self.assertIsNone(treasury.overseas_fraction([("A", TODAY, None, None)], allocations))

    def test_auction_term_order_and_units(self):
        publication = date(2026,11,4)
        amounts = treasury.offers("2-Year 3-Year 5-Year 7-Year 10-Year 20-Year 30-Year FRN "
                                  "Dec-26 69 58 70 44 39 13 22 28 Jan-27 69 58 70 44 39 13 22 30 "
                                  "December 5-year TIPS reopening auction size at $24 billion", publication)
        self.assertEqual(amounts["2026-12","5-year","linked"],24000000000)
        self.assertEqual(amounts["2027-01","2-year","floating"],30000000000)
        self.assertEqual(amounts["2026-12","7-year","fixed"],44000000000)
        with self.assertRaises(ValueError):
            treasury.offers("bad table",publication)

    def test_manual_register_has_owner_evidence_and_explicit_dates(self):
        rows = hand(TODAY)
        self.assertEqual(len(rows),len({r["id"] for r in rows}))
        self.assertTrue(all(r["checked"]<=r["review"] and r["owner"] for r in rows))
        self.assertTrue(all(r["url"].startswith("https://") and r["first_public"] for r in rows))
        self.assertFalse(any(r["amount"]==0 or r["fraction"]==0 for r in rows))
        self.assertTrue(all(not r["fraction"] for r in rows if r["kind"]=="expiry"))
        for code, d in (("kr:000660:", "2026-12-29"), ("kr:005380:", "2026-12-30"), ("tw:2330:", "2027-01-07")):
            r, = [r for r in rows if r["id"].startswith(code)]
            self.assertEqual(r["date"],d)
            self.assertTrue(r["timing"] and r["links"])

    def test_japanese_resolution_and_filing_must_agree(self):
        args = ("1234","Name","14", "2026-12-12",DOC,("2027-01-15","2026-10-31",1500,True))
        with self.assertRaises(ValueError):
            japan.payment(*args, extra=("16",DOC,("2027-01-16",1000)))
        final = japan.payment(*args, extra=("16",DOC,("2027-01-15",1000)))
        self.assertEqual((final["amount"],final["estimate"]),(1000,False))


class PublishedSample(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads((HERE / "sample" / "flowcal.json").read_text())
        cls.rows = {r["id"]: r for r in cls.doc["rows"]}

    def test_every_row_is_dated_sourced_and_consistent(self):
        self.assertEqual(len(self.rows), len(self.doc["rows"]))
        self.assertEqual(max(r["date"] for r in self.rows.values()), self.doc["through"])
        build.valid_previous(self.doc, datetime.fromisoformat(self.doc["built_at"]))
        for r in self.rows.values():
            with self.subTest(key=r["id"]):
                self.assertTrue(all(r[k] for k in ("payer", "recipient", "event", "publisher", "reason", "timing")))
                self.assertLessEqual(r["sg_date"], r["sg_end"])
                self.assertLessEqual(r["first_public"] or "", r["date"])
                self.assertIn(r["side"], ("buys", "sells", "unknown"))
                self.assertIn(r["status"], ("certain", "expected", "estimated"))
                for field in ("amount", "usd", "foreign_usd", "pct", "fraction"):
                    self.assertTrue(r[field] is None or r[field] > 0)
                if r["foreign_usd"] is not None:
                    self.assertTrue(r["note"])
                    self.assertNotEqual(r["foreign_basis"], "not known")
                    self.assertLessEqual(r["foreign_usd"], r["usd"])
                    self.assertAlmostEqual(r["foreign_usd"], r["usd"] * r["fraction"], delta=.01)
                if r["normal_usd"] and r["foreign_usd"] and not r["prior"]:
                    self.assertAlmostEqual(r["pct"], r["foreign_usd"] / r["normal_usd"] * 100)
                else:
                    self.assertIsNone(r["pct"])

    def test_december_31_treasury_ledger(self):
        with (HERE / "us_20261231.csv").open() as f:
            lines = list(csv.DictReader(f))
        self.assertEqual(len({r["security"] for r in lines}), 28)
        for kind, field in (("coupon", "december_31_coupon_usd_estimate"),
                            ("redemption", "december_31_principal_usd_estimate")):
            row = self.rows["us:" + kind + ":2026-12-31"]
            self.assertEqual(sum(Decimal(r[field] or 0) for r in lines), Decimal(str(row["amount"])))
            foreign = sum(Decimal(r[field] or 0) * Decimal(r["auction_foreign_and_international_usd_bn"]) /
                          Decimal(r["auction_issue_usd_bn"]) for r in lines)
            self.assertAlmostEqual(float(foreign), row["foreign_usd"], delta=.01)
        issues = [r for r in self.rows.values() if r["date"] == "2026-12-31" and r["provider"] == "treasury"]
        self.assertEqual(len(issues), 4)
        self.assertEqual(sum(r["amount"] for r in issues), 207_000_000_000)

    def test_one_usd_tender_and_holiday_funding_reminders(self):
        tender = self.rows["ecb:20260111"]
        self.assertEqual((tender["currency"], tender["date"], tender["amount"]), ("USD", "2027-01-07", 346_500_000))
        self.assertFalse(tender["amount_conflict"])
        for key, day in (("au:SDF:scheme", "2027-01-15"), ("tw:2330:2026-12-10", "2026-12-31")):
            self.assertEqual(self.rows[key]["milestone"], day)
            self.assertLess(day, self.rows[key]["date"])
        self.assertTrue(self.rows["id:BBRI:2027-01-04"]["estimate"])
        self.assertIn("maximum", self.rows["id:BBRI:2027-01-04"]["note"])


if __name__ == "__main__":
    unittest.main()
