-- R105 amendment, Mon 21 Dec 2026: Brandt becomes one input among many; no Factor table in the email; his MOVES are the signal.
-- Source: owner's message in thread "Bring Peter Brandt's Factor trades into the desk", 21 Dec 2026 10:57 SGT
-- ("don't put table, but definitely include that thing in your process"; "not blindly copy"; "I don't want to over direct
-- either the Fable model or Opus model"). His ask is the approval; in force the same day.
update dash.rules set
  title = $t$FACTOR WATCH: Peter Brandt's Factor trades are one input among many (never copied, no table in the email); his moves are cross-checked against our own trend, momentum, technicals, analogs, Hybrid and Vol reads$t$,
  body = $b$FACTOR WATCH (owner, Sun 20 Dec 2026, revised Mon 21 Dec 2026, thread "Bring Peter Brandt's Factor trades into the desk"). Both books.

WHY (owner, 21 Dec): Brandt has been getting a lot right this year. Someone who keeps getting things right is worth watching for what he does next, the way we listen to podcasts, YouTube, X and research, but never copied: the owner wants the books' own trades, chosen by their own judgment (R85). How much weight he gets is your call, and it may rise or fall with how well his recent calls are working. Nothing here obliges a card, a TESTED line or a process step per row.

INPUT. Drive file factor_watch_latest (task about 06:24 SGT), also inlined in input bundle section 3n: one row per market from his newest Factor Update and later interim updates and chart posts (status POSITION / PENDING / WATCH / EXITED / NO_VIEW, his side, pattern, any level printed on his chart), the desk's six votes on his side (TL1 primary trend, TL1 short trend, momentum, technicals, analogs, CFTC with a crowd on his side voting against), his own 2016-24 record for the pattern and asset class (R79 prior), FLAGS (weak pattern, FX = prefer an option, stretched), and a MOVES SINCE HIS PREVIOUS UPDATE section: new trades, exits, positions dropped, side or size changes, pending orders filled, each with today's desk read beside it. If the file is not dated today or yesterday, or has a "STATE NOT CURRENT" line, use it only as background that day.

1. HIS MOVES ARE THE SIGNAL. When he enters, exits, cuts, flips or fills, ask whether our own reads have turned the same way: TL1 trend and momentum turn, Technicals tab, analogs, Hybrid and correlation shifts, Vol, seasonals, positioning and flows. When they agree, that can add confidence to a theme or a card you were already building (judged p under R85); when they disagree, our data wins unless you can say why his chart sees something ours does not. Example: seasonals and a momentum turn say DXY may be topping and he exits his last DXY long the same week.

2. OPEN CARDS. If he exits or takes the other side of a market where we hold an open or pending card, weigh it in that card's R08 review; print a line only if it changes hold / tighten / cut.

3. IF A CARD LEANS ON HIM. Add "[factor <id>]" after R66's basis sentence so the 31 Jan review can score it. Every gate stays unchanged (raw EV R52, R14, R60, sizing). Use his level only when the file prints it. FX: his FX breakouts have a median near 0R with a fat right tail, so prefer R18's option twin. WEAK PATTERN rows need a stronger desk case; STRETCHED rows prefer a pullback limit.

4. PRINT. No Factor table and no list of his trades in the email body or the full file; the owner reads Brandt himself. He appears only inside the rationale of one of our own cards or themes when he shaped it. Never copy more than 15 words of his text (subscription content).

5. FOOTER (both books; the completeness gate checks it): "Factor watch: read, <m> moves since his last update, used in <card ids or none>" (or "Factor watch: file not found").

6. REVIEW 31 Jan 2027: do [factor]-tagged cards beat the rest of the book, and did his moves lead our own signals or follow them?$b$,
  rationale = $r$Owner 20 Dec 2026 asked for Brandt's Factor trades to be read and compared with our signals. Owner 21 Dec 2026: the table in the email is not wanted; use his trades, especially his new moves, as one more input like podcasts or X, cross-checked against our own trend, momentum, analogs, Hybrid, Vol and technicals; do not copy him and do not over-direct the models.$r$
where rid = 'R105' returning rid, status, md5(body), length(body);
