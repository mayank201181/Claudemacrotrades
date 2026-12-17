# Bank of Japan advance schedule evidence

The source is the [Japanese-language meeting corpus](https://github.com/tsenga2/boj-meeting-analysis/blob/21a7c3103054fc9256b038fb3a02d32abb942559/boj_combined_analysis.csv)
from the public [BoJ meeting analysis project](https://github.com/tsenga2/boj-meeting-analysis/tree/21a7c3103054fc9256b038fb3a02d32abb942559).
The CSV SHA-256 is `d377b9f42062e275d08f07d2fac50a155f5539feb9cc7cf3f884c2f47a1a798c`.

For a key such as `BoJ-20141219`, inspect the row with `date=2014-12-19`. In its
`text`, the agenda item on approval of the schedule expressly records same-day
publication (即日公表). Its attachment 金融政策決定会合等の日程 is the separately
dated advance schedule. Read the final day under 会合開催, including the separate
one-day outlook meetings. The minutes themselves came later. The only fields used
here are the date and the forward notice in the Japanese text. The corpus's
calculated `next_meeting_date` and market statistics play no role.

Use the June 2006, December 2006 and June 2007 notices for the next half-year
in each case, then the December notices for the following calendar year. This
gives 133 scheduled decisions from July 2006 through December 2015. The notice
enters the scan the day after publication. Mark a negative only where the full
ten-weekday window is covered, ending on 17 December 2015.

- The 22 January 2009 amended table moves the 17 March decision to 18 March.
  The 28 October 2010 notice (section VII and attached table) moves 16 November
  to 5 November. Each new date becomes usable the following day.
- The meetings starting on 14 March and 4 August 2011 ended early. Each section I
  records the same-day shortening. Retire the scheduled second day after the
  announcement date. Keep the original date for the morning of the notice.
- Later annual approval notices in this corpus omit the actual timetable. The
  19 December 2019 notice in section X explicitly announces a change from
  21–22 July to 14–15 July 2020. Use that positive date only. Other sources in
  the [calendar notes](calendar.md) can supply further dates.

## Sources wanted

Original timetable attachments for the gaps and all corrections. The direct
BoJ archive was blocked. The independent research corpus is OCR-derived and
some contemporaneous notices could be missing.
