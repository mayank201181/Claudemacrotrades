# Policy decision check

The [decision ledger](decisions.csv) compares all 18 explicit policy-rate rows in the pinned Countries snapshot with public primary documents as of 2026-12-16 17:34:39 UTC. A positive gap means the official decision is higher. Observation and announcement are different dates. A hold after an older print does not by itself establish a value error.

- 4 values differ. Canada +25 bp, India +50 bp, Indonesia +25 bp, New Zealand +25 bp. The Indonesia decision also appears on the [central bank’s dated series](https://www.bi.go.id/en/statistik/indikator/BI-Rate.aspx). The [Australian cash target](https://www.rba.gov.au/cash-rate-target-overview.html) did not change.
- The US comparison uses the midpoint, the euro area uses the deposit facility and Taiwan uses the discount rate. The [Philippine SDDS table](https://www.bsp.gov.ph/Statistics/sdds/sdds.aspx) corroborates its older decision as of 16-Dec-2026. China and Singapore have no like-for-like policy_rate row in this edition.
- India is report only. The [RBI money market release](https://www.rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx?prid=64202) for December 15, 2026 puts the weighted call rate 3 bp below the combined overnight segment. The dashboard lacks that call series. Its euro cross conversion cannot establish the [FBIL reference fixing](https://www.fbil.org.in/). Current FBIL history could not be verified, so this check makes no fixing-value claim.

## Reproduction

Run `python research/c06/snapshot.py` then load the Countries rows from the local public cache. Pass Exa’s public web fetch tool, the URL and country columns from decisions.csv, and those rows to `verify` in [extract.mjs](extract.mjs). Each rule selects the decision in the publisher text, excluding dissenting votes. The date comes from the publication header or the release body. Recheck dynamic index pages against the recorded decision date before interpreting a changed result. [lookup.mjs](lookup.mjs) is the publisher search helper. Public indexed notices supplement the direct API replay. They do not establish that a live feed is reachable from the job.
