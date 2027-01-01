-- 072: the AAII survey is dated by its publication day (Thursday) and arrives the same day, but was allowed 8 days, so an
-- old value stood 18 days before it was marked stale (found 31 Dec 2026: the 17 Dec value still read as current).
-- With 1 day it is marked after 11 days, four days after the next weekly result was due. Changes no observation. Undo: set it back to 8.
update msd.series set expected_lag_days = 1 where series_id = 'EQ_SPX.POS_AAII_BULL_BEAR';
