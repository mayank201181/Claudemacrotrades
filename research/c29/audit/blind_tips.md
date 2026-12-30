# US 30-year TIPS settlement check

**The 16 post-2018 settlements averaged +5.0625 bp in real yield over the next ten sessions and +3.0625 bp after a 2 bp round trip.** Nine of 16 cleared costs. The three largest gains contributed +63 of the +49 cumulative net bp. Removing the largest alone leaves +1.80 bp per date. Removing all three leaves −1.08 bp per date. These are retrospective concentration checks.

| Settlement period | Dates | Mean gross | Positive gross | Mean net | Positive net | Worst net |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All eligible | 41 | +4.4390 | 24/41 | +2.4390 | 21/41 | −22 |
| Through 2018 | 25 | +4.0400 | 14/25 | +2.0400 | 12/25 | −21 |
| 2019 onward | 16 | +5.0625 | 10/16 | +3.0625 | 9/16 | −22 |

- Units are yield bp. Rising 30-year real yields are positive. Treasury’s constant-maturity par curve measures a yield change. Cash-bond P&L also depends on the security, duration, carry and funding. The 30 June 2014 move exactly covered costs and counts as a tie.
- The largest three gains since 2019 followed settlement on 30 August 2019, 27 February 2026 and 31 August 2022. Both 30 August 2024 and 29 August 2025 lost 20 bp gross.
- I used the US30Y_TIPS settlement dates and notice dates from the shared auction CSV and independently parsed [Treasury real curve archives](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rate-archives). I completed this check without reading the primary code or results. The 4,214 valid 30-year observations span 22 February 2010 to 24 December 2026. The longest gap was four days.
- Each settlement gets one vote. Entry uses the first numeric session on or after settlement, at most seven days later and strictly after notice. Exit uses the tenth subsequent valid session. The first held session needs 21 preceding changes. A gap over 12 days invalidates the window. Both endpoints must fall within the same split. Every eligible entry landed on settlement day.
- Of 45 rows, two settlements in 2000 and 2001 predate curve coverage. The 26 February 2010 entry has only four prior moves. The final row is prospective.

## Tentative February 2027 issue

The Treasury’s [4 November calendar](https://home.treasury.gov/system/files/221/TentativeAuctionScheduleQ42026.xml) lists a new 30-year TIPS with announcement on 11 February, auction on 18 February and settlement on 26 February. The bond is dated 15 February 2027 and matures on 15 February 2057. The XML gives no CUSIP, coupon or size. The [refunding statement](https://home.treasury.gov/news/press-releases/sb0678) specifies TIPS sizes only through January 2027.

## Reproduction

[blind_tips.py](blind_tips.py) runs offline with Python 3.12. [blind_tips.json](blind_tips.json) includes exact counts, full-precision averages, tail dates and source hashes. The cache contains Treasury curve snapshots in `source/raw/home.treasury.gov` and the two public releases in `official/usta2026q4` and `official/qra2026q4`.

```sh
python3 research/c29/audit/blind_tips.py "$C29_RAW_ROOT" > /tmp/c29-blind-tips.json
diff -u research/c29/audit/blind_tips.json /tmp/c29-blind-tips.json
```
