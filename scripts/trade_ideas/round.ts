// A round of the Trade ideas page. Node 22, no packages. The key is read from a private file and never printed.
//   node scripts/trade_ideas/round.ts book  --model=fable --key=FILE [--out=FILE]     your own ideas: waiting, open, ended in the last 7 days
//   node scripts/trade_ideas/round.ts night --model=fable --key=FILE --out=DIR [--since=TIME]   the New York round's reading: your book, the news since, the calendar, the tabs that move during the day
//   node scripts/trade_ideas/round.ts odds  MARKET long|short STOP_ATR TARGET_ATR UNTIL   how often it happened, for any stop, target and day
//   node scripts/trade_ideas/round.ts check --file=ROUND.json                          says what would be refused; stores nothing
//   node scripts/trade_ideas/round.ts post  --file=ROUND.json --key=FILE               adds the count of past cases to each idea and stores the round
//   node scripts/trade_ideas/round.ts comment --file=COMMENT.json --key=FILE [--dry=1]   the model's comment; the same slot on the same day replaces it
// ROUND.json and COMMENT.json: docs/trade_ideas.md.
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { baseRate, checkIdea, EVof, type Idea, lossOf, market, weekdays } from '../../supabase/functions/_shared/ideas.ts';
import { args, load, type Loaded, URL_ } from './lib.ts';

const [act, ...rest] = process.argv.slice(2), o = args(rest), pos = rest.filter((x) => !x.startsWith('--'));
const today = new Date(Date.now() + 8 * 3600000).toISOString().slice(0, 10), pc = (x: number) => `${Math.round(100 * x)}%`;
const key = () => readFileSync(o.key, 'utf8').trim();
async function call(body: unknown) {
  const r = await fetch(URL_, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal: AbortSignal.timeout(120000) }), t = await r.text();
  if (!r.ok) throw new Error(`refused ${r.status}: ${t.slice(0, 300)}`);
  return JSON.parse(t);
}
const base = (x: Loaded, side: 'long' | 'short', s: number, t: number, until: string) => baseRate(x.hist, side, s, t, weekdays(today, until), x.m);
const atrs = (i: Idea, x: Loaded) => [i.stop!, i.target!].map((l) => l.atr ?? Math.abs(l.level! - (i.order?.level ?? x.last!.c)) / x.atr!);

if (act === 'book') {
  const b = JSON.stringify(await call({ key: key(), act: 'book', model: o.model }), null, 1);
  if (o.out) writeFileSync(o.out, b); console.log(o.out ? `written to ${o.out}` : b);
} else if (act === 'night') {
  // Since 08:00 in Singapore of the present Singapore trading day, when the morning package closed, unless told otherwise.
  const start = new Date(Date.now() - 4 * 3600000 + 8 * 3600000).toISOString().slice(0, 10), since = o.since || `${start}T08:00:00+08:00`;
  const raw = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades', tabs = [['ASIA FLOWS', 'asiaflows-data/asiaflows_summary.txt'], ['TECHNICALS, 4 HOURS', 'technicals-h4-data/h4_digest.txt'], ['ATTENTION', 'attention-data/desk_attention.txt']];
  const text = (f: string, no: string) => fetch(`${raw}/${f}`, { signal: AbortSignal.timeout(30000) }).then((r) => (r.ok ? r.text() : no)).catch(() => no);
  const [book, news, next, ...tab] = await Promise.all([call({ key: key(), act: 'book', model: o.model }), call({ key: key(), act: 'news', model: o.model, since }),
    text('events-data/next48h.txt', 'CALENDAR NOT AVAILABLE'), ...tabs.map(([, f]) => text(f, 'NOT AVAILABLE'))]);
  mkdirSync(o.out, { recursive: true });
  writeFileSync(`${o.out}/book.json`, JSON.stringify(book, null, 1)); writeFileSync(`${o.out}/calendar.txt`, next);
  writeFileSync(`${o.out}/dashboard.txt`, tabs.map(([n], i) => `=== ${n} (its first lines say when it was made)\n${tab[i].trim()}`).join('\n\n') + '\n');
  writeFileSync(`${o.out}/news.txt`, news.news.map((n: { at: string; subject: string; text: string }) => `=== ${n.subject} (${n.at})\n${n.text}`).join('\n\n'));
  console.log(`${book.ideas.length} ideas in the book, ${news.news.length} mails since ${since}, calendar ${next.split('\n')[1] ?? ''}`);
} else if (act === 'odds') {
  const [code, side, s, t, until] = pos, m = market(code);
  if (!m || !['long', 'short'].includes(side)) throw new Error('MARKET long|short STOP_ATR TARGET_ATR UNTIL');
  const x = await load(m), b = base(x, side as 'long', Number(s), Number(t), until);
  if (!b || !x.last || !x.atr) throw new Error('too little history');
  const line = (n: string, c: typeof b.alike) => console.log(c ? `${n}: target first ${pc(c.target)}, stop first ${pc(c.stop)}, time ran out ${pc(c.time)}; ${c.n} days, ${c.apart} cases that do not overlap` : `${n}: none`);
  console.log(`${m.name} ${side}, stop ${s} ATR, target ${t} ATR, ${weekdays(today, until)} sessions. Last ${x.last.c}, ATR ${x.atr.toPrecision(4)}. Since ${b.from}.`);
  line('All days', b.all); line(`Days like now (${b.alike_is})`, b.alike); line('Same time of year', b.season);
  const loss = lossOf(m, Number(s)), c = Number(s) * loss;
  console.log(`${m.once ? 'Booked once a day, at the price of 16:00 to 18:00 SGT: entry, stop and target. A stop' : 'A stop needs an hourly close and'} loses ${loss.toFixed(2)}R on average. A coin without an edge: target ${pc(c / (c + Number(t)))} of the times it ends at stop or target.${m.note ? `\n${m.note}` : ''}`);
} else if (act === 'check' || act === 'post') {
  const R = JSON.parse(readFileSync(o.file, 'utf8')), said: string[] = [];
  for (const i of (R.ideas ?? []) as (Idea & { base?: unknown })[]) {
    const bad = checkIdea(i, today);
    if (bad) { said.push(`REFUSED ${i.id}: ${bad}`); continue; }
    const x = await load(market(i.market)!, !i.option);
    if (x.no) { said.push(`REFUSED ${i.id}: ${x.no}`); continue; }
    if (i.option) { said.push(`ok ${i.id}: option`); continue; }
    if (!x.last || !x.atr) { said.push(`REFUSED ${i.id}: no price now`); continue; }
    if (i.order && (i.order.when === 'above' ? x.last.c >= i.order.level : x.last.c <= i.order.level)) said.push(`NOTE ${i.id}: the market is already there (${x.last.c}), so it enters at once`);
    const [s, t] = atrs(i, x), b = base(x, i.side, s, t, i.until);
    if (b) i.base = { from: b.from, all: b.all, alike: b.alike, season: b.season, alike_is: b.alike_is, stop_atr: +s.toFixed(2), target_atr: +t.toFixed(2), days: weekdays(today, i.until) };
    const loss = lossOf(x.m, s), ev = EVof(t / s, i.odds!, loss), note = b ? `history: target first ${pc(b.all.target)}, stop first ${pc(b.all.stop)}${b.alike ? `; days like now ${pc(b.alike.target)}, ${pc(b.alike.stop)} (${b.alike.apart} apart)` : ''}` : 'no history to count';
    said.push(`${ev > 0 || i.hedge ? 'ok' : 'REFUSED'} ${i.id}: ${i.market} ${i.side} at ${i.order ? `${i.order.level} once it trades ${i.order.when} (now ${x.last.c})` : x.last.c}, stop ${s.toFixed(2)} ATR, target ${t.toFixed(2)} ATR, your odds ${pc(i.odds!.target)}, ${pc(i.odds!.stop)}, ${pc(i.odds!.time)}, a stop loses ${loss.toFixed(2)}R on average, EV ${ev.toFixed(2)}R; ${note}`);
  }
  console.log(said.join('\n') || 'no new ideas');
  if (act === 'post') console.log(JSON.stringify(await call({ ...R, act: 'post', key: key() }), null, 1));
} else if (act === 'comment') {
  console.log(JSON.stringify(await call({ ...JSON.parse(readFileSync(o.file, 'utf8')), act: 'comment', key: key(), ...(o.dry ? { dry: true } : {}) }), null, 1));
} else throw new Error('book, night, odds, check, post or comment');
