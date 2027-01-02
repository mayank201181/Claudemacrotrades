// dash-ideas: the Trade ideas tab (owner's ask, 30 Dec 2026). The rules are in _shared/ideas.ts; tables in migration 071.
//   { token }                       twice an hour by pg_cron: enters waiting ideas, marks and closes open ones.
//   { token, due: true }            every two minutes while an idea waits for its entry or its close: only those, at the live price.
//   { key, act: 'post', model, round, ideas, changes, note, dry }   a model's round: checks everything, stores what passes,
//                                   and says for each line what happened. Nothing is dropped in silence.
//   { key, act: 'book', model }     that model's own ideas, for it to look through before a round.
//   { key, act: 'comment', model, slot, comment, dry }   the model's comment of the day (or a study of the desk, model 'desk'), shown in the Brief; the same slot on the same day replaces it.
//   { key, act: 'history', market }  the desk's own daily closes of a market for which Yahoo has no long history (`desk` in MARKETS).
//   { key, act: 'news', model, since }   Grok's live mails since a moment, as text, for the New York round.
// The key opens only this; its SHA-256 and end date stand in dash.trade_ideas_key. No order is ever sent anywhere.
import postgres from 'npm:postgres@3.4.4';
import { advance, bars, book, type Change, change, checkComment, checkIdea, fixText as fix, type Idea, indexQuote, legQuote, type Market, market, minutes, missed, onceADay, overnight, type Prices, quote, reviewDue, seen, spreadBars, spreadQuote, type Row, sizeBad, unpriceable } from '../_shared/ideas.ts';
import { fetchYahooChart, newBreaker } from '../_shared/yahoo.ts';

const sql = postgres(Deno.env.get('SUPABASE_DB_URL')!, { max: 1, prepare: false });
const json = (v: unknown, status = 200) => new Response(JSON.stringify(v), { status, headers: { 'Content-Type': 'application/json' } });
const plain = (h: string) => h.replace(/<a [^>]*href="([^"]*)"[^>]*>(.*?)<\/a>/gs, (_, u, t) => (t.includes('http') ? u : `${t} ${u}`)).replace(/<(br|\/p|\/li|\/h\d|\/tr)[^>]*>/g, '\n').replace(/<[^>]+>/g, '')
  .replace(/&nbsp;/g, ' ').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, '&').replace(/\n{3,}/g, '\n\n').trim();
type Rec = { model: string; n: number; uid: string; status: Row['status']; body: Idea; posted_at: Date; updated_at: Date; s: Row['s']; log: unknown[] };
const row = (r: Rec): Row => ({ status: r.status, body: r.body, posted: r.posted_at.getTime(), s: r.s });

async function price(only?: string, due = false) {
  const all = await sql<Rec[]>`select model, n, uid, status, body, posted_at, s, log from dash.trade_ideas where status in ('waiting', 'open') and (${only ?? null}::text is null or model = ${only ?? null}) order by model, n`;
  // The test rows are priced only when asked for by name.
  const recs = all.filter((r) => (only || r.model !== 'test') && (!due || r.status === 'waiting' || r.s.ask != null)), now = Date.now(), breaker = newBreaker(), got = new Map<string, Promise<unknown>>();
  const chart = (sym: string, iv: string, range: string) => {
    const k = `${sym}|${iv}|${range}`;
    if (!got.has(k)) got.set(k, fetchYahooChart(sym, iv, range, { breaker }).then((x) => x.json));
    return got.get(k)!;
  };
  const load = async (r: Rec, m: Market): Promise<Prices> => {
    const wait = r.status === 'waiting', fx = /=X$/.test(m.sym);
    if (m.legs) { const [x, y] = await Promise.all(m.legs.map((l) => chart(l.sym, '60m', '3mo'))); return { h: spreadBars(m, bars(x, m.legs[0].sym, false), bars(y, m.legs[1].sym, false)), d: [], q: spreadQuote(m, legQuote(m.legs[0], x), legQuote(m.legs[1], y)) }; }
    if (m.once) return { h: onceADay(m, bars(await chart(m.sym, '60m', '3mo'), m.sym, false)), d: [] };
    const j = await chart(m.sym, '60m', '3mo'), p: Prices = { h: bars(j, m.sym, false), q: quote(j), d: wait && !fx ? bars(await chart(m.sym, '1d', '6mo'), m.sym, true) : [] };
    if ((wait || r.s.ask != null) && !m.last) p.m = minutes(await chart(m.sym, '1m', '1d'));
    if (r.body.option) {
      if (m.fut) {
        const f = await chart(m.fut, '60m', '3mo'), hf = bars(f, m.fut, false);
        p.q = indexQuote(p.q!, quote(f), p.h, hf, r.body.until); p.h = overnight(p.h, hf, r.body.until);
      }
      p.vol = bars(await chart(m.vol!, '60m', '1mo'), m.vol!, false);
      if (wait) {
        const irx = bars(await chart('^IRX', '1d', '1mo'), '^IRX', true).at(-1);
        if (irx) p.rate = Math.log(1 + irx.c / 100);
        // deno-lint-ignore no-explicit-any
        const dv = m.divs ? await chart(m.divs, '1d', '1y&events=div') as any : null, res = dv?.chart?.result?.[0], c = res?.meta?.regularMarketPrice;
        if (!m.divs) p.div = 0;
        // deno-lint-ignore no-explicit-any
        else if (c > 0) p.div = Object.values(res.events?.dividends ?? {}).reduce((x: number, v: any) => x + (v.amount || 0), 0) / c;
      }
    }
    return p;
  };
  const out: Record<string, string> = {};
  for (let k = 0; k < recs.length; k += 6) await Promise.all(recs.slice(k, k + 6).map((r) => market(r.body.market)).filter(Boolean).flatMap((m) => m!.legs ?? [m!]).map((m) => chart(m.sym, '60m', '3mo')));
  for (const r of recs) {
    const m = market(r.body.market)!, name = `${r.model} ${r.n}`;
    try {
      const p = await load(r, m);
      if (!p.h.length) { out[name] = 'no price'; continue; }
      const was = row(r), now1 = seen(was, m, p.h, now), said = advance(now1, m, p, now), a = typeof said === 'string' ? now1 : said;
      if (typeof said === 'string' && now1 === was) { out[name] = said; continue; }
      // Only if nobody changed the row in between: a change of mind that arrives now is priced on the next run.
      const w = await sql`update dash.trade_ideas set status = ${a.status}, s = ${sql.json(a.s as never)}, updated_at = now()
        where model = ${r.model} and n = ${r.n} and status = ${r.status} and s = ${sql.json(r.s as never)}`;
      out[name] = !w.count ? 'changed meanwhile' : typeof said === 'string' ? said : a.status;
    } catch (e) { out[name] = String((e as Error)?.message ?? e).slice(0, 160); }
  }
  return out;
}

// deno-lint-ignore no-explicit-any
async function post(b: any) {
  const model = b.model, now = Date.now(), today = new Date(now + 8 * 3600000).toISOString().slice(0, 10), said: string[] = [];
  let fresh = 0, changed = 0;
  const ideas: Idea[] = b.ideas ?? [], changes: Change[] = b.changes ?? [];
  if (!Array.isArray(ideas) || !Array.isArray(changes)) return json({ error: 'ideas and changes are lists' }, 400);
  // Ideas may come at any time (his words 1 Jan 2027, 09:32 SGT); without a round it counts to the nearer one.
  if (!['morning', 'night'].includes(b.round)) b.round = new Date(now + 8 * 3600000).getUTCHours() < 17 && new Date(now + 8 * 3600000).getUTCHours() > 4 ? 'morning' : 'night';
  for (const c of changes) {
    const [r] = await sql<Rec[]>`select * from dash.trade_ideas where model = ${model} and n = ${Number(c?.n) || 0}`;
    if (!r) { said.push(`REFUSED change ${c?.n}: no such idea`); continue; }
    if (c.do === 'fix') {
      const f = fix(r.body, c);
      if (typeof f === 'string' || r.status === 'void') { said.push(`REFUSED change ${c.n} fix: ${typeof f === 'string' ? f : 'it was never entered'}`); continue; }
      if (!b.dry) await sql`update dash.trade_ideas set body = body || ${sql.json(f.text as never)}, log = log || ${sql.json([{ at: now, do: 'fix', was: f.was, to: null, why: String(c.why).slice(0, 500) }] as never)}, updated_at = now() where model = ${model} and n = ${r.n}`;
      said.push(`ok change ${c.n} fix`); continue;
    }
    const x = change(row(r), market(r.body.market)!, c, now);
    if (typeof x === 'string') { said.push(`REFUSED change ${c.n} ${c.do}: ${x}`); continue; }
    const line = { at: now, do: c.do, was: x.was, to: x.to, why: String(c.why).slice(0, 2000), ...(c.odds ? { odds: c.odds } : {}) };
    if (!b.dry) {
      const w = await sql`update dash.trade_ideas set s = ${sql.json(x.s as never)}, log = log || ${sql.json([line] as never)}, updated_at = now() where model = ${model} and n = ${r.n} and s = ${sql.json(r.s as never)}`;
      if (!w.count) { said.push(`REFUSED change ${c.n}: its price was being updated, send it again`); continue; }
    }
    changed++; said.push(`ok change ${c.n} ${c.do}`);
  }
  const rows = (await sql<Rec[]>`select * from dash.trade_ideas where model = ${model}`).map(row);
  for (const i of ideas) {
    const bad = checkIdea(i, today), m = market(i?.market)!;
    if (bad) { said.push(`REFUSED ${i?.id}: ${bad}`); continue; }
    const big = sizeBad(book(rows), i.size);
    if (JSON.stringify(i).length > 40000) { said.push(`REFUSED ${i.id}: too long`); continue; }
    if ((await sql`select 1 from dash.trade_ideas where model = ${model} and uid = ${i.id}`).length) { said.push(`already there: ${i.id}`); continue; }
    if (big) { said.push(`REFUSED ${i.id}: ${big}`); continue; }
    // What can never be priced is refused here, not stored to wait for ever.
    const get = (s: string, iv: string, range: string) => fetchYahooChart(s, iv, range).then((r) => bars(r.json, s, iv === '1d')).catch(() => []);
    const [x, y] = await Promise.all(m.legs ? m.legs.map((l) => get(l.sym, '60m', '3mo')) : [get(m.sym, '60m', '3mo'), /=X$/.test(m.sym) ? [] : get(m.sym, '1d', '6mo')]);
    const no = m.legs ? unpriceable(m, spreadBars(m, x, y), [], now) : unpriceable(m, m.once ? onceADay(m, x) : x, y, now);
    if (no) { said.push(`REFUSED ${i.id}: ${no}`); continue; }
    rows.push({ status: 'waiting', body: i, posted: now, s: {} });
    if (b.dry) { fresh++; said.push(`ok ${i.id}`); continue; }
    const [r] = await sql`insert into dash.trade_ideas (model, n, uid, d, round, body)
      select ${model}, coalesce(max(n), 0) + 1, ${i.id}, ${today}, ${b.round}, ${sql.json({ ...i, market: m.code, name: m.name, cls: m.cls, dp: m.dp, ...(m.legs ? { kind: m.curve ? 'curve' : 'ratio', note: m.note } : {}), ...(m.once ? { once: true } : {}) } as never)} from dash.trade_ideas where model = ${model} returning n`;
    fresh++; said.push(`ok ${i.id} is number ${r.n}`);
  }
  if (!b.dry) await sql`insert into dash.trade_rounds (model, d, round, note, fresh, changed) values (${model}, ${today}, ${b.round}, ${String(b.note ?? '').slice(0, 1500)}, ${fresh}, ${changed})
    on conflict (model, d, round) do update set at = now(), note = coalesce(nullif(excluded.note, ''), trade_rounds.note), fresh = trade_rounds.fresh + excluded.fresh, changed = trade_rounds.changed + excluded.changed`;
  for (const r of await sql<Rec[]>`select * from dash.trade_ideas where model = ${model}`) if (reviewDue({ ...row(r), log: r.log as { at: number }[] }, now)) said.push(`DECIDE: the review of hedge ${r.n} is due. Send a change for it: keep, close, stop, target or until, with why`);
  for (const r of await sql<Rec[]>`select * from dash.trade_ideas where model = ${model} and status = 'void'`) if (missed(row(r), r.updated_at.getTime(), now)) said.push(`DECIDE: idea ${r.n} (${r.body.market}) did not enter: ${r.s.void_why}. Post it again with new levels under a new id, or leave it`);
  return json({ said, dry: !!b.dry, priced: b.dry ? null : await price(model) });
}

Deno.serve(async (req) => {
  try {
    const b = await req.json().catch(() => ({}));
    if (b.token) {
      const [c] = await sql`select value #>> '{}' as t from dash.config where key = 'ingest_token'`;
      if (!c || b.token !== c.t) return json({ error: 'not authorised' }, 401);
      return json({ ok: true, ideas: await price(undefined, !!b.due) });
    }
    const [k] = await sql`select 1 from dash.trade_ideas_key where valid_till > now() and key_sha256 = encode(sha256(convert_to(${String(b.key ?? '')}, 'UTF8')), 'hex')`;
    if (!k) return json({ error: 'not authorised' }, 401);
    if (b.act === 'history') {
      const d = market(b.market)?.desk;
      if (!d) return json({ error: 'no desk history for this market' }, 400);
      const get = async (id: string) => (await sql<{ d: string; v: number }[]>`select distinct on (as_of) as_of::text d, value::float8 v from msd.observations
        where series_id = ${id} and quality::text = 'OK' order by as_of, vintage_date desc, retrieved_at desc`).filter((x) => x.v > 0);
      const a = await get(d[0]), q = d[1] ? new Map((await get(d[1])).map((x) => [x.d, x.v])) : null;
      return json({ closes: a.filter((x) => !q || q.has(x.d)).map((x) => [x.d, q ? x.v / q.get(x.d)! : x.v]) });
    }
    if (b.act === 'comment') {
      if (!['fable', 'neon', 'desk', 'test'].includes(b.model)) return json({ error: 'model is fable, neon or desk' }, 400);
      const own = await sql<{ n: number }[]>`select n from dash.trade_ideas where model = ${b.model}`;
      const c = checkComment(b.comment, own.map((x) => x.n), b.model === 'desk'), d = new Date(Date.now() + 8 * 3600000).toISOString().slice(0, 10), slot = String(b.slot ?? 'daily');
      if (typeof c === 'string') return json({ said: [`REFUSED comment: ${c}`], dry: !!b.dry });
      if (!/^[a-z0-9-]{1,40}$/.test(slot)) return json({ said: ['REFUSED comment: slot is 1 to 40 small letters, digits or dashes'], dry: !!b.dry });
      if (c.question && slot === 'daily') return json({ said: ['REFUSED comment: an answer to a question needs a slot of its own, such as trump-2200, so that it does not replace the comment of the day'], dry: !!b.dry });
      if (!b.dry) await sql`insert into dash.trade_comments (model, d, slot, body) values (${b.model}, ${d}, ${slot}, ${sql.json(c as never)}) on conflict (model, d, slot) do update set body = excluded.body, at = now()`;
      return json({ said: [`ok comment of ${d}, ${slot}`], dry: !!b.dry });
    }
    if (!['fable', 'neon', 'test'].includes(b.model)) return json({ error: 'model is fable or neon' }, 400);
    if (b.act === 'post') return await post(b);
    if (b.act === 'book') {
      const rows = await sql`select n, uid, status, posted_at, updated_at, body, s, log from dash.trade_ideas where model = ${b.model} and (status in ('waiting', 'open') or updated_at > now() - interval '7 days') order by n`;
      const all = (await sql<Rec[]>`select * from dash.trade_ideas where model = ${b.model}`).map(row);
      const not_entered = rows.filter((r) => missed(row(r as unknown as Rec), +new Date(r.updated_at), Date.now())).map((r) => ({ n: r.n, why: r.s.void_why, decide: 'post it again with new levels under a new id, or leave it' }));
      // Its own comments only: the two models never see each other's.
      const comments = await sql`select d::text, slot, at, body from dash.trade_comments where model = ${b.model} order by at desc limit 3`;
      return json({ model: b.model, comments, budget: book(all), not_entered, review_due: rows.filter((r) => reviewDue({ ...row(r as unknown as Rec), log: r.log }, Date.now())).map((r) => r.n), ideas: rows });
    }
    if (b.act === 'news') {
      // Grok's live mails as they reached the dashboard since a moment, as plain text: what a night round reads instead of the whole package.
      const since = new Date(b.since);
      if (!(Date.now() - since.getTime() < 4 * 86400000)) return json({ error: 'since is a time within the last 4 days' }, 400);
      const rows = await sql`select subject, sent_at, sections from dash.feeds where family = 'groklive' and sent_at > ${since} order by sent_at`;
      return json({ news: rows.map((r) => ({ at: r.sent_at, subject: r.subject, text: (r.sections ?? []).map((x: { html?: string }) => plain(x.html ?? '')).join('\n') })) });
    }
    return json({ error: 'act is post, comment, book or news' }, 400);
  } catch (e) { return json({ error: String((e as Error)?.message ?? e).slice(0, 300) }, 500); }
});
