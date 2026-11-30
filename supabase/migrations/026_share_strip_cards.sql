-- Shared Themes link (?view=themes&k=<key>): strip sentences that name a book card.
-- A sentence (or a "·" item, list item or table cell) is dropped from the shared view when it names a card id
-- (P.. or M0.), an R multiple, a tested EV, entry/stop/target levels, or "the book" / "carded" / "the sleeve".
-- Tags are kept so the HTML stays balanced. The signed-in view (dash_digest) is unchanged. Nothing is deleted from
-- dash.digests: this only changes what public.dash_share_digest returns.
create or replace function dash.share_strip(h text) returns text
language plpgsql immutable as $fn$
declare o text;
begin
  if h is null then return null; end if;
  o := case when h ~ '\m(?:P[0-9]{1,3}|M0[0-9])\M|[0-9]R\M|\m[Cc]arded\M|\m(?:[Tt]he|[Oo]ur|[Oo]ur own) book\M|\m[Tt]rade book\M|\m[Tt]he sleeve\M|\m[Ee]ntry\M\s+[0-9]|\m(?:[Ss]hadow|[Mm]y) book\M|\mEV\M|\m[Ss]top\M' then regexp_replace(regexp_replace(translate(regexp_replace(regexp_replace(replace(regexp_replace(regexp_replace(regexp_replace(h, '<p\M[^>]*>(?:\s|</?(?:b|i|u|em|strong|span|a)\M[^>]*>)*trade book:(?:(?!</p>).)*</p>', '', 'gi'), '([.!?])(?=\s|$|<)', '\1' || chr(3), 'g'), '(<(?!/?(?:b|i|u|em|strong|span|a)\M)[^>]*>)', chr(3) || '\1' || chr(3), 'g'), ' · ', ' ' || chr(3) || '· '), '[^\x03]*(?:\m(?:P[0-9]{1,3}|M0[0-9])\M|[0-9]R\M|\m[Cc]arded\M|\m(?:[Tt]he|[Oo]ur|[Oo]ur own) book\M|\m[Tt]rade book\M|\m[Tt]he sleeve\M|\m[Ee]ntry\M\s+[0-9]|\m(?:[Ss]hadow|[Mm]y) book\M|\mEV\M\s*[-+−]?[0-9]|\m[Ss]top\M[^\x03]*\m[Tt]arget\M)[^\x03]*', chr(1) || '\&' || chr(2), 'g'), '([\x01>])[^<\x01\x02]+(?=[^\x01\x03]*\x02)', '\1', 'g'), chr(1) || chr(2) || chr(3), ''), '<(b|i|u|em|strong)\M[^>]*>\s*</\1>', '', 'g'), '<(p|li)\M[^>]*>(?:\s|·|</?(?:b|i|u|em|strong|span|a)\M[^>]*>)*</\1>', '', 'g') else h end;
  if o <> h and regexp_replace(o, '<[^>]*>|\s|&nbsp;|·', '', 'g') = '' then return ''; end if;
  return o;
end $fn$;

create or replace function public.dash_share_digest(p_k text, p_model text, p_d date) returns jsonb
language plpgsql stable security definer set search_path = dash, public as $$
begin
  if not dash.share_ok(p_k) then raise exception 'not authorised'; end if;
  return (select jsonb_build_object('model', g.model, 'd', g.d, 'subject', g.subject, 'built', g.built,
            'sixty', case when jsonb_typeof(g.sixty) = 'array' then
                       (select coalesce(jsonb_agg(y order by o), '[]')
                          from (select o, case when jsonb_typeof(x) = 'string' then to_jsonb(dash.share_strip(x #>> '{}')) else x end y
                                  from jsonb_array_elements(g.sixty) with ordinality a(x, o)) z
                         where y <> '""'::jsonb)
                     else g.sixty end,
            'themes', case when jsonb_typeof(g.themes) = 'array' then
                        (select coalesce(jsonb_agg(
                                  t || case when t ? 'html' then jsonb_build_object('html', dash.share_strip(t->>'html')) else '{}'::jsonb end
                                    || case when t ? 'lean_html' then jsonb_build_object('lean_html', dash.share_strip(t->>'lean_html')) else '{}'::jsonb end
                                  order by o), '[]')
                           from jsonb_array_elements(g.themes) with ordinality a(t, o))
                      else g.themes end,
            'sections', (select coalesce(jsonb_agg(
                                  s || case when s ? 'html' then jsonb_build_object('html', dash.share_strip(s->>'html')) else '{}'::jsonb end
                                  order by o), '[]')
                           from jsonb_array_elements(g.sections) with ordinality a(s, o)
                          where s->>'key' in ('sixty_intro', 'radar', 'tape', 'ledger', 'synthesis', 'stances', 'odds')
                             or coalesce(s->>'title', '') ~* 'ODDS BOARD'))
          from dash.digests g where g.model = p_model and g.model in ('fable', 'opus') and g.d = p_d);
end $$;

revoke all on function dash.share_strip(text) from public, anon, authenticated;
grant execute on function public.dash_share_digest(text, text, date) to anon, authenticated;

-- Self-check: both numbers in the second column should be 0 (card ids left in the shared view, last 14 days).
select g.model, count(*) editions,
       sum((public.dash_share_digest((select value #>> '{}' from dash.config where key = 'share_themes_key'), g.model, g.d)::text
            ~ '\m(P[0-9]{1,3}|M0[0-9])\M')::int) editions_with_a_card_id_left
  from dash.digests g where g.model in ('fable', 'opus') and g.d >= current_date - 14 group by 1 order by 1;
