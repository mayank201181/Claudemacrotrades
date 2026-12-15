# Six markets, one set of dates

**The closest 120-session basket ended 2008-09-02.** SPX over the next 20 common sessions split 2 up, 3 down, with a median of −0.31% (−8.71% to +10.74%). The joint match can contain a poor fit on one leg.

Current path 2026-06-22 to 2026-12-14. Common daily history starts 2007-07-30. SPX, DXY, US10Y, Brent, gold and VIX have equal weight in daily volatility units. All six must have a print on the same date. Different market closing times remain. The history uses no filled dates.

![Six matched paths](charts/BASKET.png)

## What followed the 120-session matches

Each cell is the next 20 common sessions in percent except US10Y in basis points. The shape column is the mean correlation across legs.

|End|Shape|SPX|DXY|US10Y|Brent|Gold|VIX|
|---|---:|---:|---:|---:|---:|---:|---:|
|2008-09-02|0.48|−8.71|+1.78|+11.0|−9.39|+8.60|+79.13|
|2022-07-13|0.56|+10.74|−2.56|−13.0|−2.18|+4.51|−26.40|
|2012-05-25|0.47|−0.31|+0.07|−12.0|−14.81|+1.19|−6.34|
|2018-06-25|0.30|+3.80|+0.35|+8.0|−1.73|−3.29|−28.39|
|2021-12-20|0.38|−0.77|−1.08|+40.0|+23.66|+2.71|+4.29|

|Leg|5 median|10 median|20 higher|20 median and range|60 median|
|---|---:|---:|---:|---:|---:|
|SPX|+0.35%|+2.83%|2/5|−0.31% (−8.71% to +10.74%)|−1.51%|
|DXY|+0.18%|−0.18%|3/5|+0.07% (−2.56% to +1.78%)|+1.51%|
|US10Y|0.0 bp|−13.0 bp|3/5|+8.0 bp (−13.0 bp to +40.0 bp)|+21.0 bp|
|BRENT|+3.44%|+5.53%|1/5|−2.18% (−14.81% to +23.66%)|+6.25%|
|GOLD|−2.03%|−0.93%|4/5|+2.71% (−3.29% to +8.60%)|−0.85%|
|VIX|−9.98%|−13.35%|2/5|−6.34% (−28.39% to +79.13%)|+12.24%|

## Where the resemblance breaks

The distance contributions below measure the share of total squared volatility-adjusted deviation. The weakest leg contributes most.

|End|Weakest leg|Share|Strongest leg|Backdrop|
|---|---|---:|---|---|
|2008-09-02|GOLD|27%|BRENT|Fed cutting · ECB hiking · US recession · 2008-09-07 · 5d later · Fannie and Freddie conservatorship announced|
|2022-07-13|US10Y|31%|VIX|Fed hiking · ECB hold · US expansion · 2022-06-15 · Fed raises rates by 75 bp|
|2012-05-25|US10Y|26%|VIX|Fed hold · ECB cutting · US expansion · SPX -6.10% over 20 sessions, upper half of 252 closes|
|2018-06-25|BRENT|35%|US10Y|Fed hiking · ECB hold · US expansion · 2018-07-06 · 11d later · US and China implement tariff lists|
|2021-12-20|GOLD|38%|VIX|Fed hold · ECB hold · US expansion · 2021-11-03 · Fed announces a slower pace of QE|

## Window sensitivity

|Sessions|Volatility match|Shape match|Time warp|SPX 20-session medians in the same order|
|---|---|---|---|---:|
|20|2008-09-05|2015-01-08|2011-11-23|−2.21% / −0.32% / −1.66%|
|60|2012-05-24|2012-06-05|2012-05-24|+4.57% / +2.56% / +4.57%|
|120|2008-09-02|2023-10-27|2008-09-04|−0.31% / +6.89% / −0.31%|
|250|2018-11-13|2018-12-12|2018-11-13|+1.45% / −1.69% / +1.34%|
|Turn (15)|2011-11-23|2013-03-22|2011-11-23|+1.79% / +0.36% / +1.79%|

[All matches](basket_now.csv) · [All ranges](basket_spread.csv) · [Single markets](analogs_now.md)
