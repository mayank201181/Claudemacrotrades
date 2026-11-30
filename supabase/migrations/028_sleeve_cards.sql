-- Durable (three-month MACRO sleeve) cards in the Trades tab (1 Dec 2026, owner's ask).
-- The Sunday sleeve task writes `macro_sleeve_current` to Drive; scripts/apps_script/Sleeve.gs parses each card and
-- sends it here with the ingest token. Cards land in dash.trades as model 'fable', pid Mnn, tclass 'macro', so the Trades
-- tab, the share link (dash.trades_payload) and the hourly marker (open cards with a Yahoo proxy) all see them.
-- The site keeps class macro out of the daily book's totals. The sleeve file is the only writer of these rows:
-- an upsert never touches a row of another class, and never deletes (a closed card drops out of the file after 4 weeks).
create or replace function public.dash_sleeve_upsert(p_token text, p_cards jsonb) returns jsonb
language plpgsql volatile security definer set search_path = dash, public as $$
declare c jsonb; n int := 0; m int := 0;
begin
  if coalesce(length(p_token), 0) < 16 or p_token is distinct from (select value #>> '{}' from dash.config where key = 'ingest_token')
  then raise exception 'not authorised'; end if;
  if jsonb_typeof(p_cards) is distinct from 'array' then raise exception 'cards must be an array'; end if;
  for c in select * from jsonb_array_elements(p_cards) loop
    if coalesce(c->>'pid', '') !~ '^M\d{2,3}$' then continue; end if;
    insert into dash.trades as t (model, pid, title, status, asset_class, direction, tclass, proxy, opened, filled, closed,
        ref, entry, stop, target, rr, p, p0, ev, result_r, exit_reason, review, thesis, invalidation, meta, first_seen, last_seen)
    values ('fable', c->>'pid', left(c->>'title', 200), c->>'status', c->>'asset_class', (c->>'direction')::smallint, 'macro',
        c->>'proxy', c->>'opened', c->>'filled', c->>'closed',
        (c->>'ref')::numeric, (c->>'entry')::numeric, (c->>'stop')::numeric, (c->>'target')::numeric, (c->>'rr')::numeric,
        (c->>'p')::numeric, (c->>'p0')::numeric, (c->>'ev')::numeric, (c->>'result_r')::numeric, c->>'exit_reason',
        nullif(c->>'review', ''), nullif(c->>'thesis', ''), nullif(c->>'invalidation', ''),
        coalesce(c->'meta', '{}'::jsonb), current_date, current_date)
    on conflict (model, pid) do update set
        title = excluded.title, status = excluded.status, asset_class = coalesce(excluded.asset_class, t.asset_class),
        direction = coalesce(excluded.direction, t.direction), proxy = excluded.proxy,
        opened = coalesce(excluded.opened, t.opened), filled = coalesce(excluded.filled, t.filled), closed = excluded.closed,
        ref = coalesce(excluded.ref, t.ref), entry = coalesce(excluded.entry, t.entry), stop = coalesce(excluded.stop, t.stop),
        target = coalesce(excluded.target, t.target), rr = coalesce(excluded.rr, t.rr), p = coalesce(excluded.p, t.p),
        p0 = coalesce(excluded.p0, t.p0), ev = coalesce(excluded.ev, t.ev), result_r = excluded.result_r,
        exit_reason = excluded.exit_reason, review = coalesce(excluded.review, t.review),
        thesis = coalesce(excluded.thesis, t.thesis), invalidation = coalesce(excluded.invalidation, t.invalidation),
        meta = t.meta || jsonb_strip_nulls(excluded.meta), last_seen = current_date, updated_at = now()
      where t.tclass = 'macro';
    n := n + 1;
    -- The sleeve's own weekly mark (daily close), for a card the hourly marker cannot price.
    if c->>'mark_d' ~ '^\d{4}-\d{2}-\d{2}$' and (c->>'mark_r') is not null
       and exists (select 1 from dash.trades where model = 'fable' and pid = c->>'pid' and tclass = 'macro') then
      delete from dash.trade_marks where model = 'fable' and pid = c->>'pid' and d = (c->>'mark_d')::date;
      insert into dash.trade_marks (model, pid, d, r, note) values ('fable', c->>'pid', (c->>'mark_d')::date, (c->>'mark_r')::numeric, 'sleeve weekly mark (daily close)');
      m := m + 1;
    end if;
  end loop;
  return jsonb_build_object('cards', n, 'marks', m);
end $$;

revoke all on function public.dash_sleeve_upsert(text, jsonb) from public;
grant execute on function public.dash_sleeve_upsert(text, jsonb) to anon, authenticated;

-- Check: one row, sleeve_fn 1.
select count(*) as sleeve_fn from pg_proc where proname = 'dash_sleeve_upsert';
