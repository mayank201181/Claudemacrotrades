# The same 18 tests before and after the data correction

The [dated correction](data_correction.md) changed the three metal futures return paths and their volatility scales after the first run. The [frozen definitions](frozen.md), grade gates, common shifts and all other histories stayed fixed. Each column below uses the [public panel from 1975](data_sources.csv) through 24 December 2026. Some exit ranges are estimated. A positive gap favours the first arm after each entry's own market drift is removed.

**B** compares day 45 with day 1. **C** compares the five-day average with the previous bar, paired from age 21. **E** compares seasonal support with other observed stays from age 21. Numbers after each letter and side are sessions ahead. First entry years are in the full [before and after CSV](primary_before_after.csv).

## Main · 0.5 ATR

Before uses the estimated overnight splice. After uses raw metal fronts including carry. The gap is in percentage points. Changes use basis points of probability. Each p uses 2,000 common rotations, each q adjusts the same 18 comparisons. The two runs describe one experiment.

| Test | Before n A / B | After n A / B | Before gap | After gap | Δ bp | Before p / q | After p / q | Grade before → after |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| B · low · 2 | 1,272 / 8,959 | 1,272 / 8,959 | −0.762 | −0.751 | +1.08 | 0.6217 / 0.8045 | 0.6242 / 0.8025 | D → D |
| B · low · 5 | 1,272 / 8,957 | 1,272 / 8,957 | −1.843 | −1.854 | −1.17 | 0.2554 / 0.5107 | 0.2504 / 0.5007 | D → D |
| B · low · 10 | 1,270 / 8,943 | 1,270 / 8,943 | +2.328 | +2.327 | −0.04 | 0.1824 / 0.5107 | 0.1819 / 0.5007 | B → B |
| B · high · 2 | 2,001 / 11,343 | 2,001 / 11,343 | +1.848 | +1.889 | +4.16 | 0.1564 / 0.5107 | 0.1444 / 0.5007 | B → B |
| B · high · 5 | 2,001 / 11,342 | 2,001 / 11,342 | +0.317 | +0.341 | +2.42 | 0.8071 / 0.8546 | 0.7901 / 0.8366 | C → C |
| B · high · 10 | 1,999 / 11,336 | 1,999 / 11,336 | +2.436 | +2.445 | +0.91 | 0.0795 / 0.5107 | 0.0780 / 0.5007 | B → B |
| C · low · 2 | 1,017 / 1,017 | 1,017 / 1,017 | −0.787 | −0.885 | −9.83 | 0.6257 / 0.8045 | 0.5752 / 0.7964 | D → D |
| C · low · 5 | 1,013 / 1,013 | 1,013 / 1,013 | −1.086 | −1.086 | +0.00 | 0.4393 / 0.6702 | 0.4383 / 0.7121 | D → D |
| C · low · 10 | 1,012 / 1,012 | 1,012 / 1,012 | −2.569 | −2.668 | −9.88 | 0.0380 / 0.5107 | 0.0295 / 0.5007 | D → D |
| C · high · 2 | 2,308 / 2,308 | 2,308 / 2,308 | +0.737 | +0.693 | −4.33 | 0.4468 / 0.6702 | 0.4748 / 0.7121 | C → C |
| C · high · 5 | 2,304 / 2,304 | 2,304 / 2,304 | +1.215 | +1.172 | −4.34 | 0.1639 / 0.5107 | 0.1734 / 0.5007 | C → C |
| C · high · 10 | 2,304 / 2,304 | 2,304 / 2,304 | −0.304 | −0.304 | +0.00 | 0.7006 / 0.8265 | 0.6962 / 0.8276 | D → D |
| E · low · 2 | 273 / 2,033 | 273 / 2,033 | −2.846 | −2.845 | +0.10 | 0.3978 / 0.6702 | 0.3988 / 0.7121 | D → D |
| E · low · 5 | 270 / 2,031 | 270 / 2,031 | +1.090 | +1.092 | +0.16 | 0.7346 / 0.8265 | 0.7356 / 0.8276 | C → C |
| E · low · 10 | 266 / 2,026 | 266 / 2,026 | −4.667 | −4.666 | +0.13 | 0.1609 / 0.5107 | 0.1619 / 0.5007 | D → D |
| E · high · 2 | 234 / 2,971 | 234 / 2,971 | +3.965 | +3.964 | −0.12 | 0.2434 / 0.5107 | 0.2429 / 0.5007 | B → B |
| E · high · 5 | 233 / 2,971 | 233 / 2,971 | +4.050 | +4.082 | +3.18 | 0.2349 / 0.5107 | 0.2299 / 0.5007 | B → B |
| E · high · 10 | 232 / 2,968 | 232 / 2,968 | −0.012 | +0.021 | +3.25 | 0.9965 / 0.9965 | 0.9945 / 0.9945 | D → C |

## Check · 1 ATR

The check is descriptive. It adds no p values or grades.

| Comparison | Before n A / B | After n A / B | Before gap | After gap | Δ bp |
|---|---:|---:|---:|---:|---:|
| B · low · 2 | 1,552 / 7,174 | 1,552 / 7,174 | −0.201 | −0.188 | +1.36 |
| B · low · 5 | 1,551 / 7,172 | 1,551 / 7,172 | −0.858 | −0.872 | −1.44 |
| B · low · 10 | 1,547 / 7,162 | 1,547 / 7,162 | +1.305 | +1.305 | −0.06 |
| B · high · 2 | 2,341 / 8,913 | 2,341 / 8,913 | +1.332 | +1.375 | +4.33 |
| B · high · 5 | 2,339 / 8,913 | 2,339 / 8,913 | −0.044 | −0.034 | +1.00 |
| B · high · 10 | 2,337 / 8,909 | 2,337 / 8,909 | +2.506 | +2.518 | +1.17 |
| C · low · 2 | 1,075 / 1,075 | 1,075 / 1,075 | −0.930 | −0.930 | +0.00 |
| C · low · 5 | 1,071 / 1,071 | 1,071 / 1,071 | −2.988 | −2.988 | +0.00 |
| C · low · 10 | 1,070 / 1,070 | 1,070 / 1,070 | −3.271 | −3.364 | −9.35 |
| C · high · 2 | 2,246 / 2,246 | 2,246 / 2,246 | −1.514 | −1.558 | −4.45 |
| C · high · 5 | 2,243 / 2,243 | 2,243 / 2,243 | +0.401 | +0.357 | −4.46 |
| C · high · 10 | 2,243 / 2,243 | 2,243 / 2,243 | +0.000 | −0.045 | −4.46 |
| E · low · 2 | 288 / 2,056 | 288 / 2,056 | −3.296 | −3.295 | +0.05 |
| E · low · 5 | 284 / 2,054 | 284 / 2,054 | −3.164 | −3.163 | +0.09 |
| E · low · 10 | 281 / 2,048 | 281 / 2,048 | −2.940 | −2.939 | +0.08 |
| E · high · 2 | 239 / 2,917 | 239 / 2,917 | +1.421 | +1.420 | −0.11 |
| E · high · 5 | 238 / 2,917 | 238 / 2,917 | +0.929 | +0.961 | +3.25 |
| E · high · 10 | 237 / 2,914 | 237 / 2,914 | −3.752 | −3.718 | +3.35 |

[Earlier main results](before_correction/primary.csv) · [Corrected main results](primary.csv) · [Earlier check](before_correction/one_atr_primary.csv) · [Corrected check](one_atr/primary.csv) · [Verdict](verdict.md)
