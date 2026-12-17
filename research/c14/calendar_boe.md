# Bank of England advance notices

The [WorldCentralBanks research archive](https://github.com/gtfintechlab/WorldCentralBanks/tree/70a90d3c004a8fdb6d74df9e88455a42c0654022/raw_data/bank_of_england)
preserves Bank of England minutes with dated forward notices on pages 1–2.
The Git tree for that directory is `188dcaced05e651d1f9253143a39d11658869075`.
For each `BoE-DD-MM-YYYY` source key, open
`YYYY/bank_of_england_DD-MM-YYYY.pdf`. Use the publication date on the cover.
The filename sometimes refers to the meeting itself, several days earlier.

[The transcript](calendar_boe.py) pairs each cover date with the *next*
meeting date in the paragraph about publication of minutes. In total, 206
notices span January 2005 through November 2024. Each notice takes effect
the day after publication. Coverage ends the day before the named meeting.
Silence between that meeting and the next notice supplies no negative tags.

- Through July 2015 use the last scheduled meeting day, e.g. 9 July in
  [the 17 June 2009 minutes](https://github.com/gtfintechlab/WorldCentralBanks/blob/70a90d3c004a8fdb6d74df9e88455a42c0654022/raw_data/bank_of_england/2009/bank_of_england_17-06-2009.pdf).
  In May–July 2015 meeting dates differ from release dates.
- [The 22 July 2015 notice](https://github.com/gtfintechlab/WorldCentralBanks/blob/70a90d3c004a8fdb6d74df9e88455a42c0654022/raw_data/bank_of_england/2015/bank_of_england_08-07-2015.pdf)
  explicitly says minutes will be released alongside the policy announcement
  from August. From then on use the next *publication* date. The 13 March
  2020 special minutes repeat the existing 26 March notice, so keep the
  earlier 30 January publication.
- The advance dates include 9 October 2008 (overtaken by a special meeting)
  and 9 October 2013 (the announcement followed a day later). The original
  15 September 2022 notice preceded a one-week postponement. The later
  meeting records explain the differences. They never overwrite past flags.

## Sources wanted

The direct BoE schedule page returned HTTP 403. Dated official revisions,
especially for September 2022, and additional forward notices after
November 2024 would improve coverage. Contemporary calendar snapshots
supplement these minutes where available.
