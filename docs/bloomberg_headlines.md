# Bloomberg headline pull

Owner's yes, 4 Dec 2026 (thread "Check Chrome logins incl. Bloomberg").

- **What:** every Bloomberg headline of the last 26 hours, from public sources only: six RSS feeds
  (`feeds.bloomberg.com/{markets,economics,politics,technology,industries,businessweek}/news.rss`, 20 items each with a
  one-sentence summary) and the news sitemap (`www.bloomberg.com/sitemaps/news/latest.xml`, ~560 titles over ~2 days).
  No login, no article text, nothing on the Mac.
- **Why not full text:** the bloomberg.com subscription lives in his signed-in Mac Chrome; a routine that needs the Mac
  awake breaks the all-cloud rule. Open articles by hand when needed.
- **Task:** `Bloomberg headline pull [Claude]`, `trig_01Dxx6VypwByzFjmhPDUC4VA`, 05:56 SGT daily, new project thread per
  run (resolves itself, no notifications). Prompt `scripts/bloomberg_headlines/pull_prompt.txt`.
- **Script:** `scripts/bloomberg_headlines/pull.py OUT [HOURS]`; the run uses the project-files copy
  `bloomberg_headlines/pull.py` (falls back to this repo's `main`). Keyword buckets: central banks & rates, FX, energy &
  commodities, Asia, macro & policy, equities & credit, other (titles only). Fix bucketing in the script, never the prompt.
- **Output:** Drive `bloomberg_headlines_latest` in folder `1LLeuELL8CLpWmtcywt2DiCpJVopNgyqm`, new file daily, run key
  `BBGHEAD-<yyyymmdd>`. Upload by file reference only works for files under the home directory (not /tmp, not /mnt).
- **Readers:** both Takeaways via R61 (from Mon 7 Dec). A headline is a lead; facts need the R32 primary check.
