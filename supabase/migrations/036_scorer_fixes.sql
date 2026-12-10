-- 036 scorer fixes (9 Dec 2026 whole-desk review, Open items 0c "scorer faults of 10 Nov"; the recorded list is
-- STATUS.md Open items 11, "Data problems the weekly review's dry runs found (10 Nov)"). One transaction, safe to
-- paste twice: the guard accepts the 020 body (live md5 read 9 Dec 2026) or this file's own, and stops on anything else.
-- No table, row or schedule changes: it replaces one function and adds one (execute on the new one is revoked from
-- public, anon and authenticated, like the other dash scoring functions).
--   S1 review_inputs (recorded 10 Nov: "review_inputs counting a void card as missed"): trades_linear.missed matched
--      'missed|void|vetoed'. Now missed, void and vetoed are three counts.
--   S2 review_inputs: wins were result_r > 0 and losses result_r < 0, while the scorecard and the standing cuts count a
--      win at +0.1R or better and a close inside +/-0.1R as flat (docs/weekly_review.md), so the review read two win
--      counts for one book. Now wins >= +0.1R, losses <= -0.1R, plus flat, closed_no_r and targets.
--   S3 same bar (owner 9 Dec 2026, R71): a card closed on a bar that carried both target and stop books R at the stop
--      and is tagged "indeterminate (same bar)". New dash.card_same_bar() reads the tag; review_inputs counts such
--      cards (trades_linear.indeterminate) and flags them in trades_closed_recently. Their R stays in cum_r, wins and
--      losses; only the p calibration (scripts/weekly_review/cuts.sql) leaves them out.
-- Tests: scripts/weekly_review/tests/run_tests.sh (local Postgres 16, synthetic cards).
begin;

-- The tag of R71 item 1, wherever the book's META line or the card puts it: status, exit, review, title, or the
-- exit_note / outcome / result keys. Only a closed card can carry it.
create or replace function dash.card_same_bar(p_status text, p_exit text, p_review text, p_title text, p_meta jsonb)
returns boolean language sql immutable set search_path = dash, public as $fn$
  select coalesce(p_status like 'closed%', false)
     and concat_ws(' ', p_status, p_exit, p_review, p_title, p_meta->>'exit', p_meta->>'exit_note', p_meta->>'outcome', p_meta->>'result') ~* 'indeterminate'
$fn$;
revoke all on function dash.card_same_bar(text, text, text, text, jsonb) from public, anon, authenticated;

-- dash.review_inputs: before md5 2aedb33cad6c9fa58f679eee478394df (020), after b80445f8318237a20de8e175bcd975b5
do $chk$ begin if (select md5(prosrc) from pg_proc where oid = 'dash.review_inputs'::regproc)
  not in ('2aedb33cad6c9fa58f679eee478394df', 'b80445f8318237a20de8e175bcd975b5') then raise exception 'dash.review_inputs is neither the 020 body nor the 036 body; stop'; end if; end $chk$;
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
    -- 036: wins and losses on the scorecard's band (a close inside +/-0.1R is flat); missed, void and vetoed apart;
    -- indeterminate = closed cards tagged "indeterminate (same bar)" (R71: R booked at the stop, out of the p calibration only)
    'trades_linear', (select coalesce(jsonb_object_agg(model, x), '{}') from (
        select t.model, jsonb_build_object(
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
        where t.tclass is distinct from 'convexity' group by t.model) y),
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

-- read-back: md5_ok t; linear_keys includes flat, indeterminate, vetoed, void (empty on a database with no cards);
-- same_bar_fn true,false
select md5(prosrc) = 'b80445f8318237a20de8e175bcd975b5' md5_ok,
       (select string_agg(k, ',' order by k) from (select distinct jsonb_object_keys(v) k from jsonb_each(dash.review_inputs(7)->'trades_linear') e(m, v)) q) linear_keys,
       dash.card_same_bar('closed-stop', 'stop; indeterminate (same bar)', null, null, '{}') || ',' ||
       dash.card_same_bar('open', 'indeterminate (same bar)', null, null, '{}') same_bar_fn
from pg_proc where oid = 'dash.review_inputs'::regproc;
commit;
