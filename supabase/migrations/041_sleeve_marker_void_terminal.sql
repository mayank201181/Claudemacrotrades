-- A first-hour-close VOID by the hourly marker is terminal (13 Dec 2026, owner's yes to market entries at the
-- first-hour close; Codex P1 on PR #411).
--
-- dash-mark now also fills pending sleeve MARKET cards at the close of the proxy's first complete hourly bar, and
-- writes status 'void' (with filled, entry and meta.filled_by = 'dash-mark') when that close used more than half the
-- stop distance against the card. Under 033 a later weekly file that sends the card WITH a fill, or as open (a
-- Sunday run that judged it on the daily close), would reopen it. From here, a row the marker voided keeps its
-- status, proxy, closed, result_r and exit_reason whatever the file sends; filled and entry were already kept.
-- Every other line is 033's. Idempotent: create or replace, same grants.
create or replace function public.dash_sleeve_upsert(p_token text, p_cards jsonb) returns jsonb
language plpgsql volatile security definer set search_path = dash, public as $$
declare c jsonb; n int := 0; m int := 0; v_held boolean; v_keep boolean; v_void boolean; v_kept text[] := '{}';
begin
  if coalesce(length(p_token), 0) < 16 or p_token is distinct from (select value #>> '{}' from dash.config where key = 'ingest_token')
  then raise exception 'not authorised'; end if;
  if jsonb_typeof(p_cards) is distinct from 'array' then raise exception 'cards must be an array'; end if;
  for c in select * from jsonb_array_elements(p_cards) loop
    if coalesce(c->>'pid', '') !~ '^M\d{2,3}$' then continue; end if;
    -- The row is locked here, so an hourly fill is either seen in full or waits for this card to be written
    -- (the marker writes only a row that is still pending and unfilled).
    v_held := false; v_void := false;
    select coalesce(t0.meta->>'filled_by' = 'dash-mark', false) and t0.filled is not null, t0.status = 'void'
      into v_held, v_void
      from dash.trades t0 where t0.model = 'fable' and t0.pid = c->>'pid' and t0.tclass = 'macro' for update;
    v_held := coalesce(v_held, false);
    v_void := v_held and coalesce(v_void, false);
    v_keep := v_held and (v_void or (nullif(c->>'filled', '') is null and (c->>'status') is distinct from 'open'));
    insert into dash.trades as t (model, pid, title, status, asset_class, direction, tclass, proxy, opened, filled, closed,
        ref, entry, stop, target, rr, p, p0, ev, result_r, exit_reason, review, thesis, invalidation, meta, first_seen, last_seen)
    values ('fable', c->>'pid', left(c->>'title', 200), c->>'status', c->>'asset_class', (c->>'direction')::smallint, 'macro',
        c->>'proxy', c->>'opened', c->>'filled', c->>'closed',
        (c->>'ref')::numeric, (c->>'entry')::numeric, (c->>'stop')::numeric, (c->>'target')::numeric, (c->>'rr')::numeric,
        (c->>'p')::numeric, (c->>'p0')::numeric, (c->>'ev')::numeric, (c->>'result_r')::numeric, c->>'exit_reason',
        nullif(c->>'review', ''), nullif(c->>'thesis', ''), nullif(c->>'invalidation', ''),
        coalesce(c->'meta', '{}'::jsonb) - 'filled_by' - 'fill_basis', current_date, current_date)
    on conflict (model, pid) do update set
        title = excluded.title,
        status = case when v_keep then t.status else excluded.status end,
        asset_class = coalesce(excluded.asset_class, t.asset_class),
        direction = coalesce(excluded.direction, t.direction),
        proxy = case when v_keep then t.proxy else excluded.proxy end,
        opened = coalesce(excluded.opened, t.opened),
        filled = case when v_held then t.filled else coalesce(excluded.filled, t.filled) end,
        closed = case when v_keep then t.closed else excluded.closed end,
        ref = coalesce(excluded.ref, t.ref),
        entry = case when v_held then t.entry else coalesce(excluded.entry, t.entry) end,
        stop = coalesce(excluded.stop, t.stop),
        target = coalesce(excluded.target, t.target), rr = coalesce(excluded.rr, t.rr), p = coalesce(excluded.p, t.p),
        p0 = coalesce(excluded.p0, t.p0), ev = coalesce(excluded.ev, t.ev),
        result_r = case when v_keep then t.result_r else excluded.result_r end,
        exit_reason = case when v_keep then t.exit_reason else excluded.exit_reason end,
        review = coalesce(excluded.review, t.review),
        thesis = coalesce(excluded.thesis, t.thesis), invalidation = coalesce(excluded.invalidation, t.invalidation),
        meta = t.meta || jsonb_strip_nulls(excluded.meta), last_seen = current_date, updated_at = now()
      where t.tclass = 'macro';
    n := n + 1;
    if v_keep then v_kept := v_kept || (c->>'pid'); end if;
    -- The sleeve's own weekly mark (daily close), for a card the hourly marker cannot price.
    if c->>'mark_d' ~ '^\d{4}-\d{2}-\d{2}$' and (c->>'mark_r') is not null
       and exists (select 1 from dash.trades where model = 'fable' and pid = c->>'pid' and tclass = 'macro') then
      delete from dash.trade_marks where model = 'fable' and pid = c->>'pid' and d = (c->>'mark_d')::date;
      insert into dash.trade_marks (model, pid, d, r, note) values ('fable', c->>'pid', (c->>'mark_d')::date, (c->>'mark_r')::numeric, 'sleeve weekly mark (daily close)');
      m := m + 1;
    end if;
  end loop;
  return jsonb_build_object('cards', n, 'marks', m, 'marker_fills_kept', to_jsonb(v_kept));
end $$;

revoke all on function public.dash_sleeve_upsert(text, jsonb) from public;
grant execute on function public.dash_sleeve_upsert(text, jsonb) to anon, authenticated;

-- Check: one row, sleeve_fn 1, marker_guard true.
select count(*) as sleeve_fn, bool_and(prosrc like '%marker_fills_kept%') as marker_guard from pg_proc where proname = 'dash_sleeve_upsert';
