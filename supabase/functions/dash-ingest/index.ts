// dash-ingest: receives raw digest emails (Gmail get_thread JSON) and trade_book_current
// Drive docs, stores them verbatim in dash.raw, and parses them into the dash tables; also loads
// drivers-engine snapshots (kind 'drivers') through dash.put_drivers.
// Auth: body.token must equal dash.config.ingest_token. {kind:'reparse'} replays dash.raw.
import postgres from 'npm:postgres@3.4.4';
import { isOlderBook, parseDigest, parseEmailTested, parseTradeBook, setPrivateTerms, type Tested } from '../_shared/parse.ts';
import { parseFeed, privacyFilter, type Family, type FeedSection } from '../_shared/feeds.ts';
import { extractQuestions, parseBriefState, type StateQuestion } from '../_shared/questions.ts';
import { cleanText, isBookSection, parseGeminiExits, parseGeminiProposals, parseGeminiTrades, settleGeminiExit, type HeldCard } from '../_shared/gemini.ts';

const sql = postgres(Deno.env.get('SUPABASE_DB_URL')!, { max: 1, prepare: false });

type Json = Record<string, unknown>;
type Db = typeof sql | postgres.TransactionSql;

// A16 EDGE-03: a digest or a book is written in ONE transaction (a failed child write used to leave the new parent
// with old or missing children), under one advisory lock, so two overlapping ingests cannot interleave.
const atomically = <T>(f: (tx: postgres.TransactionSql) => Promise<T>): Promise<T> =>
  sql.begin(async (tx) => {
    await tx`select pg_advisory_xact_lock(hashtext('dash.ingest_book_digest'))`;
    return f(tx);
  }) as Promise<T>;

// Raw copies keep only what re-parsing needs: no plain-text body, no ADMIN FLAGS section.
function rawCopy(m: Json): Json {
  const html = String(m.htmlBody ?? m.html ?? '').replace(/<h2[^>]*>\s*(?:<[^>]+>\s*)*ADMIN FLAGS[\s\S]*?(?=<h2\b|$)/i, '');
  return { id: m.id, subject: m.subject, date: m.date, htmlBody: html };
}

async function upsertTested(sql: Db, rows: Tested[]) {
  for (const t of rows) {
    await sql`insert into dash.tested ${sql({ ...t, idea: t.idea.slice(0, 500) } as Json)}
      on conflict (model, d, idea) do update set seq = excluded.seq, proxy = excluded.proxy, direction = excluded.direction,
        verdict = excluded.verdict, fail_code = excluded.fail_code, covered_by = excluded.covered_by, rr = excluded.rr,
        p = excluded.p, p0 = excluded.p0, ev = excluded.ev, reason = excluded.reason, source = excluded.source`;
  }
}

// The odds engine as printed: today's moves, list changes and resolutions replace whatever an
// earlier copy of the same digest left for that day.
async function ingestQuestions(sql: Db, model: string, d: string, html: string): Promise<string> {
  const q = extractQuestions(html, d);
  await sql`delete from dash.q_moves where model = ${model} and d = ${d}`;
  await sql`delete from dash.q_events where model = ${model} and d = ${d}`;
  for (const m of q.moves) {
    await sql`insert into dash.q_moves (model, d, qid, tag_n, net, net_val, question, resolves, resolves_text, implied, priced, evidence)
      values (${model}, ${d}, ${m.qid}, ${m.tag_n}, ${m.net}, ${m.net_val}, ${m.question}, ${m.resolves}, ${m.resolves_text},
        ${m.implied}, ${m.priced}, ${sql.json(m.evidence as unknown as Json)})`;
  }
  for (const e of q.events) {
    await sql`insert into dash.q_events (model, d, kind, qid, body) values (${model}, ${d}, ${e.kind}, ${e.qid}, ${sql.json(e.body as Json)})
      on conflict (model, d, kind, qid) do update set body = excluded.body`;
  }
  if (q.scorecard) {
    await sql`insert into dash.q_scorecard (model, d, body) values (${model}, ${d}, ${sql.json(q.scorecard)})
      on conflict (model, d) do update set body = excluded.body`;
  } else {
    // EDGE-009: a copy that replaces the day's digest without a scorecard leaves none behind from the older copy.
    await sql`delete from dash.q_scorecard where model = ${model} and d = ${d}`;
  }
  return `${q.moves.length} odds moves, ${q.events.length} list events`;
}

// brief_state_current (Drive): one q_state row per question, dated by the doc's "Last updated".
async function ingestBriefState(model: string, text: string): Promise<string[]> {
  const bs = parseBriefState(text);
  const asOf = bs.updated?.slice(0, 10);
  if (!asOf) throw new Error('brief state: no "Last updated" line');
  for (const q of bs.questions as StateQuestion[]) {
    await sql`insert into dash.q_state (model, as_of, qid, question, rule, status, opened, resolves, closed, bucket, net_to_date,
        last_moved, flagged, open_implied, last_implied, entries)
      values (${model}, ${asOf}, ${q.qid}, ${q.question}, ${q.rule}, ${q.status}, ${q.opened}, ${q.resolves}, ${q.closed}, ${q.bucket},
        ${q.net_to_date}, ${q.last_moved}, ${q.flagged}, ${q.open_implied}, ${q.last_implied},
        ${sql.json(q.entries.map((e) => ({ d: e.d, net: e.net, implied: e.implied.slice(0, 300) })) as unknown as Json)})
      on conflict (model, as_of, qid) do update set question = excluded.question, rule = excluded.rule, status = excluded.status,
        opened = excluded.opened, resolves = excluded.resolves, closed = excluded.closed, bucket = excluded.bucket,
        net_to_date = excluded.net_to_date, last_moved = excluded.last_moved, flagged = excluded.flagged,
        open_implied = excluded.open_implied, last_implied = excluded.last_implied, entries = excluded.entries`;
  }
  return [`brief state ${model} ${asOf}: ${bs.questions.length} questions`];
}

// One transaction per message, so one bad message does not hold back the others.
async function ingestThread(data: Json): Promise<string[]> {
  const out: string[] = [];
  for (const m of (data.messages as Json[] | undefined) ?? [data]) out.push(...await atomically((tx) => writeThread(tx, { messages: [m] })));
  return out;
}

async function writeThread(sql: Db, data: Json): Promise<string[]> {
  const out: string[] = [];
  const msgs = (data.messages as Json[] | undefined) ?? [data];
  for (const m of msgs) {
    const msg = m as { id: string; subject: string; date: string; htmlBody?: string };
    const dg = parseDigest(msg);
    if (!dg) {
      const fd = parseFeed(msg);
      if (!fd) continue;
      // The Email Digest is mostly personal: only its parsed newsletter sections are kept, never the raw email.
      // Grok's daytime mails (about 25 a day) are kept once too: the mail itself stays in Gmail.
      if (fd.family !== 'substack' && fd.family !== 'groklive') {
        await sql`insert into dash.raw (kind, model, d, source_id, payload)
          values ('gmail_thread', ${fd.source}, ${fd.d}, ${msg.id}, ${sql.json(rawCopy(m as Json))})
          on conflict (kind, source_id) do update set payload = excluded.payload, received_at = now()`;
      }
      await sql`insert into dash.feeds (gmail_id, family, source, d, subject, sent_at, intro, sections, stances, parsed_at)
        values (${fd.gmail_id}, ${fd.family}, ${fd.source}, ${fd.d}, ${fd.subject}, ${fd.sent_at}, ${fd.intro},
          ${sql.json(fd.sections as unknown as Json)}, ${fd.stances}, now())
        on conflict (gmail_id) do update set family = excluded.family, source = excluded.source, d = excluded.d,
          subject = excluded.subject, sent_at = excluded.sent_at, intro = excluded.intro, sections = excluded.sections,
          stances = excluded.stances, parsed_at = now()`;
      out.push(`feed ${fd.family}/${fd.source} ${fd.d}: ${fd.sections.length} sections`);
      // The Gemini book comes from the Carbon edition (it prints each card's spot ref for forwards and NDFs) and, since
      // Carbon stopped printing its book section on 1 Dec 2026, from the Pipeline Neon edition too. Levels already held
      // are never replaced, so a Carbon spot-ref shift stands; a new forward first seen in Pipeline Neon is marked as printed.
      if (fd.family === 'takeaways' && (fd.source === 'carbon' || fd.source === 'pipeline_neon')) {
        out.push(await writeGeminiBook(sql, fd.d, fd.sent_at, fd.sections));
      }
      continue;
    }
    await sql`insert into dash.raw (kind, model, d, source_id, payload)
      values ('gmail_thread', ${dg.model}, ${dg.d}, ${msg.id}, ${sql.json(rawCopy(m as Json))})
      on conflict (kind, source_id) do update set payload = excluded.payload, received_at = now()`;
    // A shorter mail without themes (a pointer to Drive, a note on a re-run, a delivery test, an empty body) never
    // replaces a full edition of the same day. Its raw copy is kept above. Such mails emptied the pages of 24 Nov and
    // 14 Dec 2026. A longer one still wins: the complete edition of 20 Dec printed its themes in another layout.
    if (!dg.themes.length) {
      const size = JSON.stringify([dg.sixty, dg.sections]).length;
      const blank = !dg.sixty.length && !dg.sections.length && !dg.trade_block;
      const [held] = await sql`select jsonb_array_length(themes) > 0 as full,
          length(sixty::text) + length(themes::text) + length(sections::text) as size,
          jsonb_array_length(sixty) + jsonb_array_length(sections) > 0 or trade_block is not null as filled
        from dash.digests where model = ${dg.model} and d = ${dg.d}`;
      if ((held?.full && size < held.size) || (blank && held?.filled)) {
        out.push(`digest ${dg.model} ${dg.d}: mail without themes kept as raw only, the full edition stays`);
        continue;
      }
    }
    await sql`insert into dash.digests (model, d, subject, gmail_id, sent_at, built, header, sixty, themes, sections, trade_block, parsed_at)
      values (${dg.model}, ${dg.d}, ${dg.subject}, ${dg.gmail_id}, ${dg.sent_at}, ${dg.built}, ${dg.header},
        ${sql.json(dg.sixty)}, ${sql.json(dg.themes as unknown as Json)}, ${sql.json(dg.sections as unknown as Json)}, ${dg.trade_block}, now())
      on conflict (model, d) do update set subject = excluded.subject, gmail_id = excluded.gmail_id, sent_at = excluded.sent_at,
        built = excluded.built, header = excluded.header, sixty = excluded.sixty, themes = excluded.themes,
        sections = excluded.sections, trade_block = excluded.trade_block, parsed_at = now()
      where excluded.sent_at >= dash.digests.sent_at or dash.digests.gmail_id = excluded.gmail_id
        or dash.digests.subject ~* '\\mpart\\s+([2-9]|[1-9][0-9])\\s+of\\s+[0-9]+'`;
    // A later copy of the same day's digest (a re-run) wins; an older one never overwrites it, neither its
    // parent row nor the tested lines and odds taken from it (EDGE-008).
    const [cur] = await sql`select gmail_id from dash.digests where model = ${dg.model} and d = ${dg.d}`;
    const current = cur?.gmail_id === msg.id;
    // The email prints the top tested lines; the ledger has all of them and wins when present.
    const [{ n }] = await sql`select count(*)::int n from dash.tested where model = ${dg.model} and d = ${dg.d} and source = 'ledger'`;
    // A16 EDGE-02: a replacement copy with no trade block also clears the superseded copy's email-tested lines.
    if (current && n === 0) {
      await sql`delete from dash.tested where model = ${dg.model} and d = ${dg.d} and source = 'email'`;
      if (dg.trade_block) await upsertTested(sql, parseEmailTested(dg.trade_block, dg.model, dg.d));
    }
    // EDGE-015: an HTML-only message ('html', no 'htmlBody') is parsed for its odds too.
    const qs = current ? await ingestQuestions(sql, dg.model, dg.d, String(msg.htmlBody ?? (m as Json).html ?? '')) : 'questions skipped (older copy)';
    out.push(`digest ${dg.model} ${dg.d}: ${dg.themes.length} themes, ${dg.sixty.length} bullets, ${qs}`);
  }
  return out;
}

// Gemini's open trades, lifted from its edition's book section so dash-mark can mark them with our prices.
// A closed trade is never reopened or re-levelled; an older email only adds trades not yet known and exits; a trade
// closes at the exit price an edition prints for it, else, once the book has not listed it for three days, as dropped.
async function writeGeminiBook(sql: Db, d: string, sentAt: string, sections: { title: string; html: string }[]): Promise<string> {
  // Owner's decision, 27 Dec 2026: while dash.config has `trade_upkeep_stopped` the open trades stay exactly as they
  // are, so an edition adds, re-levels, closes and drops nothing. Undo: delete that row (dash-mark reads it too).
  const [{ off }] = await sql`select exists (select 1 from dash.config where key = 'trade_upkeep_stopped') as off`;
  if (off) return 'gemini book: trade upkeep stopped, book left as held';
  const book = sections.filter((s) => isBookSection(s.title));
  // `d` is the edition's digest date in Singapore time: the opened/filled fallback for a card that prints no open date.
  const warnings: string[] = [];
  const bookHtml = book.map((s) => s.html).join(' ');
  const trades = parseGeminiTrades(bookHtml, d, warnings);
  // Exits before the cards: a closed row that repeats its old levels would otherwise close the trade without its price.
  // An exit is a fact whatever the age of the email, so a replayed edition can still settle a trade held open, one
  // closed with no result, or one closed as dropped at our mark of some days later.
  const left: string[] = [], refused = new Set<string>();
  for (const x of parseGeminiExits(bookHtml, d)) {
    // A close is final here, so an edition that also lists the trade as live waits for the next one.
    if (x.live) { warnings.push(`${x.pid}: exit printed, but the same edition also lists it as live`); refused.add(x.pid); continue; }
    const [h] = await sql`select direction, entry, stop, target, meta from dash.trades where model = 'gemini' and pid = ${x.pid}
      and filled is not null and (status in ('open', 'pending')
        or (status like 'closed%' and (result_r is null or meta->>'close_basis' like 'dropped from the Gemini book%')))`;
    if (!h) continue;
    const s = settleGeminiExit(h as unknown as HeldCard, x);
    if ('refused' in s) { warnings.push(s.refused); refused.add(x.pid); continue; }
    await sql`update dash.trades set status = ${s.status}, closed = ${x.closed ?? d}, exit_reason = ${s.exit_reason}, result_r = ${s.result_r},
        meta = (meta - array['exit_note', 'close_mark_as_of', 'close_mark_stale'])
          || ${sql.json({ exit_px: s.exit_px, gemini_exit: x.exit, close_basis: `exit price printed by Gemini, edition of ${d}` })}, updated_at = now()
      where model = 'gemini' and pid = ${x.pid}`;
    left.push(`${x.pid} ${s.result_r}R`);
  }
  const warn = (left.length ? `, closed at the printed exit ${left.join(' ')}` : '') + (warnings.length ? `; WARNINGS: ${warnings.join('; ')}` : '');
  // An edition with no book cards leaves the book alone (Carbon has printed none since 1 Dec 2026).
  if (!trades.length) return `gemini book: no cards in this edition, book left as held${warn}`;
  // R66: a booked card with no WHY takes the reason of the newest Neon/Carbon/Pipeline Neon proposal on the same proxy
  // and side from the last 10 days (the Marker books a proposal a day later without its reason).
  if (trades.some((t) => !t.thesis && t.proxy)) {
    const recent = await sql`select sections, source, sent_at from dash.feeds where family = 'takeaways' and source in ('neon', 'carbon', 'pipeline_neon')
        and d >= (${d}::date - 10) and d <= ${d}::date
        and sent_at <= ${sentAt}::timestamptz order by sent_at desc, gmail_id desc`;
    const props = recent.flatMap((r) => {
      const parts = (r.sections ?? []) as { html?: string }[];
      return parseGeminiProposals(parts.map((x) => x.html ?? '').join(' '))
        .map((p) => ({ ...p, sent: new Date(String(r.sent_at)).getTime(), source: String(r.source) }));
    });
    for (const t of trades) {
      if (t.thesis || !t.proxy) continue;
      // A57-031. A replay may also be the first listing we see of an earlier fill.
      const clock = t.filled?.match(/ (\d{2}:\d{2}) SGT$/)?.[1] ?? '23:59:59.999';
      const until = Date.parse((t.opened ?? d) + 'T' + clock + '+08:00');
      const p = props.find((x) => x.proxy === t.proxy && x.direction === t.direction && x.sent <= until);
      if (p) {
        t.thesis = p.why;
        t.invalidation = t.invalidation ?? p.kill;
        t.meta.proposal_basis = p.source + ' ' + new Date(p.sent).toISOString();
      }
    }
  }
  const stamp = new Date(new Date(sentAt).getTime() + 8 * 3600000).toISOString().slice(0, 16).replace('T', ' ') + ' SGT';
  const [held] = await sql`select updated from dash.book_state where model = 'gemini'`;
  const newer = !held?.updated || stamp >= held.updated;
  for (const t of trades) {
    const live = t.status === 'open' || t.status === 'pending';
    // A closed row whose exit was refused is not taken either: the trade stays held until an exit fits, or is dropped
    // at our last mark once the book has not listed it open for three days.
    if (!live && refused.has(t.pid)) continue;
    // The three flags added 9 Dec 2026 are written only when they apply (a JSON null would read as "set" to a key test).
    const meta: Json = { ...t.meta, last_listed: d };
    for (const k of ['filled_basis', 'proxy_unmapped', 'close_basis']) if (meta[k] == null) delete meta[k];
    const row = {
      model: 'gemini', pid: t.pid, title: t.title, status: t.status, asset_class: t.asset_class, direction: t.direction, tclass: t.tclass,
      proxy: t.proxy, opened: t.opened, filled: t.filled, ref: t.ref, entry: t.entry, stop: t.stop, target: t.target, rr: t.rr,
      // A card Gemini prints as closed has no machine-readable exit: result_r is written as null (never 0) and
      // meta.close_basis says why. dash.trades.result_r is not touched on a re-ingest either.
      closed: live ? null : d, exit_reason: t.status === 'closed-view' ? 'view' : null, result_r: null, structure: t.structure,
      thesis: t.thesis, invalidation: t.invalidation,
      meta: sql.json(meta), first_seen: d, last_seen: d,
    };
    if (newer) {
      // A held open date or fill is never replaced, and a held null is filled (a pending card gets its fill from the
      // edition that first prints it OPEN). filled_basis is kept only when this write is what sets the fill. The
      // pending card's printed level is its ref: the entry and r/r it opens with come from that first OPEN print
      // (since 14 Dec 2026 the Marker books at the first-hour close, not at the ref it decided on).
      await sql`insert into dash.trades ${sql(row as Json)} on conflict (model, pid) do update set
          -- A filled trade never goes back to being an order.
          status = case when dash.trades.status = 'open' and excluded.status = 'pending' then 'open' else excluded.status end,
          closed = excluded.closed, exit_reason = excluded.exit_reason,
          opened = coalesce(dash.trades.opened, excluded.opened), filled = coalesce(dash.trades.filled, excluded.filled),
          proxy = coalesce(dash.trades.proxy, excluded.proxy),
          entry = case when dash.trades.status = 'pending' and excluded.status = 'open' then coalesce(excluded.entry, dash.trades.entry)
            else coalesce(dash.trades.entry, excluded.entry) end,
          ref = coalesce(dash.trades.ref, excluded.ref), stop = coalesce(dash.trades.stop, excluded.stop),
          target = coalesce(dash.trades.target, excluded.target), rr = case when dash.trades.status = 'pending' and excluded.status = 'open' then coalesce(excluded.rr, dash.trades.rr)
            else coalesce(dash.trades.rr, excluded.rr) end,
          structure = coalesce(dash.trades.structure, excluded.structure),
          thesis = coalesce(nullif(dash.trades.thesis, ''), excluded.thesis),
          invalidation = coalesce(nullif(dash.trades.invalidation, ''), excluded.invalidation),
          meta = dash.trades.meta || (jsonb_strip_nulls(excluded.meta)
            - (case when nullif(dash.trades.thesis, '') is not null then array['proposal_basis'] else array[]::text[] end)
            - (case when dash.trades.filled is not null then array['filled_basis'] else array[]::text[] end)
            - (case when dash.trades.proxy is not null then array['proxy_unmapped'] else array[]::text[] end)
            -- The printed levels stay the ones the trade was filled on: its exit is settled against them.
            - (case when dash.trades.status = 'open' then array['gemini_entry', 'gemini_stop', 'gemini_target', 'spot_ref'] else array[]::text[] end)),
          last_seen = excluded.last_seen, updated_at = now()
        where dash.trades.status in ('open', 'pending')`;
    } else {
      await sql`insert into dash.trades ${sql(row as Json)} on conflict (model, pid) do nothing`;
    }
  }
  if (!newer) return `gemini book ${stamp}: older than ${held.updated}, ${trades.length} trades added if new${warn}`;
  const dropped = trades.length ? await sql`update dash.trades t set status = 'closed-view', closed = ${d}, exit_reason = 'view',
      -- A57-003: only a mark taken within 2 days before the edition counts; an older one leaves R unknown.
      result_r = (select lm.r from dash.live_marks lm where lm.model = t.model and lm.pid = t.pid
        and lm.as_of >= (${d}::date - 2)::timestamptz and lm.as_of < (${d}::date + 1)::timestamptz),
      meta = t.meta || '{"exit_note": "dropped from the Gemini book; closed at our last mark", "close_basis": "dropped from the Gemini book; our last mark"}'::jsonb
        || jsonb_build_object('close_mark_as_of', (select lm.as_of from dash.live_marks lm where lm.model = t.model and lm.pid = t.pid),
             'close_mark_stale', not exists (select 1 from dash.live_marks lm where lm.model = t.model and lm.pid = t.pid
               and lm.as_of >= (${d}::date - 2)::timestamptz and lm.as_of < (${d}::date + 1)::timestamptz)),
      updated_at = now()
    where t.model = 'gemini' and (t.status = 'open' or (t.status = 'pending' and t.filled is not null))
      and coalesce(t.meta->>'last_listed', t.first_seen::text) < (${d}::date - 3)::text
    returning t.pid` : [];
  // A resting order the book stops listing was never a position: void, with no result.
  const lapsed = trades.length ? await sql`update dash.trades t set status = 'void', closed = ${d},
      meta = t.meta || '{"exit_note": "pending card dropped from the Gemini book; never filled"}'::jsonb, updated_at = now()
    where t.model = 'gemini' and t.status = 'pending' and t.filled is null and coalesce(t.meta->>'last_listed', t.first_seen::text) < (${d}::date - 3)::text
    returning t.pid` : [];
  await sql`insert into dash.book_state (model, updated, scorecard, rules, ingested_at)
    values ('gemini', ${stamp}, ${book.map((s) => cleanText(s.html)).join(' ').slice(0, 700)}, null, now())
    on conflict (model) do update set updated = excluded.updated, scorecard = excluded.scorecard, ingested_at = now()`;
  return `gemini book ${stamp}: ${trades.length} trades${dropped.length ? `, closed as dropped ${dropped.map((r) => r.pid).join(' ')}` : ''}${lapsed.length ? `, pending void as dropped ${lapsed.map((r) => r.pid).join(' ')}` : ''}${warn}`;
}

const ingestBook = (data: Json | string, fileId?: string) => atomically((tx) => writeBook(tx, data, fileId));

async function writeBook(sql: Db, data: Json | string, fileId?: string): Promise<string[]> {
  const text = typeof data === 'string' ? data : String((data as Json).fileContent ?? '');
  const tb = parseTradeBook(text);
  // EDGE-012: the desk day is the Singapore date (a 07:45 SGT ingest is 23:45 UTC the day before).
  const today = new Date(Date.now() + 8 * 3600000).toISOString().slice(0, 10);
  await sql`insert into dash.raw (kind, model, d, source_id, payload)
    values ('trade_book', ${tb.model}, ${today}, ${`${fileId ?? tb.model}|${tb.updated ?? today}`}, ${sql.json({ text, fileId: fileId ?? null })})
    on conflict (kind, source_id) do update set payload = excluded.payload, received_at = now()`;
  // EDGE-014: a snapshot older than the book already stored (a delayed post, a stale Drive read) is kept raw only:
  // it must not overwrite the header or reopen a trade the newer book closed. 'Last updated' is
  // 'YYYY-MM-DD HH:MM SGT', which orders as text.
  const [held] = await sql`select updated from dash.book_state where model = ${tb.model}`;
  if (isOlderBook(tb.updated, held?.updated)) {
    // Its marks and log lines for days the newer book no longer prints are still history: add, never replace.
    for (const m of tb.marks) await sql`insert into dash.trade_marks ${sql(m as unknown as Json)} on conflict (model, pid, d) do nothing`;
    for (const l of tb.log) await sql`insert into dash.trade_log (model, d, ref, text) values (${l.model}, ${l.d}, ${l.ref}, ${l.text}) on conflict do nothing`;
    return [`book ${tb.model} (${tb.updated}): older than the stored ${held.updated}; header, trades and tested left as they are`];
  }
  await sql`insert into dash.book_state (model, updated, scorecard, rules, ingested_at)
    values (${tb.model}, ${tb.updated}, ${tb.scorecard}, ${tb.rules}, now())
    on conflict (model) do update set updated = excluded.updated, scorecard = excluded.scorecard, rules = excluded.rules, ingested_at = now()`;
  for (const t of tb.trades) {
    const row = {
      model: t.model, pid: t.pid, title: t.title, status: t.status, asset_class: t.asset_class, direction: t.direction,
      tclass: t.tclass, proxy: t.proxy, opened: t.opened, filled: t.filled, closed: t.closed, ref: t.ref, entry: t.entry,
      stop: t.stop, target: t.target, rr: t.rr, p: t.p, p0: t.p0, ev: t.ev, result_r: t.result_r, exit_reason: t.exit_reason,
      review: t.review, thesis: t.thesis, invalidation: t.invalidation, structure: t.structure,
    };
    // A compressed block (closed trade older than 7 days) can lose thesis lines: never overwrite text with null.
    // meta.size (the card's size) is null when the META line prints none: a null is not written, so a later
    // compressed block cannot erase a size already held (meta is merged key by key).
    const tmeta: Json = { ...t.meta };
    if (tmeta.size == null) delete tmeta.size;
    await sql`insert into dash.trades ${sql({ ...row, meta: sql.json(tmeta), first_seen: today, last_seen: today } as Json)}
      on conflict (model, pid) do update set title = excluded.title, status = excluded.status,
        asset_class = coalesce(excluded.asset_class, dash.trades.asset_class), direction = coalesce(excluded.direction, dash.trades.direction),
        tclass = coalesce(excluded.tclass, dash.trades.tclass), proxy = coalesce(excluded.proxy, dash.trades.proxy),
        opened = coalesce(excluded.opened, dash.trades.opened), filled = coalesce(excluded.filled, dash.trades.filled),
        closed = coalesce(excluded.closed, dash.trades.closed), ref = coalesce(excluded.ref, dash.trades.ref),
        entry = coalesce(excluded.entry, dash.trades.entry), stop = coalesce(excluded.stop, dash.trades.stop),
        target = coalesce(excluded.target, dash.trades.target), rr = coalesce(excluded.rr, dash.trades.rr),
        p = coalesce(excluded.p, dash.trades.p), p0 = coalesce(excluded.p0, dash.trades.p0), ev = coalesce(excluded.ev, dash.trades.ev),
        result_r = coalesce(excluded.result_r, dash.trades.result_r), exit_reason = coalesce(excluded.exit_reason, dash.trades.exit_reason),
        review = excluded.review, thesis = coalesce(excluded.thesis, dash.trades.thesis),
        invalidation = coalesce(excluded.invalidation, dash.trades.invalidation), structure = coalesce(excluded.structure, dash.trades.structure),
        meta = dash.trades.meta || excluded.meta, last_seen = excluded.last_seen, updated_at = now()`;
  }
  for (const m of tb.marks) {
    await sql`insert into dash.trade_marks ${sql(m as unknown as Json)}
      on conflict (model, pid, d) do update set mark = excluded.mark, chg = excluded.chg, r = excluded.r, note = excluded.note`;
  }
  for (const l of tb.log) {
    await sql`insert into dash.trade_log (model, d, ref, text) values (${l.model}, ${l.d}, ${l.ref}, ${l.text}) on conflict do nothing`;
  }
  const days = [...new Set(tb.tested.map((t) => t.d))];
  // The ledger's list for a day is complete: it replaces whatever was stored for that day.
  for (const d of days) await sql`delete from dash.tested where model = ${tb.model} and d = ${d}`;
  await upsertTested(sql, tb.tested);
  return [`book ${tb.model} (${tb.updated}): ${tb.trades.length} trades, ${tb.marks.length} marks, ${tb.tested.length} tested over ${days.length} days`];
}

Deno.serve(async (req) => {
  try {
    const body = await req.json();
    const [{ value }] = await sql`select value from dash.config where key = 'ingest_token'`;
    if (!body?.token || body.token !== value) return new Response('forbidden', { status: 403 });
    let out: string[] = [];
    // Names and institutions for the personal scrub live only in the database (the repo is public).
    const [pt] = await sql`select value from dash.config where key = 'private_terms'`;
    setPrivateTerms(pt?.value);
    if (body.kind === 'config') {
      const rows = await sql`select key, value from dash.config where key in ('feeds', 'backfill_since')`;
      const cfg = Object.fromEntries(rows.map((r) => [r.key, r.value]));
      return new Response(JSON.stringify({ ok: true, feeds: cfg.feeds ?? [], backfill_since: cfg.backfill_since ?? null }), { headers: { 'Content-Type': 'application/json' } });
    }
    if (body.kind === 'purge_test') {
      // One-off removal of the rows created while testing the pipeline on 5 Oct (owner-approved).
      await sql`delete from dash.trades where pid = 'P99'`;
      await sql`delete from dash.trade_marks where pid = 'P99'`;
      await sql`delete from dash.live_marks where pid = 'P99'`;
      await sql`delete from dash.tested where idea = 'long test idea'`;
      await sql`delete from dash.idea_outcomes where idea = 'long test idea'`;
      await sql`delete from dash.raw where source_id = 'test|TEST'`;
      out = ['test rows purged'];
    } else if (body.kind === 'refilter') {
      // Re-applies the current privacy terms to every stored feed row (the Email Digest is never kept raw).
      const rows = await sql`select gmail_id, family, intro, sections from dash.feeds`;
      for (const r of rows) {
        const f = privacyFilter(r.family as Family, r.sections as FeedSection[], r.intro ?? '');
        await sql`update dash.feeds set intro = ${f.intro}, sections = ${sql.json(f.sections as unknown as Json)}, parsed_at = now() where gmail_id = ${r.gmail_id}`;
      }
      out = [`refiltered ${rows.length} feed rows`];
    } else if (body.kind === 'gmail_thread') out = await ingestThread(body.data);
    else if (body.kind === 'trade_book') out = await ingestBook(body.data, body.fileId);
    else if (body.kind === 'brief_state') {
      // {model, text} directly, or {raw_id} for a doc that dash.put_brief_state() stored in dash.raw.
      const row = body.raw_id ? (await sql`select model, payload from dash.raw where id = ${body.raw_id} and kind = 'brief_state'`)[0] : null;
      const model = row?.model ?? body.model;
      const text = row?.payload?.text ?? body.text;
      if (!['fable', 'opus'].includes(model) || typeof text !== 'string') return new Response('bad brief_state', { status: 400 });
      out = await ingestBriefState(model, text);
    }
    else if (body.kind === 'drivers') {
      // One snapshot of the FX drivers engine (see migrations/015_drivers.sql for the shape); replaces the same as_of.
      const [{ put }] = await sql`select dash.put_drivers(${sql.json(body.data as Json)}) as put`;
      out = [`drivers ${put.as_of}: ${put.pairs} pairs, ${put.drivers} driver rows, ${put.parts} parts, ${put.items} items`];
    }
    else if (body.kind === 'reparse') {
      const rows = await sql`select kind, model, payload from dash.raw order by kind desc, received_at`;
      for (const r of rows) {
        if (r.kind === 'gmail_thread') out.push(...await ingestThread(r.payload));
        else if (r.kind === 'trade_book') out.push(...await ingestBook(r.payload.text, r.payload.fileId ?? undefined));
        else if (r.kind === 'brief_state') out.push(...await ingestBriefState(r.model, r.payload.text));
      }
    } else return new Response('unknown kind', { status: 400 });
    return new Response(JSON.stringify({ ok: true, out }), { headers: { 'Content-Type': 'application/json' } });
  } catch (e) {
    return new Response(JSON.stringify({ ok: false, error: String(e) }), { status: 500, headers: { 'Content-Type': 'application/json' } });
  }
});
