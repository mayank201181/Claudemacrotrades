-- 040: rejected-ideas log for the Fable and Opus books (owner's ask, 13 Dec 2026).
--
-- Every edition of each Macro Takeaways prints a TESTED block: one line per lean it tested, ending
-- "-> Pxx" (carded), "-> covered by Pxx" (already held) or "-> not carded (code): reason".
-- This keeps every one of those lines, one row per lean, per book, so the January review can score the
-- trades we did NOT take as well as the ones we did (no selection bias), and see which rules blocked them.
--
-- * dash.tested_ideas: all parsed TESTED lines (model = 'fable' or 'opus', kept apart like dash.trades).
-- * dash.rejected_ideas_fable / dash.rejected_ideas_opus: one view per book, rejected lines only.
-- * A trigger re-parses an edition whenever dash-ingest writes or replaces its trade_block, so the log fills
--   itself every morning with no change to dash-ingest.
-- * Gemini (model 'gemini'): from 14 Dec the Neon Takeaways prints a "REJECTED IDEAS (not proposed)" block
--   (its prompt edited 13 Dec); a trigger on dash.feeds parses its "REJECTED | ..." pipe lines.
-- * The backfill at the end parses every edition already stored (from 1 Oct 2026, when TESTED began).
-- Safe to run twice. No data is deleted outside dash.tested_ideas.

create table if not exists dash.tested_ideas (
  model     text    not null,
  d         date    not null,
  n         int     not null,          -- line number inside the TESTED block
  outcome   text    not null check (outcome in ('rejected','carded','covered','summary')),
  lean      text,                       -- the lean as printed (first field)
  direction text,                       -- long / short / receive / pay, when the lean starts with one
  proxy     text,                       -- second field (ticker or structure), as printed
  code      text,                       -- gate letter from "not carded (c)" etc.
  reason    text,                       -- text after the code
  card      text,                       -- Pxx when carded or covered
  ref       numeric,
  stop      numeric,
  target    numeric,
  rr        numeric,
  p         numeric,                    -- stated p, percent
  p0        numeric,                    -- market / base p it was compared with, percent
  ev        numeric,                    -- EV in R at the stated p, as printed
  ev_cal    numeric,
  priced    text,                       -- yes / no / partly
  rules     text[],                     -- rule ids named on the line (Rnn)
  line      text    not null,           -- the whole line, tags stripped
  parsed_at timestamptz not null default now(),
  primary key (model, d, n)
);
alter table dash.tested_ideas drop constraint if exists tested_ideas_model_check;
alter table dash.tested_ideas add constraint tested_ideas_model_check check (model in ('fable','opus','gemini'));
alter table dash.tested_ideas enable row level security;
revoke all on dash.tested_ideas from anon, authenticated;

create or replace function dash.num_of(t text) returns numeric
language sql immutable as $$
  select nullif(replace(replace(t, ',', ''), '−', '-'), '')::numeric
$$;

create or replace function dash.parse_tested(p_model text, p_d date) returns int
language plpgsql security definer set search_path = dash, public as $$
declare
  tb text;
  s  text;
  r  record;
  k  int := 0;
  oc text;
  f1 text;
  f2 text;
begin
  select trade_block into tb from dash.digests where model = p_model and d = p_d;
  delete from dash.tested_ideas where model = p_model and d = p_d;
  if tb is null or tb !~ 'TESTED' then
    return 0;
  end if;
  s := substring(tb from 'TESTED(.*)$');
  s := regexp_replace(s, '(CLOSED today|CHANGES:|WASHOUT WATCH|OPEN AND PENDING|SCORECARD|SHADOW BOOK|MISSED).*$', '', 's');
  s := regexp_replace(s, '<br\s*/?>|<li[^>]*>|</li>|</p>|</div>|</tr>|</h[1-6]>|\r?\n', E'\n', 'gi');
  s := regexp_replace(s, '<[^>]+>', '', 'g');
  s := replace(replace(replace(replace(replace(s, '&gt;', '>'), '&lt;', '<'), '&#39;', ''''), '&amp;', '&'), '&nbsp;', ' ');
  for r in
    select t.n::int as n, btrim(regexp_replace(t.l, '^[\s•+\-–]+', ''), E' \t\r') as l
    from regexp_split_to_table(s, E'\n') with ordinality as t(l, n)
  loop
    continue when r.l is null or length(r.l) < 20 or r.l !~ '(→|->)';
    oc := case
      when r.l ~* '^\d+ more tested' then 'summary'
      when r.l ~* 'not carded' or r.l ~ '(→|->)\s*\([a-z]\)' then 'rejected'
      when r.l ~* 'covered by\s+[PSMH]\d{2}' then 'covered'
      when r.l ~ '(→|->)\s*\(?[PSMH]\d{2}' then 'carded'
      else null end;
    continue when oc is null;
    f1 := btrim(split_part(r.l, ' · ', 1));
    f2 := btrim(split_part(r.l, ' · ', 2));
    if f2 ~ '^(r/r|p |EV|ref )' or f2 ~ '(→|->)' then f2 := null; end if;
    insert into dash.tested_ideas (model, d, n, outcome, lean, direction, proxy, code, reason, card,
      ref, stop, target, rr, p, p0, ev, ev_cal, priced, rules, line)
    values (p_model, p_d, r.n, oc,
      left(f1, 300),
      lower(coalesce(substring(f1 from '(?i)^(?:washout\s+)?(long|short|receive|pay)\s'),
                     substring(f2 from '(?i)^(long|short|receive|pay)\s'))),
      left(f2, 120),
      coalesce(substring(r.l from '(?i)not carded\s*\(([a-z0-9]+)\)'), substring(r.l from '(?:→|->)\s*\(([a-z])\)')),
      left(coalesce(substring(r.l from '(?i)not carded[^:]*:\s*(.*)$'), substring(r.l from '(?:→|->)\s*\([a-z]\)\s*(.*)$')), 600),
      substring(r.l from '(?:→|->)\s*(?:covered by\s+)?\(?([PSMH]\d{2})'),
      dash.num_of(substring(r.l from '\mref\s*([0-9][0-9,]*\.?[0-9]*)')),
      dash.num_of(substring(r.l from '\mstop\s*([0-9][0-9,]*\.?[0-9]*)')),
      dash.num_of(substring(r.l from '\mtarget\s*([0-9][0-9,]*\.?[0-9]*)')),
      dash.num_of(substring(r.l from 'r/r\s*([0-9]+\.?[0-9]*)')),
      dash.num_of(substring(r.l from '\mp\s*([0-9]+\.?[0-9]*)\s*%')),
      dash.num_of(substring(r.l from '\mvs\s*([0-9]+\.?[0-9]*)\s*%')),
      dash.num_of(substring(r.l from '\mEV\s*([+\-−]?[0-9]+\.?[0-9]*)\s*R')),
      dash.num_of(substring(r.l from 'EV_cal\s*([+\-−]?[0-9]+\.?[0-9]*)')),
      lower(substring(r.l from '(?i)priced\s*(yes|no|partly)')),
      (select array_agg(distinct m[1] order by m[1]) from regexp_matches(r.l, '\m(R\d{2})\M', 'g') m),
      r.l)
    on conflict (model, d, n) do nothing;
    k := k + 1;
  end loop;
  return k;
end $$;
revoke all on function dash.parse_tested(text, date) from public, anon, authenticated;

create or replace function dash.tested_ideas_trg() returns trigger
language plpgsql security definer set search_path = dash, public as $$
begin
  begin
    perform dash.parse_tested(new.model, new.d);
  exception when others then
    -- never let the log break an ingest; the edition can be re-parsed with dash.parse_tested()
    raise warning 'parse_tested % %: %', new.model, new.d, sqlerrm;
  end;
  return new;
end $$;

drop trigger if exists tested_ideas_parse on dash.digests;
create trigger tested_ideas_parse
  after insert or update of trade_block on dash.digests
  for each row execute function dash.tested_ideas_trg();

-- Gemini Neon: "REJECTED | asset and direction | proxy | ref | stop | target | p % | rr | raw EV R |
--               failed: <code> | reason | rules: ..." lines in the Neon Takeaways edition.
create or replace function dash.parse_neon_rejected(p_gmail_id text) returns int
language plpgsql security definer set search_path = dash, public as $$
declare
  fd date;
  ts timestamptz;
  s  text;
  r  record;
  a  text[];
  k  int := 0;
begin
  select d, sent_at, (select string_agg(coalesce(e->>'html', ''), E'\n') from jsonb_array_elements(sections) e)
    into fd, ts, s
  from dash.feeds where gmail_id = p_gmail_id and family = 'takeaways' and source = 'neon';
  if fd is null then
    return 0;
  end if;
  -- only the newest Neon edition of the day writes that day's rows: an older copy never replaces a newer one
  if exists (select 1 from dash.feeds f
             where f.family = 'takeaways' and f.source = 'neon' and f.d = fd and f.gmail_id <> p_gmail_id
               and (f.sent_at > ts or (f.sent_at = ts and f.gmail_id > p_gmail_id) or (ts is null and f.sent_at is not null))
               and f.sections::text ~ 'REJECTED\s*\|') then
    return 0;
  end if;
  if s is null or s !~ 'REJECTED\s*\|' then
    return 0;   -- an edition without the block leaves an earlier same-day parse alone
  end if;
  delete from dash.tested_ideas where model = 'gemini' and d = fd;
  s := regexp_replace(s, '<br\s*/?>|<li[^>]*>|</li>|</p>|</div>|</tr>|</h[1-6]>|\r?\n', E'\n', 'gi');
  s := regexp_replace(s, '</t[dh]>\s*<t[dh][^>]*>', ' | ', 'g');
  s := regexp_replace(s, '<[^>]+>', '', 'g');
  s := replace(replace(replace(replace(replace(s, '&gt;', '>'), '&lt;', '<'), '&#39;', ''''), '&amp;', '&'), '&nbsp;', ' ');
  for r in
    select t.n::int as n, btrim(t.l, E' \t\r') as l
    from regexp_split_to_table(s, E'\n') with ordinality as t(l, n)
  loop
    continue when r.l !~ '^\|?\s*REJECTED\s*\|';
    a := regexp_split_to_array(regexp_replace(r.l, '^\|?\s*REJECTED\s*\|\s*', ''), '\s*\|\s*');
    insert into dash.tested_ideas (model, d, n, outcome, lean, direction, proxy, code, reason,
      ref, stop, target, rr, p, ev, rules, line)
    values ('gemini', fd, r.n, 'rejected',
      left(a[1], 300),
      lower(substring(a[1] from '(?i)\m(long|short|receive|pay)\M')),
      left(nullif(a[2], '-'), 120),
      lower(btrim(substring(a[9] from '(?i)failed:\s*([A-Za-z]+)'))),
      left(a[10], 600),
      dash.num_of(substring(a[3] from '([0-9][0-9,]*\.?[0-9]*)')),
      dash.num_of(substring(a[4] from '([0-9][0-9,]*\.?[0-9]*)')),
      dash.num_of(substring(a[5] from '([0-9][0-9,]*\.?[0-9]*)')),
      dash.num_of(substring(a[7] from '([0-9]+\.?[0-9]*)')),
      dash.num_of(substring(a[6] from '([0-9]+\.?[0-9]*)')),
      dash.num_of(substring(a[8] from '([+\-−]?[0-9]+\.?[0-9]*)')),
      (select array_agg(distinct m[1] order by m[1]) from regexp_matches(coalesce(a[11], ''), '\m(R\d{2})\M', 'g') m),
      left(r.l, 2000))
    on conflict (model, d, n) do nothing;
    k := k + 1;
  end loop;
  return k;
end $$;
revoke all on function dash.parse_neon_rejected(text) from public, anon, authenticated;

create or replace function dash.neon_rejected_trg() returns trigger
language plpgsql security definer set search_path = dash, public as $$
begin
  if new.family = 'takeaways' and new.source = 'neon' then
    begin
      perform dash.parse_neon_rejected(new.gmail_id);
    exception when others then
      raise warning 'parse_neon_rejected %: %', new.gmail_id, sqlerrm;
    end;
  end if;
  return new;
end $$;

drop trigger if exists neon_rejected_parse on dash.feeds;
create trigger neon_rejected_parse
  after insert or update of sections on dash.feeds
  for each row execute function dash.neon_rejected_trg();

create or replace view dash.rejected_ideas_fable as
  select * from dash.tested_ideas where model = 'fable' and outcome in ('rejected','summary');
create or replace view dash.rejected_ideas_opus as
  select * from dash.tested_ideas where model = 'opus' and outcome in ('rejected','summary');
create or replace view dash.rejected_ideas_gemini as
  select * from dash.tested_ideas where model = 'gemini' and outcome = 'rejected';
revoke all on dash.rejected_ideas_fable, dash.rejected_ideas_opus, dash.rejected_ideas_gemini from anon, authenticated;

-- Backfill every stored edition.
select sum(dash.parse_tested(model, d)) as lines_parsed from dash.digests;
select coalesce(sum(dash.parse_neon_rejected(gmail_id)), 0) as neon_lines
from (select gmail_id from dash.feeds where family = 'takeaways' and source = 'neon' order by sent_at nulls first) f;

-- Read-back: expect rows for fable and opus (rejected counts in the hundreds); gemini appears from 14 Dec.
select model, outcome, count(*) as n, min(d) as first_day, max(d) as last_day
from dash.tested_ideas group by 1, 2 order by 1, 2;
