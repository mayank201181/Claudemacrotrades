# G4-28 · The target year can change while the publication date stays fixed

**The frozen edition was correct at its original cut.** The adapter selects the current UTC year and its successor. An eight-hour difference arises at Singapore New Year. The static source note names the old year even after both targets advance. Failure of a refresh can leave an old target under a newly interpreted relative label.

[Before](base.json) and [after](fixed.json) use the same 160 mapped rows. Two Taiwan fields are withheld and eight India fields are excluded, leaving 75 pairs on screen. Every number in the input comes from the pinned public edition. The full-success control reuses an old observation for a synthetic third year. It tests selection and labelling only.

| Replay | Original result | With the draft |
| --- | --- | --- |
| Last desk day of the year | No conflicts | 150 correct absolute years |
| Singapore has crossed midnight, UTC has not | 150 ambiguous relative years | 150 correct absolute years |
| First refresh fails on an old snapshot | 150 relative labels conflict with retained targets | 150 unverified targets |
| Only the new current-year target is available | 75 wrong notes and 75 misleading retained labels | 75 absolute years and 75 unverified targets |
| Outage after that partial refresh | Both problems persist | Same 75/75 split |
| Both new targets are available | 150 wrong notes | 150 correct absolute years |
| Outage after full refresh | 150 wrong notes persist | 150 correct retained years |

The replay checks the selected public values, issue dates, retention state, country view, indicator view and expanded source text. A missing tag on an old record cannot safely be recovered from its publication date, current desk day or last attempted fetch. The independent India checks remain [separate](../g4/README.md).

Run `C06_CACHE=/path/to/public/cache python research/c06/challenge/weo_red/roll.py CHECKOUT` in the audit checkout with Node available. Compare the JSON against the baseline at `6ca027b` and the draft at `549c216`.
