-- The weekly sleeve file must not undo a limit fill the hourly marker made (9 Dec 2026 desk review, "hourly fill
-- of pending sleeve limits").
--
-- dash-mark now fills a pending macro-sleeve card whose limit traded on an hourly bar: it sets status 'open',
-- filled = that bar ("YYYY-MM-DD HH:MM SGT"), entry = the limit, and meta.filled_by = 'dash-mark' (with
-- meta.fill_basis). dash_sleeve_upsert as written in 028 would undo that the next time Sleeve.gs sends a file:
--   1. `status = excluded.status`: a file that still prints the card "pending limit" (written before the touch,
--      or by a Sunday run that judges fills on daily closes only) puts the row back to pending. The marker never
--      fills it again (filled is set), so it would sit pending, filled and unmarked.
--   2. `filled = coalesce(excluded.filled, t.filled)`: a file that prints its own fill (a date, from the daily
--      close) replaces the marker's bar time.
--   3. `proxy = excluded.proxy`, `closed`, `result_r`, `exit_reason`: a file that closes the card as never filled
--      ("expired unfilled": closed, no fill, no R) would close a position that was in fact opened, and drop the
--      proxy the marker needs.
-- So, for a row the marker filled (meta.filled_by = 'dash-mark'), and only for such a row:
--   - filled and entry are never replaced;
--   - a card the file sends WITHOUT a fill and not as open (pending, void, closed unfilled) keeps the row's
--     status, proxy, closed, result_r and exit_reason; everything else on the card still updates;
--   - a card the file sends WITH a fill, or as open, is taken as before (a later stop, target, view or time
--     close by the Sunday task therefore still closes it).
-- The file can no longer send the two marker keys (filled_by, fill_basis) in its meta. The return value gains
-- `marker_fills_kept`, the pids whose status was kept. Every other line is 028's; rows the marker did not fill
-- behave exactly as before. Idempotent: create or replace, and the same grants.
create or replace function public.dash_sleeve_upsert(p_token text, p_cards jsonb) returns jsonb
language plpgsql volatile security definer set search_path = dash, public as $$
declare c jsonb; n int := 0; m int := 0; v_held boolean; v_keep boolean; v_kept text[] := '{}';
begin
  if coalesce(length(p_token), 0) < 16 or p_token is distinct from (select value #>> '{}' from dash.config where key = 'ingest_token')
  then raise exception 'not authorised'; end if;
  if jsonb_typeof(p_cards) is distinct from 'array' then raise exception 'cards must be an array'; end if;
  for c in select * from jsonb_array_elements(p_cards) loop
    if coalesce(c->>'pid', '') !~ '^M\d{2,3}$' then continue; end if;
    -- The row is locked here, so an hourly fill is either seen in full or waits for this card to be written
    -- (the marker writes only a row that is still pending and unfilled).
    v_held := false;
    select coalesce(t0.meta->>'filled_by' = 'dash-mark', false) and t0.filled is not null into v_held
      from dash.trades t0 where t0.model = 'fable' and t0.pid = c->>'pid' and t0.tclass = 'macro' for update;
    v_held := coalesce(v_held, false);
    v_keep := v_held and nullif(c->>'filled', '') is null and (c->>'status') is distinct from 'open';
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
