# G4 independent challenge

**All 34 entries survive with the limits below.** Review code spans #599 (`9a73870`), the first fixes (`290f26f`), the revised fixes (`5027254`), EA notes (`9c1f82a`), TIC coverage (`1509e53`), WEO labels (`549c216`), trade breakdowns (`4f7f2a8`), revision checks (`3939674`) and fiscal edition routing (`1abb25c`). The public builds are `c105724`, `88fc7de` and `5bac41e`. The last two include #599. The checks on the draft use local code against frozen public inputs or synthetic outages. Primary notices and decision extracts were reviewed from the existing evidence. Blocked publishers were not contacted.

| ID | Conclusion |
|---|---|
| G4-01 | Closed by #599. Canada’s decision preceded its effective date. Both Canada and India gaps close in the second build. |
| G4-02 | Warning fix only. Indonesia and New Zealand remain below announced levels. Rechecked the untimed local day, the Auckland midnight gap and the timed Canadian announcement. |
| G4-03 | Confirmed one completed US session. Each of five series matches all 238 shared Fed and Treasury dates. The revised January splice passes the first four session tests and rejects early, missing-overlap and disagreeing inputs. Only the publisher slope requires both legs on one date. |
| G4-04 | Confirmed 11 carried benchmarks. Seven-day carry is permitted. The Singapore counter showed two scheduled sessions at 12:47 New York, while just one further US session had closed. |
| G4-05 | Confirmed two retained Indonesian overview items, four unmarked breakdowns and 118 retained rows aged at least 14 days. The warnings do not certify the newer CPI value. |
| G4-06 | Replayed both growth-as-share errors and the quarterly CPI heading. All three corrected. |
| G4-07 | Report only. All 206 India map entries, eight protected publication series across three refresh scenarios and nine source-panel texts match #599. The RBI label cannot independently establish FBIL history. |
| G4-08 | Cadence error confirmed. Seven monthly UST spreads reconcile independently. Three monthly Bund calculations lack a second public benchmark here. |
| G4-09 | The retained sign-review error and mixed-sign INEGI notice support the parser change. The live API body remains unverified. |
| G4-10 | Confirmed the local-date mismatch. Both live-day and earlier replay ceilings now reject future Selic observations on failure. |
| G4-11 | All 746 common Bank Rate observations agree. The problem was the date. A failed publisher update must retain a validated date. |
| G4-12 | Source attribution corrected. Omission of a previously accepted date can no longer advance the change date, and repeated confirmation stays successful. |
| G4-13 | Label correction upheld on ten views. The spread calculation stands. |
| G4-14 | Both direct slopes match their hidden inputs. The displayed monthly averages are different instruments. The fallback must not inherit the direct curve label. |
| G4-15 | All seven chart and CSV conflicts clear. G.17 confirms the changed index base and the unchanged growth calculation. G4-33 separately tests same-date changes. |
| G4-16 | All eight auction schedules now pass issuer-local expiry, including Japan and Taiwan after their local midnight. |
| G4-17 | Ten false retention labels become zero. Unavailable and retained remain distinct. |
| G4-18 | The 390 px evidence shows two clipped units in the country view. The renderer now wraps units and supplies a mobile comparison horizon. |
| G4-19 | Confirmed 405 of 2,554 numeric rows lack both defaults. This includes transformed values. Exactly 27 eligible public rows have dated alternatives outside India. |
| G4-20 | The September final figure agrees after a −0.2 pp revision. Keep the newer preliminary vintage separate pending e-Stat series confirmation. |
| G4-21 | Both periods advanced. The SARB print release supplies the rounded rand balance, without a complete revised workbook. The Stats NZ release gives a different seasonal basis and currency. |
| G4-22 | Retain first. Separate announcement, effective date and prior change. Require instrument continuity before showing a change. |
| G4-23 | Retain second. The 35 calendar flags are scheduled-period tests. A verified release and revised prior require separate evidence. |
| G4-24 | Retain third. Confirmed 210 one-point and 145 no-public-chart rows among the missing defaults. Require common units and vintages for comparisons. |
| G4-25 | Retain fourth. All three UK observations match the dated survey annex despite RSS discovery failures. Preserve both transport status and release evidence. |
| G4-26 | Context only. Changing Eurostat EA and fixed EA21 have different coverage. In the [hours control](../euro/composition.csv) even combining archived and fixed vintages leaves a difference. Compiler and vintage risk prevent attributing the whole difference to membership. The UI tests verify both labels and refuse to infer one without matching metadata. |
| G4-27 | The [Treasury codes](../../g4/tic.json) define All Countries as excluding international and regional organisations. Even with the full rounding allowance, 11 of 12 broader monthly totals differ. The August equities control falls inside that tolerance. A difference is not proof of an incorrect underlying value. Only the scope claim is wrong. |
| G4-28 | Correct at the pinned cut. [Seven New Year cases](../weo_red/README.md) confirm a target-year conflict on full success, mixed target availability and old retained snapshots. The draft reports a verified absolute year or explicitly marks it unverified. |
| G4-29 | [All 107 annual rows](../wits/checks.csv) agreed with the printed rankings. The units were different on screen. All 23 scale conflicts clear, and 18 non-India commodity comparisons require a same-date rank. |
| G4-30 | The [142 age labels](../wits/render.json) are independent of retention and release status. Negative checks show that a newer title year can have no data. Seven excluded India rows render identically. |
| G4-31 | Synthetic failure only. All 29 current entries have an import. Dropping one while preserving an explicit zero and a separate import-only row confirms the display defect and correction. |
| G4-32 | [Quarterly revisions](../releases/checks.json) changed the three-month comparison beyond rounding even though the last ratio agreed. Other countries and alternative sources have no SARB label. |
| G4-33 | [All 1,882 public chart controls](../releases/render.json) pass. The draft rejects the same-date mismatches across both compact rounding scales, including a successful retry in the synthetic tests. |
| G4-34 | The [October appendix](../imf/README.md) was published despite chapter-only briefing language. Independent extraction agreed on 52 revisions, including all three India values. Automatic reversion to April persists even if access recovers on the original code. Tests distinguish catalogue failure, PDF failure and a successful refresh. |

## Reproduction

Use the [G4 public caches](../../g4/README.md), the audit checkout and a sibling Countries fixes checkout containing the revisions below. Run offline. The [early](edge_before.json) and [final](edge_after.json) cases compare local clocks, tails and protected India fields. [Receipts](receipts.json) independently parse cached official releases and recompute coverage. [Views](views.json) exercises the country renderer and the affected public survey exports. The phone layout observation refers to [UI coverage](../../ui/coverage.csv).

```sh
export C06_CACHE="$PWD/../data" C06_G4_CACHE="$PWD/../c06-g4-cache"
p=research/c06/challenge/g4
python -B "$p/edge.py" ../g4 290f26f | cmp - "$p/edge_before.json"
python -B "$p/edge.py" ../g4 1abb25c | cmp - "$p/edge_after.json"
python -B "$p/receipts.py" ../g4 1abb25c | cmp - "$p/receipts.json"
node "$p/views.mjs" ../g4 1abb25c | cmp - "$p/views.json"
```
