# What survives each check

All figures are medians unless marked otherwise. Gross, estimated round trip and net are calculated across the same dates. Net is computed per path, so medians need not subtract. Extra means the paired event after its own cost minus the gross median of the five quiet matches. A negative extra can coexist with a profitable event. [Full numbers](tests.csv) · [Period splits](by_period.csv) · [Rules](frozen.md)

The 21 rows give three Bs, sixteen Cs and two Ds. No A. Passing the raw rank test and beating ordinary days in each era earns two points even if the event fails against matched peers. A reversed gross median takes D precedence except in the smallest samples.

## Henry Hub, cents per MMBtu

| Test | Grade | Gross / cost / net | What appealed | What broke | What remains |
|---|---|---|---|---|---|
| T1_90_F4 | C | 10.95 / 7.2 / 5.05 | Independent history and 21 cost hits in 32 cases | −6.25 extra on 30 matches. Only one era. | The raw rank passes at q .038. Ordinary narrowing was just 1.2. |
| T1_C44_F4 | B | 14.7 / 7.2 / 8.05 | Positive net edge over ordinary days in both eras | −0.8 extra on 58 pairs | Raw q .038. Late extra +12.65, early −9.0. |
| T1_90_F6 | C | 12.7 / 7.2 / 5.5 | The original tenor also narrowed in the 1990s | −2.2 extra on 34 pairs. Only one era. | 25 of 36 cleared charges. Raw q .038. |
| T2_fall | B | 21.5 / 7.2 / 14.3 | 35 of 49 cleared cost. Both eras beat the ordinary median. | −4.1 extra. Matched q .999. | Large raw narrowing, q .038. Both sides paying costs leaves +3.1 relative. |
| T2_rise | C | 17.55 / 7.2 / 10.35 | Strong narrowing even after a rise | −6.7 extra and raw q .255 | Both periods still beat the ordinary median. This weakens the directional explanation. |
| T2_fall5 | B | 9.2 / 3.6 / 4.1 | 38 of 59 cleared cost. Raw q .038. | −0.65 extra and a reversal from +7.0 to −6.2 across periods | The typical short window beats ordinary days in both periods. |
| T2_rise5 | C | 5.0 / 3.6 / 0.45 | Half of 90 dates cleared charges | −6.7 extra, mean net −5.92 and raw q .638 | Later net rose to 5.55. Earlier net was −4.15. |
| T3_entry | C | 5.1 / 3.6 / 1.5 | +4.7 extra on 59 matches without a switch | Recent net −1.8, recent extra −7.3, raw q .235 | Early net +7.6 and an overall positive matched median. Shorter exposure matters. |
| T3_Jan | D | −7.7 / 4.8 / −12.5 | Six January–April windows beat cost | Typical direction reverses and all three later observations lost after cost | Some earlier narrowing, +2.35 gross, still below the 4.8 charge. |
| T3_Feb | C | 2.4 / 4.8 / −2.4 | A large winner lifted mean net to +14.24 | Only eight dates, three cost hits and −31.1 extra on six pairs | Positive mean. Circular p .933 gives little confidence in the typical outcome. |
| T3_Mar | C | 8.4 / 4.8 / 3.6 | The 30 January 2014 signal finished positive | One observation, −13.1 extra, no recent case | A documented path only. |
| T3_Jan_own | C | 5.6 / 4.8 / 0.8 | 67 of 130 cleared costs | −0.95 extra and raw q .861. Both periods lagged ordinary days. | The median was marginally positive after costs in each period. |
| T3_Feb_own | C | 4.9 / 4.8 / 0.1 | Recent net +3.1 and 74 of 146 cost hits overall | −4.6 extra, −9.7 recently. Raw q .538. | The full-sample mean net was +2.15. |
| T3_Mar_own | C | 3.95 / 4.8 / −0.85 | Mean net +2.17 across 146 dates | −5.8 extra and negative net median in both eras | 68 winners and some large gains. No typical after-cost advantage. |
| T4_first | C | 10.8 / 7.2 / 4.1 | 18 of 28 first entries beat cost | −21.2 extra on 26 matches, raw q .235 | A positive net edge over ordinary days in both periods, much smaller than on all signals. |

## Other markets

TTF uses €/MWh. Oil and products use $/bbl. Pool figures are multiples of each market's base charge. All observations and costs are in [cases.csv](cases.csv) and [date_clusters.csv](date_clusters.csv).

| Test | Grade | Gross / cost / net | What appealed | What broke | What remains |
|---|---|---|---|---|---|
| T7_TTF | C | 1.010 / 1.080 / −0.070 | +1.908 extra on 24 pairs and mean net +2.433 | No early complete cases, raw q .131 and worst net −22.132 | Positive relative performance in the available era. Coverage and the TG proxy matter. |
| T7_WTI | C | 0.305 / 0.360 / −0.055 | Positive gross in both periods | −0.320 extra and raw q .538. Both net medians negative. | Later gross excess +0.215 before fees. Mean net +0.1295 overall. |
| T7_BRENT | C | 0.120 / 0.360 / −0.240 | +0.250 extra and matched q .087 | Raw q .303, later net −0.875. The control group widened more. | Positive matched excess in both periods, the only peer to combine this with a passing matched rank. |
| T7_RB | D | −0.538 / 1.008 / −1.546 | Gross beat the matched result by 0.626 | Gross reversed in both periods. Extra −0.382 after cost. | 21 of 77 cleared costs. The relative difference narrows considerably in the later sample. |
| T7_HO | C | 0.235 / 1.008 / −0.764 | Later gross excess +0.857 | −0.731 extra overall. Only 17 of 43 beat cost. | Both eras narrowed in gross terms. Neither covered the typical charge. |
| T7_pool | C | 0.567 / 2.000 / −1.407 | Matched rank passes at q .084 | Extra 0.000 and net negative in both eras. Dropping Brent raises matched q to .465. | Better relative ranks on some dates. The later paired median after cost was +0.576. |
