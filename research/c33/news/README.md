# Dated news and response calendars

[events.csv](../events.csv) is the admission ledger. [policy.csv](../policy.csv) is a separate calendar of 473 possible response actions. All dated evidence was assembled without joining to returns. The [rule book](../frozen.md) predates the first join. [assemble.py](assemble.py) validates the final files in place by default.

## Evidence map

| Kinds | Evidence, attribution and limits |
|---|---|
| 1, 2, 9, 10 | [Oil and trade notes](trade/source_note.md) and [117 retrievals](trade/receipts.csv). The 191 coded actions are manual readings stored directly in the ledger. Earliest evidenced specific action that UTC day within kind, including documented proposals for restrictions. Stories can be updated, disputed or superseded. |
| 3, 4, 5, 6 | [Survey and first-print notes](macro/macro_source_notes.md) and [28 retrievals](macro/receipts.csv). Reuse C03, C12, C21, C22 and the [TradingView archive](https://github.com/mayank201181/Claudemacrotrades/tree/7347b50e9ea982b251341c058608c93cbc1b2d0a). All 122 US data actuals agree with release vintages. Fourteen of the 185 data and policy surprises have an additional dated poll snapshot. Insufficient public history before 2007 for the continuous survey screen. |
| 7, 8, 11 | [Fiscal, chip and China notes](asia/source_note.md) and [162 retrievals](asia/receipts.csv), shared with kind 12. For the Treasury screen, “gross” in the second-stage protocol means the published headline revision before stripping cash. The actual series is signed privately held **net** marketable borrowing, including cash. The 26 revisions and their cash components use [debt.py](asia/debt.py). China uses 54 loan gaps, seven LPR surprises and 24 dated property actions. A no-poll reserve ratio action belongs to the response calendar. |
| 12 | Combine the [initial Asia ledger](asia/source_note.md), [additional FX materials](fx/source_note.md), [48 retrievals](fx/receipts.csv) and [seven legal actions](fx/rules.csv). For 12 March 2020, the Chinese bound precedes the Indian bound. Only the Chinese record is retained in the final one-per-kind ledger. Access and hedging rules involve channel assumptions. A retention rule can leave the decision to exchange funds optional. |
| 12, Japan | Of the initial 20 later-confirmed MOF operation dates, three have [same-day evidence](yen/receipts.csv) in Japan on 15 September 2010, 4 August 2011 and 31 October 2011. The US file dates differ. Use the Tokyo day-end bound. Seventeen stay retrospective. The public 18 March 2011 G7 statement is a fourth Japanese case. |

## Interpret the clocks

- The `date` and `time_utc` pair is always UTC. `source_date` preserves a documentary date when supplied. A day-end bound in the publisher’s zone can land on a different UTC day. `minute` means a recorded minute or scheduled release time. A public archive cannot establish the first leak or wire latency. `hour` uses the end of the evidenced hour. `date` bounds a known day. These latter two never produce H1 observations.
- `retrospective` identifies after-the-fact confirmation. Its date and time identify the incident day bound for history only. The 61 such rows cover 29 oil disruptions, seven relief cases, six restrictions, two easings and 17 Japanese operations. All scores, ranks, states used for inference and response targets exclude those dates as news.
- `scheduled` refers to the release mechanism. `expectedness` distinguishes polls, known proposals or earlier warnings from unknown anticipation. The numeric surprise equals `actual − consensus` in the reported unit. `polarity` reverses the fixed sign vector for adverse Chinese credit news or local-currency weakening. A survey miss need not equal a surprise against a contemporaneous market price.
- The response calendar has 153 central-bank changes, 55 PBoC reserve actions and 265 Asian local policy steps. [BIS effective dates](../sources/asia_policy.csv) are subsequent outcomes. [Source spans](../sources/asia_policy_coverage.csv) bound usable windows. Regime breaks are explicitly omitted. No TWD rate response is imputed.

## Validate or restore

From `research/c33`, `python news/assemble.py` checks dates, units, duplicate keys, threshold arithmetic, source membership and minimum counts without any downloads. The optional source replay needs the archived editions and `pdftotext`.

```sh
export C33_NEWS="$(mktemp -d /tmp/c33-news.XXXXXXXX)"
python news/replay.py --fetch
python news/replay.py
```

If the original bodies are already available, set `C33_NEWS` to that external root and omit `--fetch`. Subdirectories are `macro_events`, `asia_fiscal`, `fx_evidence/sources`, `supply_trade` and `yentiming`. The 358 receipts record the URL, retrieval clock, byte count and SHA-256. A changed live response stops the restore, even when only the page markup has changed.

[replay.py](replay.py) verifies the archived bytes, checks the 33 referenced Reuters story IDs with [literal-only extraction](trade/read_headline.py), rebuilds the coded series in a temporary directory and compares both ledgers. It carries the manual oil and trade classifications and the seven supplemental legal actions as inputs. It cannot independently verify editorial judgment or recreate omitted cases. No downloaded pickle is executed.
