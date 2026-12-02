with px as (
  select asset_id, d, value::float8 v, row_number() over (partition by asset_id order by d) n from dash.trend_px where value is not null
), atr as (
  select asset_id, d, n, v,
    1.25*avg(abs(v - lag_v)) over (partition by asset_id order by n rows between 19 preceding and current row) a,
    avg(v) over (partition by asset_id order by n rows between 19 preceding and current row) m20,
    avg(v) over (partition by asset_id order by n rows between 99 preceding and current row) m100
  from (select *, lag(v) over (partition by asset_id order by n) lag_v from px) x
), starts as (
  select * from atr where n > 100 and n % 5 = 0 and a > 0
), paths as (
  select s.asset_id, s.n, s.v v0, s.a, dir,
    case when (s.m20 > s.m100) = (dir = 1) then 'with' else 'against' end tr,
    min(p.n) filter (where dir*(p.v - s.v) >= 6*s.a) hit_t,
    min(p.n) filter (where dir*(p.v - s.v) <= -3*s.a) hit_s,
    max(p.n) last_n,
    (array_agg(p.v order by p.n desc))[1] v_end
  from starts s cross join (values (1),(-1)) dd(dir)
  join px p on p.asset_id = s.asset_id and p.n > s.n and p.n <= s.n + 75
  group by 1,2,3,4,5,6
), res as (
  select asset_id, dir, tr,
    case when hit_t is not null and (hit_s is null or hit_t < hit_s) then 2.0
         when hit_s is not null then -1.0
         else greatest(-1.0, least(2.0, dir*(v_end - v0)/(3*a))) end r,
    case when hit_t is not null and (hit_s is null or hit_t < hit_s) then 1 else 0 end tgt
  from paths where last_n = n + 75
)
select asset_id, case dir when 1 then 'long' else 'short' end dir, tr, count(*) n,
  round(100.0*avg(tgt))::int base_p, round(avg(r)::numeric, 2) base_ev
from res group by 1,2,3 having count(*) >= 20 order by 1,2,3
