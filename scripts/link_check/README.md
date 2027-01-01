# Link check of the News pages

His ask (1 Jan 2027, 16:07 SGT): after the News pages are up, someone taps every link in them, above all in Sources, sees that it opens what it
is meant to open, and repairs what does not, so that he never finds an empty page himself. It does not hold the pages back.
Programs do the tapping. Claude only reads the list of landings and repairs.

Run daily by the scheduled task "Link check of the News pages". Everything it reads and writes is private: keep it in `/tmp/lc`, never in this
repo (public), and quote no page text in a pull request.

## Steps

1. **Data.** Run the two reads below with the Supabase connector (`execute_sql`, project `diiwqbxyhtgvozhncoef`, read only). The answers are too
   big to print, so they are saved to files. Then `python3 -I unpack.py /tmp/lc/data.json FILE1 FILE2`. Check that `day` is today in
   Singapore and that both writers are there. One is missing: check the one that is there, look again 30 minutes later, and name a page that
   never came.
2. **Run both at once**, a minute or two each (give the first 300 seconds). The first also presses the three sub-tabs of the Brief, taps every "item N" in a text, and taps every market in a table of the page: its card must open with words and a
   drawn price chart, and every price chart of the page must draw (`--only inside` does just that):
   `node tap_links.cjs /tmp/lc/data.json /tmp/lc/live` and `python3 outside.py /tmp/lc/data.json /tmp/lc/outside`
3. **Read `to_read.txt` only** (about 20 lines; the whole `taps.json` is not needed). The program settles the clear cases itself: a study or show
   opened by its number, a chart or row of the market that the link names. For the rest: does the place fit the sentence? Open the pictures of BROKEN and
   LOOK only.
4. **Repair.**
   - The site opens the wrong thing or nothing: fix `site/` for the whole class of link, test, Codex review, merge, run the tap again on the live site.
   - The link on the page is wrong or GONE: find the right address, open it, and send the page, the old link and the new one to the thread
     "Compare six News writers", which patches and mails the page again. No right address: ask it to take the link off.
   - The News tools make the same wrong link every day: ask that thread to mend the tool, not the page.
5. **Check again** with `--only`, and write one line (date, links, broken, repaired, left) at the top of `docs/status/167.md` only when something was
   found. Tell him only what could not be repaired.

Verdicts: OK; BROKEN (empty, error, wrong tab, or another entry than the address names); LOOK (the page itself says it has no row for that
market, or the row is off the screen); GONE (asked twice; open it in a browser yourself before you call it dead, the program can be wrong); REFUSED (the site turns programs away: not checked, no way around it is tried).
Ordinary LOOKs: MOVE has no row in Movers, and Attention lists only markets that stand out today. Both pages say so themselves.

## What it does not test

His real sign-in; the candles on Technicals (`/api/technicals/candles`); the older part of Trend (`dash_trend`); the digest that CFTC reads beside
its tables. Sites that refuse programs are opened by nobody.

To prove that it still catches the fault of 1 Jan: `git worktree add /tmp/old f6f67a3~1`, then `node tap_links.cjs /tmp/lc/data.json /tmp/lc/old --site
/tmp/old/site --only tab=research` must name study links as BROKEN.

## The two reads

```sql
select jsonb_build_object('dash_research',(select value from dash.config where key='research_tab'),'dash_feed',(select jsonb_agg(to_jsonb(f)-'stances' order by f.family,f.d desc,f.source,f.sent_at) from dash.feeds f where (family in ('youtube','podcast') and source in ('opus','gemini') and d=(select max(d) from dash.feeds where family='takeaways')) or family='deepdive')) as data;

with m as (select max(d) d from dash.feeds where family='takeaways' and source in ('opus_writer','neon_writer')), pages as (select distinct on (source) f.* from dash.feeds f, m where f.family='takeaways' and f.d=m.d and source in ('opus_writer','neon_writer') order by source, sent_at desc) select jsonb_build_object('pages',(select jsonb_agg(to_jsonb(p)-'stances') from pages p),'dash_feed_index',(select jsonb_object_agg(family,x) from (select family,jsonb_agg(jsonb_build_object('d',d,'sources',sources) order by d desc) x from (select family,d,jsonb_agg(distinct source) sources from dash.feeds where family in ('takeaways','youtube','podcast','deepdive') group by family,d) y group by family) z),'dash_source_lists',(select jsonb_agg(jsonb_build_object('d',d,'family',family,'built_at',built_at) order by d desc,family) from dash.source_lists),'dash_source_list',(select jsonb_agg(payload||jsonb_build_object('d',s.d,'family',family,'built_at',built_at)) from dash.source_lists s, m where s.d=m.d and family in ('youtube_codex','podcast_codex')),'day',(select d from m)) as data;
```
