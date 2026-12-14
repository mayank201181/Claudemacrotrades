-- 042 scorer items (14 Dec 2026, STATUS Open items 11: the data problems the weekly review's dry runs found on 10 Nov,
-- and the same problems as the reviews of 5 and 12 Dec printed them). One transaction, safe to paste twice. Code fixes
-- that need no SQL are in the same pull request (dash-mark: bad ticks cut, thin FX daily closes, one daily row per
-- session in dash.bars; dash-ingest: ledger arrow and note lines). Row repairs that name book records (two tested
-- rows, two unresolved questions) are NOT in this public file: they are in the owner's paste only (project files
-- scorer_items/), as AGENTS.md requires. This file:
--   A  dash.review_inputs: the macro sleeve (tclass macro) is its own book in trades_linear, keyed '<model>_sleeve'.
--      Guard: the live body (the 036 body, stored with CRLF line ends) or this file's own, else stop.
--   D  dash.trades.first_seen: cards first seen before 27 Nov whose stored date is the UTC date, one day before their
--      SGT opened date (dash-ingest has used the SGT date since 27 Nov, A14), are moved to the opened date.
--   E  dash.bars: four hourly lows that were single bad prints (HYG 7 Oct and 4 Nov, ^VIX 23 Nov 14:00 and 15:00 UTC)
--      are cut to the bar's body, as dash-mark now does on every fetch.
--   F  dash-trend replay of the one weekday with no run, Wed 4 Nov 2026 (9 Nov is a Monday: the job runs Tue to Sat,
--      so no run is expected). Queued through pg_net after commit.
-- Tests: scripts/scorer_items/test_042.sh (local Postgres 16, applies this file twice and a guard case).
begin;

-- A ---------------------------------------------------------------------------------------------------------------
-- dash.review_inputs: before = 036 body (md5 of the text without CR b80445f8318237a20de8e175bcd975b5), after = this file
do $chk$ begin if (select md5(replace(prosrc, E'\r', '')) from pg_proc where oid = 'dash.review_inputs'::regproc)
  not in ('b80445f8318237a20de8e175bcd975b5', 'a95c9a36aebfd7d5fb4a76715d161a3d') then raise exception 'dash.review_inputs is neither the 036 body nor the 042 body; stop'; end if; end $chk$;
create or replace function dash.review_inputs(p_days int default 7) returns jsonb
language plpgsql security definer set search_path = dash, public as $fn$
declare shadow_f jsonb; shadow_o jsonb;
begin
  begin shadow_f := shadow.summary('fable', 14); exception when others then shadow_f := jsonb_build_object('error', sqlerrm); end;
  begin shadow_o := shadow.summary('opus', 14); exception when others then shadow_o := jsonb_build_object('error', sqlerrm); end;
  return jsonb_build_object(
    'as_of', now(),
    'trade_books', (select jsonb_object_agg(model, jsonb_build_object('updated', updated, 'scorecard', scorecard)) from dash.book_state),
    -- linear trades only (every card that is not tclass convexity); R from the latest live mark, else the book's.
    -- 042: the macro sleeve (tclass macro, Mnn cards, stored under model fable) is its own book, keyed '<model>_sleeve',
    -- as the digest's scorecard keeps it apart (weekly reviews of 5 and 12 Dec: sleeve cards counted in the Fable book).
    -- 036: wins and losses on the scorecard's band (a close inside +/-0.1R is flat); missed, void and vetoed apart;
    -- indeterminate = closed cards tagged "indeterminate (same bar)" (R71: R booked at the stop, out of the p calibration only)
    'trades_linear', (select coalesce(jsonb_object_agg(book, x), '{}') from (
        select case when t.tclass = 'macro' then t.model || '_sleeve' else t.model end book, jsonb_build_object(
          'closed', count(*) filter (where t.status like 'closed%'),
          'wins', count(*) filter (where t.status like 'closed%' and t.result_r >= 0.1),
          'losses', count(*) filter (where t.status like 'closed%' and t.result_r <= -0.1),
          'flat', count(*) filter (where t.status like 'closed%' and t.result_r > -0.1 and t.result_r < 0.1),
          'closed_no_r', count(*) filter (where t.status like 'closed%' and t.result_r is null),
          'targets', count(*) filter (where t.status = 'closed-target'),
          'indeterminate', count(*) filter (where t.status like 'closed%' and dash.card_same_bar(t.status, t.exit_reason, t.review, t.title, t.meta)),
          'cum_r', round(coalesce(sum(t.result_r) filter (where t.status like 'closed%'), 0), 2),
          'open', count(*) filter (where t.status = 'open'), 'pending', count(*) filter (where t.status = 'pending'),
          'open_r', case when count(*) filter (where t.status = 'open' and effective.r is null) = 0
            then round(coalesce(sum(effective.r) filter (where t.status = 'open'), 0), 2) end,
          'open_r_missing', count(*) filter (where t.status = 'open' and effective.r is null),
          'missed', count(*) filter (where t.status ~ '^missed'),
          'void', count(*) filter (where t.status ~ '^void'),
          'vetoed', count(*) filter (where t.status ~ '^vetoed')) x
        from dash.trades t left join dash.live_marks l using (model, pid)
        cross join lateral (select coalesce(l.r, (select k.r from dash.trade_marks k where k.model = t.model and k.pid = t.pid
                                                       order by k.d desc limit 1)) r) effective
        where t.tclass is distinct from 'convexity' group by 1) y),
    -- convexity cards: 1R = the premium, never summed with linear R. says / paid / price are summed over the
    -- settled cards other than reader closes ("scored"); the averages are what the book's line 4 prints.
    -- paid = the settlement share dash-mark recorded, else 1/0 for a binary closed on a touch or at expiry,
    -- else (result + 1) x p0fill.
    'trades_convexity', (select coalesce(jsonb_object_agg(model, x), '{}') from (
        select c.model, jsonb_build_object(
          'cards', count(*), 'open', count(*) filter (where c.status = 'open'), 'pending', count(*) filter (where c.status = 'pending'),
          'settled', count(*) filter (where c.settled),
          'cum_r', round(coalesce(sum(c.result_r) filter (where c.settled), 0), 2),
          'open_r', case when count(*) filter (where c.status = 'open' and c.r is null) = 0
            then round(coalesce(sum(c.r) filter (where c.status = 'open'), 0), 2) end,
          'open_r_missing', count(*) filter (where c.status = 'open' and c.r is null),
          'scored', count(*) filter (where c.scored),
          'says_sum', round(sum(c.p / 100) filter (where c.scored), 3), 'says', round(avg(c.p / 100) filter (where c.scored), 3),
          'paid_sum', round(sum(c.paid) filter (where c.scored), 3), 'paid', round(avg(c.paid) filter (where c.scored), 3),
          'price_sum', round(sum(c.p0fill) filter (where c.scored), 3), 'price', round(avg(c.p0fill) filter (where c.scored), 3),
          'at_gate', count(*) filter (where c.settled and c.meta->>'pgate' = 'yes')) x
        from (
          select t.model, t.status, t.result_r, t.p, t.meta, l.r, f.p0fill,
                 t.status like 'closed%' settled, t.status like 'closed%' and t.status <> 'closed-reader' scored,
                 coalesce((to_jsonb(l)->>'paid')::numeric,
                          case when t.result_r is null then null
                               when coalesce(t.meta->>'struct', '') !~ '^(cs|ps)$' and t.status in ('closed-touch', 'closed-expiry')
                                 then (t.result_r > 0)::int
                               when f.p0fill is not null then least(1, greatest(0, (t.result_r + 1) * f.p0fill)) end) paid
          from dash.trades t left join dash.live_marks l using (model, pid)
          cross join lateral (select coalesce(case when regexp_replace(coalesce(t.meta->>'p0fill', ''), '[^0-9.]', '', 'g') ~ '^\d+(\.\d+)?$'
                                                   then regexp_replace(t.meta->>'p0fill', '[^0-9.]', '', 'g')::numeric / 100 end,
                                              t.p0 / 100) p0fill) f
          where t.tclass = 'convexity') c
        group by c.model) y),
    'trades_closed_recently', (select coalesce(jsonb_agg(jsonb_build_object('model', model, 'pid', pid, 'title', title, 'status', status,
          'tclass', tclass, 'result_r', result_r, 'exit', exit_reason, 'p', p, 'rr', rr, 'ev', ev, 'closed', closed,
          'indeterminate', dash.card_same_bar(status, exit_reason, review, title, meta)) order by model, pid), '[]')
        from dash.trades where status like 'closed%'
          and case when pg_input_is_valid(substring(closed from '^\d{4}-\d{2}-\d{2}'), 'date')
                   then substring(closed from '^\d{4}-\d{2}-\d{2}')::date end
              between (now() at time zone 'Asia/Singapore')::date - p_days + 1   -- A16 SQL-001: 7 dates, not 8
                  and (now() at time zone 'Asia/Singapore')::date),
    'trades_open', (select coalesce(jsonb_agg(jsonb_build_object('model', t.model, 'pid', t.pid, 'title', t.title, 'tclass', t.tclass,
          'p', t.p, 'rr', t.rr, 'ev', t.ev, 'live_r', l.r, 'daily_r', l.daily_r) order by t.model, t.pid), '[]')
        from dash.trades t left join dash.live_marks l using (model, pid) where t.status in ('open', 'pending')),
    'gate_audit', (select coalesce(jsonb_agg(jsonb_build_object('model', model, 'fail', fail, 'ev_bucket', ev_bucket, 'n', n,
          'graded5', graded5, 'avg_ret5_atr', avg5, 'hit5', hit5, 'avg_last_atr', avg_last) order by model, fail, ev_bucket), '[]') from (
        select t.model, coalesce(t.fail_code, t.verdict) fail,
          case when t.ev is null then 'n/a' when t.ev >= 0.15 then 'EV>=0.15' when t.ev >= 0 then 'EV 0-0.15' else 'EV<0' end ev_bucket,
          count(*) n, count(o.ret5) graded5, round(avg(o.ret5), 2) avg5, round(avg((o.ret5 > 0)::int), 2) hit5, round(avg(o.ret_last), 2) avg_last
        from dash.tested t left join dash.idea_outcomes o using (model, d, idea)
        where t.verdict = 'not carded'
        group by 1, 2, 3) g),
    'shadow', jsonb_build_object('fable', shadow_f, 'opus', shadow_o),
    'questions', (select coalesce(jsonb_agg(jsonb_build_object('model', model, 'resolved', n, 'hit', hit, 'miss', miss, 'flat', flat,
          'always_no_hit', always_no, 'lead2_scored', l2n, 'lead2_hit', l2h, 'lead2_miss', l2m, 'late_arrow_share', late_share,
          'against_market', am, 'against_market_hit', amh)), '[]') from (
        select model, count(*) n, count(*) filter (where verdict = 'HIT') hit, count(*) filter (where verdict = 'MISS') miss,
          count(*) filter (where verdict = 'FLAT') flat, count(*) filter (where outcome = 'NO') always_no,
          count(verdict_lead2) l2n, count(*) filter (where verdict_lead2 = 'HIT') l2h, count(*) filter (where verdict_lead2 = 'MISS') l2m,
          round(sum(arrows_late)::numeric / nullif(sum(arrows_all), 0), 2) late_share,
          count(*) filter (where against_market) am, count(*) filter (where against_market and verdict = 'HIT') amh
        from dash.v_q_scores group by model) q),
    'evidence', (select coalesce(jsonb_agg(jsonb_build_object('type', type, 'access', access, 'n', n, 'correct', c, 'n_early', ne, 'correct_early', ce)), '[]') from (
        select coalesce(type, '?') type, coalesce(access, '?') access, count(*) n, count(*) filter (where correct) c,
          count(*) filter (where not late) ne, count(*) filter (where correct and not late) ce
        from dash.v_q_evidence group by 1, 2 having count(*) >= 3) e),
    'questions_open', (select coalesce(jsonb_agg(jsonb_build_object('model', model, 'qid', qid, 'question', question, 'resolves', resolves,
          'net', net_total, 'implied', last_implied) order by model, qid), '[]') from dash.v_questions where status in ('open', 'awaiting')),
    'voices_scope', 'all entries, backfilled ones included: retro per voice counts its backfilled market calls, retro in the headline every backfilled mention',
    'voices_headline', dash.voice_coverage(false),
    -- market calls ranked as on the Voices tab (n10 = graded at 2 weeks, clusters10 = independent market-weeks);
    -- f_n10 / f_hit10 are conviction-1 forecasts, reported apart and never ranked; voices with 3+ graded either way
    'voices', (select coalesce(jsonb_agg(v order by (v->>'clusters10')::int desc, (v->>'n10')::int desc, v->>'voice'), '[]')
        from jsonb_array_elements(dash.voice_leaders(false)) v where (v->>'n10')::int >= 3 or (v->>'f_n10')::int >= 3),
    -- one-sided crowd episodes of the last 30 days (all entries); extreme marks the ones with top-decile participation
    'crowd_extremes', dash.crowd_events('all', current_date - 30),
    'rules', (select coalesce(jsonb_agg(to_jsonb(r) order by dash.rid_num(r.rid) nulls last, r.rid), '[]') from dash.rules r),
    'alias_candidates', (select coalesce(jsonb_agg(to_jsonb(a)), '[]') from dash.voice_alias_candidates() a),
    'previous_lessons', (select coalesce(jsonb_agg(jsonb_build_object('wk', wk, 'title', title, 'body', body) order by wk desc), '[]')
        from (select * from dash.lessons order by wk desc limit 2) l));
end $fn$;

-- D ---------------------------------------------------------------------------------------------------------------
update dash.trades set first_seen = substring(opened from '^\d{4}-\d{2}-\d{2}')::date
  where first_seen < '2026-11-27' and pg_input_is_valid(substring(opened from '^\d{4}-\d{2}-\d{2}'), 'date')
    and substring(opened from '^\d{4}-\d{2}-\d{2}')::date = first_seen + 1;

-- E ---------------------------------------------------------------------------------------------------------------
update dash.bars set l = least(o, c)
  where interval = '60m' and l < least(o, c) and (symbol, ts) in (('HYG', '2026-10-07 17:30:00+00'), ('HYG', '2026-11-04 20:30:00+00'),
    ('^VIX', '2026-11-23 14:00:00+00'), ('^VIX', '2026-11-23 15:00:00+00'));

-- F ---------------------------------------------------------------------------------------------------------------
-- only when 4 Nov still has no run (a second paste after the replay has landed queues nothing)
select net.http_post(
    url := 'https://diiwqbxyhtgvozhncoef.supabase.co/functions/v1/dash-trend',
    body := jsonb_build_object('token', (select value #>> '{}' from dash.config where key = 'ingest_token'), 'run_utc', '2026-11-04T00:30:00Z'),
    timeout_milliseconds := 400000) queued_4nov_replay
  where not exists (select 1 from dash.trend_run where run_date = '2026-11-04');

-- read-back (expected): md5_ok t | sleeve_key t | first_seen_utc 0 | bad_lows 0
select md5(replace(prosrc, E'\r', '')) = 'a95c9a36aebfd7d5fb4a76715d161a3d' md5_ok,
       (dash.review_inputs(7)->'trades_linear') ? 'fable_sleeve' or not exists (select 1 from dash.trades where tclass = 'macro') sleeve_key,
       (select count(*) from dash.trades where first_seen < '2026-11-27' and pg_input_is_valid(substring(opened from '^\d{4}-\d{2}-\d{2}'), 'date')
          and substring(opened from '^\d{4}-\d{2}-\d{2}')::date = first_seen + 1) first_seen_utc,
       (select count(*) from dash.bars where interval = '60m' and l < least(o, c) and (symbol, ts) in (('HYG', '2026-10-07 17:30:00+00'),
          ('HYG', '2026-11-04 20:30:00+00'), ('^VIX', '2026-11-23 14:00:00+00'), ('^VIX', '2026-11-23 15:00:00+00'))) bad_lows
from pg_proc where oid = 'dash.review_inputs'::regproc;
commit;
