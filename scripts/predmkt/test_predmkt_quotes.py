"""Checks predmkt's wide-spread flag and the dropping of sub-markets whose date has passed (9 Dec 2026).
No network. Run: python3 -I test_predmkt_quotes.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import predmkt as pm

fails = []


def check(name, got, want):
    if isinstance(got, tuple) and len(got) == 2 and isinstance(got[0], float):
        got = (round(got[0], 9), got[1])
    if got != want:
        fails.append(f"{name}: got {got!r}, want {want!r}")


check("tight book is a mid, no flag", pm.pm_quote({"bestBid": "0.25", "bestAsk": "0.35", "lastTradePrice": "0.10"}), (0.30, False))
check("wide book is the last trade, flagged", pm.pm_quote({"bestBid": "0.20", "bestAsk": "0.60", "lastTradePrice": "0.55"}), (0.55, True))
check("no book: last trade, not called wide", pm.pm_quote({"lastTradePrice": "0.55"}), (0.55, False))
check("pm_price unchanged", pm.pm_price({"bestBid": "0.20", "bestAsk": "0.60", "lastTradePrice": "0.55"}), 0.55)
check("kalshi tight", pm.kalshi_quote({"yes_bid_dollars": "0.25", "yes_ask_dollars": "0.35", "last_price_dollars": "0.90"}), (0.30, False))
check("kalshi wide", pm.kalshi_quote({"yes_bid_dollars": "0.10", "yes_ask_dollars": "0.50", "last_price_dollars": "0.45"}), (0.45, True))
check("tag", (pm.tag({"wide": True}), pm.tag({"wide": False}), pm.tag({})), (" (last, wide)", "", ""))
NOW = "2026-12-09T12:00:00Z"
check("past timestamp", pm.past("2026-12-08T12:00:00Z", NOW), True)
check("later today is not past", pm.past("2026-12-09T20:00:00Z", NOW), False)
check("bare date: today still counts", pm.past("2026-12-09", NOW), False)
check("bare date: yesterday is past", pm.past("2026-12-08", NOW), True)
check("no date is kept", pm.past("", NOW), False)
row = {"venue": "Polymarket", "title": "T", "bucket": pm.bucket("T"), "v24": 1.0, "liq": 1.0, "end": "2026-12-31", "url": "u",
       "outcomes": [{"label": "A", "p": 0.55, "wide": True, "d1": None, "d7": None, "end": "", "id": "pm:1"},
                    {"label": "B", "p": 0.42, "wide": False, "d1": None, "d7": None, "end": "", "id": "pm:2"}]}
text = pm.render([row], "stamp")
check("render flags the wide one only", ("A 55% (last, wide)" in text, "B 42% (last, wide)" in text), (True, False))
print("FAILED: " + "; ".join(fails) if fails else "test_predmkt_quotes: all checks passed")
sys.exit(1 if fails else 0)
