-- 048: a pending card carries the previous session's close of its proxy (owner's ask 21 Dec 2026), so the Trades
-- tab can show it beside the entry and say how far the order rests from it. Read from dash.bars, whose daily rows
-- are complete sessions only (dash-mark never writes Yahoo's running bar) stamped at the session close, so ts::date
-- is the session date. A two-leg proxy (A/B, A-B) has no bar of its own and gets null. Everything else unchanged.
create or replace function dash.trades_payload(p_model text)
returns jsonb language sql stable security definer set search_path = dash, public as $$
  select jsonb_build_object(
    'trades', (select coalesce(jsonb_agg(to_jsonb(t) || jsonb_build_object(
                  'marks', (select coalesce(jsonb_agg(to_jsonb(m) - 'model' - 'pid' order by m.d), '[]') from dash.trade_marks m where m.model = t.model and m.pid = t.pid),
                  'log', (select coalesce(jsonb_agg(jsonb_build_object('d', l.d, 'text', l.text) order by l.d), '[]') from dash.trade_log l where l.model = t.model and l.ref = t.pid),
                  'live', (select to_jsonb(lm) - 'model' - 'pid' from dash.live_marks lm where lm.model = t.model and lm.pid = t.pid),
                  'prev_close', case when t.status = 'pending' and t.proxy is not null then
                    (select jsonb_build_object('c', b.c, 'd', (b.ts at time zone 'UTC')::date) from dash.bars b
                      where b.symbol = trim(t.proxy) and b.interval = '1d' and b.ts <= now() order by b.ts desc limit 1) end)
                order by t.pid desc), '[]') from dash.trades t where t.model = p_model),
    'tested', (select coalesce(jsonb_agg(to_jsonb(x) || jsonb_build_object(
                  'outcome', (select to_jsonb(o) - 'model' - 'd' - 'idea' from dash.idea_outcomes o where o.model = x.model and o.d = x.d and o.idea = x.idea))
                order by x.d desc, x.seq), '[]') from dash.tested x where x.model = p_model),
    'book', (select to_jsonb(b) from dash.book_state b where b.model = p_model));
$$;
