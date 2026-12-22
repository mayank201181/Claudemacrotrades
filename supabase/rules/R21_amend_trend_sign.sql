-- R21 amendment: the Treasury trend sign. NOT RUN until the owner says yes; needed before the weekly review of
-- Sat 26 Dec 2026, which can take R21's one decision (item 4) on the cut this sign feeds.
-- dash.trend_state.all_ens is in price terms on every asset: for rates trend.ts builds it on -100 x yield, so plus means
-- bond prices rising and yields falling, as R10 already says. R21 called it a yield and flipped bond futures, so every tag
-- written on a Treasury future is reversed. scripts/weekly_review/trend_cut.sql carries the same correction.
-- The specs on Drive still print the old sentence; a rule in force wins over the spec, and the text says so.
-- One statement, guarded by the md5 of the body it was written against: a second run changes nothing. Read back
-- md5(body) = e0c573d084f43cefee3cf8f2ba6612a0.
-- Undo: run R21_trend_tag.sql's body back into the row (md5 7528b9f1e16b55d8f09d941a29617438).
update dash.rules set body = replace(replace(replace(body,
  $a$a price for FX, equities and commodities, a YIELD for UST2Y, UST5Y, UST10Y, UST30Y, EUR10Y_AAA and JGB10Y)$a$,
  $b$always in price terms: for UST2Y, UST5Y, UST10Y, UST30Y, EUR10Y_AAA and JGB10Y plus means bond prices rising, i.e. yields falling, as in R10)$b$),
  $a$with the sign flipped once more for a bond-future proxy (ZT, ZF, ZN, ZB and other bond futures, where long the future is long bonds and the monitor's asset is the yield); a yield proxy (^IRX, ^FVX, ^TNX, ^TYX) takes no flip.$a$,
  $b$with the sign flipped once more for a yield proxy (^IRX, ^FVX, ^TNX, ^TYX, or a card stated on a yield), where long the yield is short bonds; a bond-future proxy (ZT, ZF, ZN, ZB and other bond futures) takes no flip. Worked example: UST10Y all_ens -0.28 (yields drifting up); short ZNH27 is -1 x -0.28 = +0.28, and the same view as long ^TNX is +1 x -0.28 x -1 = +0.28. This wins over the spec, whose sentence has it the other way round.$b$),
  $a$The tag is written once and never edited: a roll, a re-basing or a review leaves it.$a$,
  $b$The tag is written once and never edited: a roll, a re-basing or a review leaves it. One correction: tags written on bond futures before this amendment had the sign reversed. On an open card such a tag is replaced once, at the next edition, by direction x all_ens of the run it was taken from (the last run on or before the card's opening day), with "trend sign corrected" once in its Next text.$b$)
where rid = 'R21' and md5(body) = '7528b9f1e16b55d8f09d941a29617438';
