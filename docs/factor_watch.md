# Factor watch (R105)

Built 20 Dec 2026 on the owner's ask (thread "Bring Peter Brandt's Factor trades into the desk"): read Peter Brandt's
Factor material as it comes, set his trades and charts against the desk's own trend, analogs, technicals, positioning
and CFTC reads, and make decisions in both Takeaways. Follows the 13 Dec Brandt study (STATUS Open items 63, R79).

The Factor emails (`plb@peterlbrandt.com`, "New Factor Report") carry only a link. The reports themselves are PDFs in
the site's public media archive (`wp-json/wp/v2/media`, public uploads), so a cloud run reads them without a sign-in.
Everything read from the site is subscription content: it lives in project files `factor_watch/` and the private Drive
folder, never in this repository.

| Piece | Where |
|---|---|
| Fetch | `scripts/factor_watch/fetch_docs.py` (= project files `factor_watch/scripts/`, keep identical): new PDFs since `seen.txt`, text + one PNG per page |
| Parse | the morning run reads the new documents and their chart pages and rewrites project files `factor_watch/positions.tsv` (a weekly Factor Update replaces it; interim updates and posts change only the markets they name) |
| Join | `scripts/factor_watch/join_desk.py`: per row, six desk votes (TL1 primary, TL1 short, momentum, technicals agreement + confluence, analogs 60-session median of the 5 closest 120-session paths, CFTC z signed to the series, crowd on his side votes against) -> CONFIRMS / MIXED / CONFLICTS / NO DESK DATA, plus his own pattern and asset-class record (R79 prior) and flags (weak pattern, FX = prefer an option, stretched). Markets with no Trend/Technicals row get a trend proxy from the analogs book's closes (MA20 vs MA100, MA5 vs MA35) |
| Priors | `scripts/factor_watch/build_priors.py` -> project files `factor_watch/priors.tsv` from the private study table `brandt_study/data/trades_enriched.csv` |
| Task | `trig_01DcmHTyoi9TYLJVARnTcgpi`, 06:24 SGT daily, fresh session (project thread), loader reads the project-files copy of `scripts/factor_watch/factor_watch_prompt.txt` (edit = copy the file there, no task change) |
| Output | project files `factor_watch/runs/factor_watch_<date>.txt` (inlined in the input bundle, section 3n) + Drive `factor_watch_latest` (folder `1LLeu…`), `factor_watch/status.csv` |
| Rule | R105, both books, in force 20 Dec 2026, revised 21 Dec: Brandt is one input among many, never copied; no Factor table in the email; his moves (MOVES SINCE HIS PREVIOUS UPDATE, from `positions_prev.tsv`) are cross-checked against our own trend, momentum, technicals, analogs, Hybrid and Vol; a card that leans on him is tagged `[factor <id>]`; footer "Factor watch:" (completeness gate) |
| Tests | `python3 -I scripts/factor_watch/test_factor_watch.py` (synthetic inputs only) |

The verdict is a tally of the desk's own reads, not a model with tested weights; R85 judgment decides. The 31 Jan 2027
review scores `[factor]` cards and whether his moves led our own signals or followed them.

First file, 20 Dec 2026: 18 rows; 3 CONFIRMS, 7 MIXED, 1 CONFLICTS, 4 NO DESK DATA. Which markets and sides they are
stays in the private project-files copy: Factor positions are subscription content and never go in this public repo.
CFTC reads flagged `late` (report overdue) cast no positioning vote and print their age. A ta_summary older than 2 days
or an analogs book cut more than 5 days back casts no vote and is named under INPUT PROBLEMS.
