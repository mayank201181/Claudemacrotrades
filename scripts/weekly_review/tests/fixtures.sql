-- Synthetic cards only (no card, level or result here comes from any real book). One card per scoring case.
-- Dates hang off the Singapore date so the test is stable on any day. sg = today in Singapore.
truncate dash.trades, dash.live_marks, dash.trade_marks;
with sg as (select (now() at time zone 'Asia/Singapore')::date d),
cards (pid, title, status, tclass, direction, ref, entry, stop, target, rr, p, p0, ev, result_r, exit_reason, meta, opened_back, first_seen_back, closed_back) as (values
  -- 1 stop gap: the stop bar closed far through the level, booked worse than -1R
  ('S01', 'SYN stop gap',     'closed-stop',   'thematic', 1, 100, 100,  98, 104, 2.0, 45, 33, 0.35, -1.40, 'stop',                             '{"risk":"2","pgate":"no","crowd":"none"}'::jsonb, 5, 5, 2),
  -- 2 thin edge: 0 < EV < +0.3R, closed at its target
  ('S02', 'SYN thin edge',    'closed-target', 'thematic', 1, 100, 100,  98, 103, 1.5, 48, 40, 0.20,  1.50, 'target',                           '{"risk":"2","pgate":"yes","crowd":"with"}', 5, 5, 2),
  -- 3 time stop: closed at the horizon, neither level reached
  ('S03', 'SYN time stop',    'closed-time',   'tactical', -1, 50,  50,  52,  46, 2.0, 50, 33, 0.50,  0.60, 'time',                             '{"risk":"2","pgate":"no","crowd":"against"}', 5, 5, 1),
  -- 4 same bar: one hourly bar touched the target and closed through the stop; R at the stop, tagged (R71)
  ('S04', 'SYN same bar',     'closed-stop',   'tactical', 1, 100, 100,  98, 104, 2.0, 55, 33, 0.65, -1.00, 'stop; indeterminate (same bar)',    '{"risk":"2","pgate":"no","crowd":"none"}', 5, 5, 1),
  -- 5 void: voided at the fill, and the book still printed an R on it
  ('S05', 'SYN void',         'void',          'thematic', 1, 100, null, 98, 104, 2.0, 40, 33, 0.20, -6.00, null,                               '{"pgate":"no","crowd":"none"}', 5, 5, null),
  -- 6 option card: the premium is 1R, expired worthless
  ('S06', 'SYN option',       'closed-expiry', 'convexity', 1, 100, null, null, null, 3.0, 30, 25, 0.20, -1.00, 'expiry',                        '{"struct":"ot","p0fill":"25%","pgate":"no"}', 5, 5, 1),
  -- a flat close inside the scorecard's +/-0.1R band
  ('S07', 'SYN flat',         'closed-time',   'thematic', 1, 100, 100,  98, 104, 2.0, 40, 33, 0.35,  0.05, 'time',                             '{"risk":"2","pgate":"no","crowd":"none"}', 5, 5, 1),
  ('S08', 'SYN missed',       'missed',        'thematic', 1, 100, null, 98, 104, 2.0, 40, 33, 0.20,  null, null,                               '{}', 5, 5, null),
  ('S09', 'SYN vetoed',       'vetoed',        'thematic', 1, 100, null, 98, 104, 2.0, 40, 33, 0.20,  null, null,                               '{}', 5, 5, null),
  ('S10', 'SYN open',         'open',          'thematic', 1, 100, 100,  98, 104, 2.0, 40, 33, 0.35,  null, null,                               '{"risk":"2"}', 5, 5, null),
  ('S11', 'SYN target',       'closed-target', 'thematic', 1, 100, 100,  98, 104, 2.0, 60, 33, 0.80,  2.00, 'target',                           '{"risk":"2","pgate":"no","crowd":"none"}', 5, 5, 1),
  -- written 07:30 Singapore time 28 days ago: the ingest's UTC first_seen is the day before
  ('S12', 'SYN early card',   'missed',        'thematic', 1, 100, null, 98, 104, 2.0, 40, 33, 0.20,  null, null,                               '{}', 28, 29, null))
insert into dash.trades (model, pid, title, status, asset_class, direction, tclass, ref, entry, stop, target, rr, p, p0, ev, result_r, exit_reason, meta, first_seen, last_seen, closed)
select 'fable', pid, title, status, 'G10 FX', direction, tclass, ref, entry, stop, target, rr, p, p0, ev, result_r, exit_reason,
       meta || jsonb_build_object('opened', to_char(sg.d - opened_back, 'YYYY-MM-DD') || ' 07:30 SGT'),
       sg.d - first_seen_back, sg.d, case when closed_back is not null then to_char(sg.d - closed_back, 'YYYY-MM-DD') || ' 14:00 SGT' end
from cards, sg;
insert into dash.live_marks (model, pid, as_of, price, r) values ('fable', 'S10', now(), 101, 0.50);
