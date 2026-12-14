**UK labour, 15 Dec** — Whole-economy regular pay should slow to **3.43%** y/y in August–October (68% interval **3.27–3.59%**), with private pay at 3.06% and unemployment at 4.54%. **UK CPI, 16 Dec** — November headline inflation should rise to **3.87%** y/y (68% interval **3.57–4.17%**) on a flat month, with core at 3.08% and services at 3.93%.

# C02 · UK labour and inflation

**Information cut 14 December 2026, 16:06 UTC.** Both releases are due at 07:00 UTC. Percentage forecasts retain extra decimals to show rounding risk.

- **Headline CPI has the strongest evidence.** At release precision the call is 3.9% against 3.7% on two public calendars. The seasonal basket alone gives 3.96%. Adding proxies **cuts** the forecast by 0.09pp, mostly through petrol. The backtest supports the combined proxies. It neither isolates the value of petrol nor tests an advantage over the calendars.
- **Travel could erase the upside.** If airfares and accommodation match last November’s monthly falls, headline drops to 3.74%, core to 2.91% and services to 3.68%. Across the last 14 Novembers the proxies improved headline and goods but lost to seasonality on core and services.
- **Little separation on labour.** Both three-month pay forecasts round to the same figure as a simple carry of September’s growth. A 4.5% unemployment print is a close call. The payroll flash passes the raw statistical test, yet the live forecast is just 1.5k below AR(1) against a 31.8k error scale. Treat the expected upward revision to October as especially uncertain.
- **Five of 16 primary calls earn EDGE** under the requested raw test. Four share much of the same price information. None of the 27 non-benchmark comparisons survives a 10% Benjamini–Hochberg false discovery rate. The lowest adjusted q is 0.176.

[Forecast JSON](nowcast.json) · [All 86 forecasts](variants.csv) · [All 430 scores](scores.csv) · [Class contributions](components.csv) · [Checks and limits](checks.csv) · [Replication](code/README.md)

## Labour · Tuesday 15 December

Pay is GB regular weekly earnings excluding bonuses and arrears, y/y, seasonally adjusted. The single month is October. The three-month pay and UK LFS windows end in October. UK count changes are in thousands of people. **M / B** gives model and best benchmark holdout RMSE, in percentage points or thousands. **Best now** gives that benchmark’s current forecast.

<!-- begin labour -->

| Target | Call | 68% range | Calendar | Best now | n | RMSE M / B | DM p | Label |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Regular pay · whole, 3m | **3.43** | 3.27 to 3.59 | 3.4 | Carry 3.37 | 33 | 0.129 / 0.137 | 0.3614 | WATCH |
| Regular pay · whole, Oct | **3.40** | 3.13 to 3.66 | — | AR(1) 3.21 | 33 | 0.214 / 0.319 | 0.1715 | WATCH |
| Regular pay · private, 3m | **3.06** | 2.95 to 3.18 | — | Carry 3.07 | 33 | 0.121 / 0.137 | 0.1955 | WATCH |
| Regular pay · private, Oct | **2.99** | 2.73 to 3.24 | — | AR(1) 3.03 | 33 | 0.211 / 0.352 | 0.1634 | WATCH |
| Unemployment · 3m | **4.54** | 4.44 to 4.64 | 4.6 | Last 4.60 | 33 | 0.126 / 0.128 | 0.6692 | WATCH |
| PAYE · Nov flash (k)¹ | **−15.9** | −50.5 to +18.6 | −20 / −10 | AR(1) −14.4 | 29 | 31.77 / 38.77 | 0.0156 | **EDGE** |
| PAYE · Oct revision (k)¹ | **+17.4** | +0.1 to +34.7 | — | Zero 0.0 | 10 | 16.42 / 17.81 | 0.6912 | WATCH · thin |
| Claimant change · Nov (k) | **+12.9** | −6.2 to +32.0 | +25.3 | AR(1) +20.6 | 34 | 24.36 / 26.19 | 0.3355 | WATCH |

<!-- end labour -->

¹ The **10-month revision test is thin**. PAYE ranges use the pre-specified **68% scenario scale**. Sparse flash and revision histories prevent a direct coverage claim. Positive revision means a smaller fall or larger rise in the prior month’s change. [Payroll evidence](paye_slices.csv) shows results on adjacent dates and on the recent snapshot subset.

### What could move the labour print

- **Pay.** Whole-economy single-month growth of 3.8% in July drops out. August and September contribute 3.7% and 3.2%. A forecast £710.34 for October, up 0.33% m/m, gives 3.40% y/y. Private pay rolls off 3.1%, retains 3.2% and 3.0% and adds £699.28, up 0.33% m/m or 2.99% y/y. The model combines four industry trends with the private aggregate and uses an approximate 80/20 private/public split for whole pay. [Pay inputs](details.json) show the levels, growth and weights.
- **Rounding and revisions.** October carries about one third of each window. With earlier months fixed, October whole pay of about **3.45%** moves the three-month print onto the 3.5% boundary. Private October growth near **3.25%** puts the three-month figure on the 3.2% boundary. A 0.1pp revision to either retained month moves the average about 0.03pp. The private forecast sits only 0.012pp above the 3.0% / 3.1% boundary.
- **Unemployment.** The overlapping stock equations project unemployed people down 21.4k and employment up 33.2k. The implied rate change is −0.060pp. Anchoring it to the previous 4.6% gives 4.540%, only 0.010pp below the rounding boundary. The ratio of previous published stocks was 4.638%. Applying the same change to that ratio gives 4.578%, enough to print 4.6%. Survey rotation, response and population weights can overwhelm the difference.
- **Payrolls.** Six-month medians through September for nine English regions plus the rest of the UK and reconciliation sum to −7.66k, including London −2.51k and the North West −1.85k. Subtracting the shrunk recent revision bias of +8.28k gives a November flash of −15.94k. The October revision splits the difference between that bias and a full return to the regional trend. It takes October from **−34.23k to −16.81k**. Late returns affect both figures. The estimates share inputs. A reversal in the revision bias would undermine both.
- **Claimants.** The intercept and recent claimant changes contribute +14.0k. A 21k fall in vacancies adds 3.6k. The prior decline in LFS unemployment subtracts 4.6k and employment subtracts 0.2k. The resulting +12.9k is 12.4k below the calendar. Holdout bias was −6.6k and the sign hit rate trailed AR(1). Eligibility changes or a continuation of October’s +33.2k would make this forecast low.

## CPI · Wednesday 16 December

All rates are percentages for November 2026. Monthly changes are NSA. Core excludes energy, food, alcohol and tobacco. The best benchmark for every CPI target in the holdout was the same weighted basket using only each component’s historical seasonal mean.

<!-- begin cpi -->

| Target | Call | 68% range | Calendar | Best now | n | RMSE M / B | DM p | Label |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Headline y/y | **3.87** | 3.57 to 4.17 | 3.7 | Basket 3.96 | 34 | 0.179 / 0.219 | 0.0066 | **EDGE** |
| Headline m/m | **+0.001** | −0.293 to +0.294 | −0.1 | Basket +0.089 | 34 | 0.170 / 0.203 | 0.0294 | **EDGE** |
| Core y/y | **3.08** | 2.77 to 3.39 | 2.9 | Basket 3.07 | 34 | 0.208 / 0.212 | 0.4318 | WATCH |
| Core m/m | **+0.071** | −0.228 to +0.369 | −0.1 | Basket +0.057 | 34 | 0.200 / 0.205 | 0.3007 | WATCH |
| Services y/y | **3.93** | 3.61 to 4.25 | 3.8 | Basket 3.91 | 34 | 0.315 / 0.325 | 0.2823 | WATCH |
| Services m/m | **−0.016** | −0.327 to +0.295 | — | Basket −0.037 | 34 | 0.298 / 0.308 | 0.2816 | WATCH |
| Goods y/y | **3.68** | 3.33 to 4.04 | — | Basket 3.90 | 34 | 0.207 / 0.368 | 0.0443 | **EDGE** |
| Goods m/m | **+0.019** | −0.331 to +0.368 | — | Basket +0.224 | 34 | 0.211 / 0.374 | 0.0396 | **EDGE** |

<!-- end cpi -->

**Calendar sources.** [Myfxbook snapshot, 10:55 UTC](https://github.com/QuarkFX/forex-economic-calendar/blob/f78160bc8e8d25888dbe542bd02d068f16a1eb7c/output/myfxbook_thisweek.json) and [Forex Factory snapshot, 15:29 UTC](https://github.com/Noman123p/ff-news-desk/blob/7b028cf5ab72f0444f8132baf2b4573dff57330c/data/weeks/2026-12-13.json), both 14 December. The two payroll figures follow that order. Both give the same unemployment, claimant, headline and core annual forecasts. Myfxbook supplies regular pay, the monthly rates shown and services. The Forex Factory earnings estimate includes bonuses. A dash denotes no verified comparable estimate. The feeds may share contributors and disclose no panel methodology. No poll enters a forecast or loss. The [5 November Bank of England forecast, Chart 1.2 and companion data](prior_research.csv) was 3.84% headline and 3.78% services, before the October CPI release.

### The November CPI bridge

![Contributions to the change in UK annual inflation, showing current monthly prices and the year-ago base separately](cpi_bridge.svg)

October’s published rate of 3.6% rises by **0.2716pp**. Goods contribute +0.1142pp and services +0.1069pp to headline. The remaining +0.0505pp is the reconciliation below. Core, goods and services use their own indices and price-adjusted shares when forecast separately.

- **Base.** The all-items index fell from 139.8 to 139.5 last November, a published −0.2% m/m. With this October’s index at 144.9, zero monthly inflation alone gives 3.871% y/y. The model’s +0.0006% monthly move makes almost no difference. At these index anchors, a fall greater than **0.0202%** loses the 3.9% print. A fall greater than **0.1165%** takes the annual rate below 3.75%, erasing the rounded beat versus the 3.7% calendar.
- **Motor fuel.** Assume the Tuesday nearest the 15th, **13 October and 17 November**, and use the preceding DESNZ Monday quotes on **12 October and 16 November**. Petrol fell from 175.28p to 167.07p/litre and diesel from 200.04p to 196.77p/litre. Relative weights of 60.10%, 38.38% and 1.52% for petrol, diesel and lubricants give **−3.44% m/m** for the class. Its drag is −0.117pp on monthly CPI, −0.131pp on the change in annual CPI and −0.118pp versus the seasonal annual forecast. December quotes are excluded.
- **Energy and excise.** No November Ofgem reset follows October’s cap and electricity VAT change. Electricity and gas are flat. No new alcohol or tobacco duty increase applies in November. For tobacco, the estimated October tax impulse is 6.90pp, of which 5.02pp appears in October above the historical median. The balance plus a 0.24% seasonal median gives **+2.11% m/m**, adding 0.038pp to the annual change. The model does not separately price vaping products. [Effective schedules and public sources](definitions.md#cap-and-vintage-ledger) describe the tariff and pass-through assumptions.
- **Air and holidays.** Weight each of 15 past Novembers by similarity of Easter and half-term days in the current and prior month. The assumed English half-term spans eight October days and one November day, with no Easter overlap. Airfares fall **11.08%** after last November’s **19.79%** fall. That raises annual inflation by 0.055pp. Package holidays rise 0.16% m/m, adding 0.003pp. The combined *increment* from holiday timing over simple seasonality is under 0.001pp. Accommodation uses its seasonal mean of +0.13% versus −2.16% a year ago. The missing large falls drive the travel risk.
- **Rents.** The MM23 private series KYHJ averaged +0.446% m/m over August–October. At a 68% private share with the non-private seasonal move flat, the rents class rises 0.303%. It adds 0.0255pp to monthly headline but only 0.0014pp to the annual change.

### What could move CPI away from the call

Each row changes only the named input, holding weights and index anchors fixed. These are arithmetic sensitivities, without assigned probabilities or additional historical model tests. Deeper early discounting in clothing and household goods would have a similar headline impact to the travel stress. Both alternative pump dates imply a smaller fuel drag.

<!-- begin scenarios -->

| Isolated input change | Δ headline pp | Headline % | Core % | Services % | Goods % |
| --- | ---: | ---: | ---: | ---: | ---: |
| Frozen forecast | 0.000 | 3.872 | 3.081 | 3.931 | 3.684 |
| Air and accommodation repeat Nov 2025 | −0.132 | 3.739 | 2.915 | 3.675 | 3.684 |
| Clothing and household goods each 1pp softer | −0.114 | 3.758 | 2.938 | 3.921 | 3.458 |
| No further tobacco duty pass-through | −0.033 | 3.839 | 3.081 | 3.931 | 3.616 |
| Fuel collection 10 Nov instead of 17 Nov | +0.054 | 3.925 | 3.081 | 3.931 | 3.796 |
| Fuel collection 20 Oct instead of 13 Oct | +0.013 | 3.885 | 3.081 | 3.931 | 3.711 |

<!-- end scenarios -->

### Contributions by division

Start with MM23 annual weights in parts per thousand. Update each by its own price change since January and normalise. With **F = 144.9 / 139.5**, the annual change attributable to a class is F times its current monthly contribution less F times its November 2025 contribution using that year’s shares. **New** and **Base out** show those two signed terms in percentage points. **m/m** is the unscaled contribution to November 2026 monthly inflation.

<!-- begin divisions -->

| COICOP division | Wt ‰ | m/m pp | New pp | Base out pp | Δ y/y pp |
| --- | ---: | ---: | ---: | ---: | ---: |
| 01 Food and soft drinks | 109.61 | +0.0424 | +0.0440 | +0.0223 | +0.0663 |
| 02 Alcohol and tobacco | 37.17 | +0.0211 | +0.0219 | +0.0166 | +0.0386 |
| 03 Clothing and footwear | 56.72 | +0.0258 | +0.0268 | +0.0223 | +0.0491 |
| 04 Housing and utilities | 131.25 | +0.0242 | +0.0251 | −0.0317 | −0.0065 |
| 05 Household goods and services | 53.83 | +0.0024 | +0.0025 | +0.0449 | +0.0473 |
| 06 Health | 26.18 | +0.0012 | +0.0012 | +0.0031 | +0.0043 |
| 07 Transport | 140.97 | −0.1800 | −0.1870 | +0.1171 | −0.0699 |
| 08 Communication | 24.37 | −0.0042 | −0.0044 | +0.0070 | +0.0026 |
| 09 Recreation and culture | 152.15 | +0.0284 | +0.0295 | −0.0165 | +0.0130 |
| 10 Education | 34.25 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| 11 Restaurants and hotels | 138.63 | +0.0314 | +0.0327 | +0.0271 | +0.0597 |
| 12 Other goods and services | 94.89 | +0.0081 | +0.0084 | +0.0083 | +0.0167 |
| Link and precision | — | — | — | — | +0.0505 |
| **Total** | 1,000 | **+0.0006** | **+0.0006** | **+0.2205** | **+0.2716** |

<!-- end divisions -->

The residual comprises **+0.0481pp** because the rounded October indices imply 3.6481% versus the released 3.6%, and **+0.0024pp** from reconstructing the base month with published class data. Each sum uses unrounded inputs. The [85-class file](components.csv) reports both years’ weights and shares, MM23 series codes and bridges for headline, core, services and goods.

<details>
<summary>All 85 class forecasts and contributions to the change in annual CPI</summary>

Season is the unadjusted November mean m/m. The two November columns are percentage moves in each class. Weights use the 2026 annual basket. Contributions are percentage points of headline y/y.

<!-- begin classes -->

| COICOP | Class | Wt ‰ | Season % | Nov 26 % | Nov 25 % | New pp | Base out pp | Δ y/y pp |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 01.1.1 | Bread and cereals | 17.967 | +0.07 | +0.07 | −1.27 | +0.0014 | +0.0256 | +0.0269 |
| 01.1.2 | Meat | 19.110 | +0.16 | +0.16 | −0.59 | +0.0031 | +0.0118 | +0.0150 |
| 01.1.3 | Fish | 3.716 | +0.14 | +0.14 | +0.15 | +0.0006 | −0.0006 | 0.0000 |
| 01.1.4 | Milk, cheese and eggs | 11.817 | +0.41 | +0.41 | +0.27 | +0.0049 | −0.0037 | +0.0012 |
| 01.1.5 | Oils and fats | 2.838 | +1.01 | +1.01 | +0.63 | +0.0028 | −0.0021 | +0.0006 |
| 01.1.6 | Fruit | 9.572 | +2.36 | +2.36 | +1.02 | +0.0226 | −0.0100 | +0.0126 |
| 01.1.7 | Vegetables and potatoes | 15.225 | +0.13 | +0.13 | −0.22 | +0.0020 | +0.0034 | +0.0054 |
| 01.1.8 | Sugar, confectionery and preserves | 12.303 | +0.43 | +0.43 | +0.26 | +0.0050 | −0.0034 | +0.0016 |
| 01.1.9 | Other food | 4.749 | +0.67 | +0.67 | −0.64 | +0.0033 | +0.0031 | +0.0064 |
| 01.2.1 | Coffee, tea and cocoa | 2.763 | −0.11 | −0.11 | +1.10 | −0.0003 | −0.0031 | −0.0034 |
| 01.2.2 | Mineral waters, soft drinks and juices | 9.546 | −0.14 | −0.14 | −0.13 | −0.0014 | +0.0013 | −0.0001 |
| 02.1.1 | Spirits | 5.947 | −1.87 | −1.87 | −0.66 | −0.0109 | +0.0038 | −0.0071 |
| 02.1.2 | Wine | 9.949 | −0.05 | −0.05 | −0.41 | −0.0005 | +0.0040 | +0.0035 |
| 02.1.3 | Beer | 5.042 | −0.77 | −0.77 | −1.48 | −0.0038 | +0.0078 | +0.0040 |
| 02.2 | Tobacco | 16.227 | +0.96 | +2.11 | −0.05 | +0.0372 | +0.0010 | +0.0382 |
| 03.1.2 | Garments | 42.216 | +0.50 | +0.50 | −0.24 | +0.0221 | +0.0108 | +0.0329 |
| 03.1.3 | Clothing accessories and other items | 5.705 | +0.65 | +0.65 | −0.93 | +0.0037 | +0.0062 | +0.0099 |
| 03.1.4 | Clothing cleaning, repair and hire | 0.546 | +0.27 | +0.27 | +0.19 | +0.0001 | −0.0002 | 0.0000 |
| 03.2 | Footwear including repairs | 8.254 | +0.11 | +0.11 | −0.58 | +0.0009 | +0.0055 | +0.0064 |
| 04.1 | Actual housing rents | 84.272 | +0.17 | +0.30 | +0.30 | +0.0265 | −0.0251 | +0.0014 |
| 04.3.1 | Home repair materials | 1.136 | −0.04 | −0.04 | −1.90 | 0.0000 | +0.0023 | +0.0023 |
| 04.3.2 | Home repair services | 2.096 | +0.02 | +0.02 | 0.00 | 0.0000 | 0.0000 | 0.0000 |
| 04.4.1 | Water supply | 5.690 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.0000 |
| 04.4.3 | Sewerage | 6.075 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.0000 |
| 04.5.1 | Electricity | 20.607 | +0.15 | 0.00 | +0.10 | 0.0000 | −0.0020 | −0.0020 |
| 04.5.2 | Gas | 10.300 | +0.20 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.0000 |
| 04.5.3 | Heating oil and other liquid fuels | 0.815 | −0.93 | −0.93 | +7.47 | −0.0015 | −0.0068 | −0.0083 |
| 04.5.4 | Solid fuels | 0.260 | +0.44 | +0.44 | +0.20 | +0.0001 | −0.0001 | 0.0000 |
| 05.1.1 | Furniture and furnishings | 13.997 | +0.77 | +0.77 | −0.51 | +0.0112 | +0.0091 | +0.0203 |
| 05.1.2 | Carpets and floor coverings | 4.082 | −0.34 | −0.34 | 0.00 | −0.0015 | 0.0000 | −0.0015 |
| 05.2 | Household textiles | 4.658 | +0.93 | +0.93 | −0.95 | +0.0044 | +0.0055 | +0.0100 |
| 05.3.1/2 | Household appliances | 9.891 | −1.40 | −1.40 | −4.04 | −0.0140 | +0.0380 | +0.0241 |
| 05.3.3 | Appliance repair | 0.543 | +0.05 | +0.05 | +0.08 | 0.0000 | −0.0001 | 0.0000 |
| 05.4 | Glassware, tableware and utensils | 5.115 | +0.27 | +0.27 | −0.09 | +0.0014 | +0.0006 | +0.0020 |
| 05.5 | House and garden tools | 6.025 | +0.39 | +0.39 | +0.08 | +0.0023 | −0.0006 | +0.0017 |
| 05.6.1 | Non-durable household goods | 5.897 | −0.33 | −0.33 | +1.22 | −0.0021 | −0.0069 | −0.0090 |
| 05.6.2 | Domestic and household services | 3.626 | +0.14 | +0.14 | +0.21 | +0.0005 | −0.0007 | −0.0002 |
| 06.1.1 | Pharmaceuticals | 6.146 | −0.06 | −0.06 | −0.93 | −0.0004 | +0.0070 | +0.0067 |
| 06.1.2/3 | Other medical equipment | 3.214 | −0.06 | −0.06 | +0.50 | −0.0002 | −0.0017 | −0.0019 |
| 06.2.1/3 | Medical and paramedical services | 3.929 | +0.21 | +0.21 | +0.38 | +0.0009 | −0.0018 | −0.0009 |
| 06.2.2 | Dental services | 4.145 | +0.06 | +0.06 | +0.26 | +0.0003 | −0.0010 | −0.0007 |
| 06.3 | Hospital services | 8.745 | +0.08 | +0.08 | −0.06 | +0.0007 | +0.0006 | +0.0013 |
| 07.1.1A | New cars | 16.698 | +0.29 | +0.29 | 0.00 | +0.0049 | 0.0000 | +0.0049 |
| 07.1.1B | Second-hand cars | 26.577 | +0.31 | +0.31 | −0.44 | +0.0080 | +0.0108 | +0.0189 |
| 07.1.2/3 | Motorcycles and bicycles | 2.148 | −0.74 | −0.74 | −2.94 | −0.0016 | +0.0073 | +0.0057 |
| 07.2.1 | Vehicle parts and accessories | 4.633 | −0.16 | −0.16 | −1.99 | −0.0007 | +0.0091 | +0.0084 |
| 07.2.2 | Motor fuels and lubricants | 26.369 | −0.11 | −3.44 | +0.33 | −0.1219 | −0.0090 | −0.1309 |
| 07.2.3 | Vehicle maintenance and repairs | 19.092 | +0.39 | +0.39 | +1.58 | +0.0076 | −0.0251 | −0.0175 |
| 07.2.4 | Other personal transport services | 17.648 | −0.02 | −0.02 | 0.00 | −0.0003 | 0.0000 | −0.0003 |
| 07.3.1 | Rail fares | 10.050 | −0.11 | −0.11 | +0.98 | −0.0012 | −0.0100 | −0.0111 |
| 07.3.2/6 | Road and other transport services | 10.492 | +0.24 | +0.24 | +0.06 | +0.0026 | −0.0006 | +0.0020 |
| 07.3.3 | Airfares | 5.237 | −11.15 | −11.08 | −19.79 | −0.0797 | +0.1347 | +0.0551 |
| 07.3.4 | Sea and inland waterway fares | 2.022 | −2.24 | −2.24 | +0.07 | −0.0048 | −0.0002 | −0.0050 |
| 08.1 | Postal services | 1.055 | +0.28 | +0.28 | 0.00 | +0.0003 | 0.0000 | +0.0003 |
| 08.2/3 | Telephony and internet | 23.310 | −0.19 | −0.19 | −0.29 | −0.0047 | +0.0070 | +0.0023 |
| 09.1.1 | Audio and video equipment | 2.429 | −1.69 | −1.69 | −2.78 | −0.0041 | +0.0090 | +0.0048 |
| 09.1.2 | Photographic and optical equipment | 1.408 | −1.06 | −1.06 | +4.81 | −0.0015 | −0.0044 | −0.0059 |
| 09.1.3 | Data processing equipment | 6.423 | −0.04 | −0.04 | +3.61 | −0.0002 | −0.0201 | −0.0203 |
| 09.1.4 | Recording media | 5.497 | +1.31 | +1.31 | +3.28 | +0.0078 | −0.0193 | −0.0115 |
| 09.1.5 | Audiovisual repairs | 0.131 | +0.11 | +0.11 | 0.00 | 0.0000 | 0.0000 | 0.0000 |
| 09.2.1/2/3 | Major recreational durables and repairs | 8.189 | +0.23 | +0.23 | 0.00 | +0.0018 | 0.0000 | +0.0018 |
| 09.3.1 | Games, toys and hobbies | 9.206 | +1.27 | +1.27 | −0.36 | +0.0123 | +0.0035 | +0.0157 |
| 09.3.2 | Sport and camping equipment | 8.153 | +0.18 | +0.18 | −1.66 | +0.0015 | +0.0147 | +0.0162 |
| 09.3.3 | Plants and flowers | 5.299 | +0.02 | +0.02 | −0.39 | +0.0001 | +0.0022 | +0.0023 |
| 09.3.4/5 | Pets and related products and services | 14.375 | +0.37 | +0.37 | +0.48 | +0.0055 | −0.0068 | −0.0012 |
| 09.4.1 | Recreation and sport services | 14.321 | +0.02 | +0.02 | +0.13 | +0.0003 | −0.0019 | −0.0016 |
| 09.4.2 | Cultural services | 28.603 | −0.13 | −0.13 | −0.70 | −0.0040 | +0.0183 | +0.0143 |
| 09.5.1 | Books | 3.103 | −0.41 | −0.41 | +1.88 | −0.0013 | −0.0057 | −0.0070 |
| 09.5.2 | Newspapers and periodicals | 3.272 | +0.66 | +0.66 | −0.05 | +0.0023 | +0.0002 | +0.0025 |
| 09.5.3/4 | Other print and stationery | 4.669 | +0.67 | +0.67 | +0.67 | +0.0031 | −0.0036 | −0.0005 |
| 09.6 | Package holidays | 37.071 | +0.18 | +0.16 | +0.06 | +0.0058 | −0.0025 | +0.0034 |
| 10 | Education | 34.247 | 0.00 | 0.00 | 0.00 | 0.0000 | 0.0000 | 0.0000 |
| 11.1.1 | Restaurants and cafés | 106.756 | +0.27 | +0.27 | +0.33 | +0.0295 | −0.0367 | −0.0072 |
| 11.1.2 | Canteens | 3.290 | −0.27 | −0.27 | +0.09 | −0.0009 | −0.0003 | −0.0012 |
| 11.2 | Accommodation | 28.581 | +0.13 | +0.13 | −2.16 | +0.0040 | +0.0640 | +0.0680 |
| 12.1.1 | Hairdressing and grooming | 7.683 | +0.18 | +0.18 | +0.28 | +0.0014 | −0.0020 | −0.0006 |
| 12.1.2/3 | Personal care products and appliances | 21.071 | −0.28 | −0.28 | −0.85 | −0.0060 | +0.0200 | +0.0139 |
| 12.3.1 | Jewellery, clocks and watches | 7.999 | +0.50 | +0.50 | +1.14 | +0.0042 | −0.0106 | −0.0064 |
| 12.3.2 | Other personal effects | 3.337 | +0.79 | +0.79 | −0.58 | +0.0026 | +0.0020 | +0.0046 |
| 12.4 | Social protection | 15.129 | +0.30 | +0.30 | +0.27 | +0.0046 | −0.0044 | +0.0002 |
| 12.5.2 | Home contents insurance | 0.819 | −0.27 | −0.27 | −3.90 | −0.0002 | +0.0030 | +0.0028 |
| 12.5.3/5 | Health and other insurance | 4.064 | +0.04 | +0.04 | 0.00 | +0.0002 | 0.0000 | +0.0002 |
| 12.5.4 | Transport insurance | 2.240 | +0.05 | +0.05 | −0.77 | +0.0001 | +0.0020 | +0.0022 |
| 12.6.2 | Financial services | 14.307 | −0.05 | −0.05 | +0.11 | −0.0007 | −0.0018 | −0.0024 |
| 12.7 | Other services | 18.238 | +0.11 | +0.11 | 0.00 | +0.0022 | 0.0000 | +0.0022 |
| — | Link and precision | — | — | — | — | — | — | +0.0505 |
| — | **All items** | 1,000 | — | — | — | +0.0006 | +0.2205 | +0.2716 |

<!-- end classes -->

</details>

## Did the proxies beat the best benchmark?

Each row forecasts one step ahead from the previous release cycle. Dates below refer to the **end of the reference period**. Development covers January 2012 to December 2023. The single holdout begins in January 2024 and ends in September 2026 for pay and unemployment, October for CPI, claimants and payrolls. Sparse payroll tests use the incoming flash month for the revision. The [frozen grid](candidates.csv) has 16 primary models, eight secondary specifications, three diagnostics and 59 benchmark rows.

- **Benchmark choice.** Last repeats the previous target. AR(1) uses up to 180 prior months. Lag 12 repeats the same month last year for monthly rates and count changes, including revisions. Basket uses each CPI class’s prior 15 same-month means without proxies. Carry holds the incoming pay rate at the previous month’s y/y. Zero leaves the payroll change unrevised. Each comparison uses the lowest RMSE among eligible benchmarks on the same dates. Identifying that winner requires hindsight.
- **Decision rule.** EDGE requires a full set of benchmarks, strictly lower holdout RMSE and two-sided Diebold–Mariano p below 0.10 against that winner. WATCH means an RMSE win with weaker statistical support. NO EDGE applies otherwise. Fewer than 24 observations is thin regardless of label. No alternative replaces the registered primary. Tests use squared-error differentials, three Bartlett calendar lags, the one-step Harvey–Leybourne–Newbold adjustment and a Student t reference. Positive DM favours the model. Small samples and benchmark selection complicate inference.
- **Direction.** A hit means correctly calling down, flat or up against the prior released value at reporting precision. Forecasts are continuous for RMSE and MAE. Bias is forecast minus outcome. The full [scores](scores.csv) include unrounded hit rates, lag-zero and lag-six p-values, development winners and matched seasonal comparisons. Tests concern forecast accuracy relative to simple models. The calendar surprise is untested.
- **Intervals.** For each origin, take absolute errors on up to 60 earlier observations excluding May 2020 to December 2021. Use the order statistic at ceiling of 0.68 × (n + 1), with at least 24 observations. Nominal coverage varies. Headline y/y covered 64 of 120 eligible development prints and 31 of 34 holdout prints. The current ±0.299pp reflects older volatile months. The two PAYE scenario bands instead assume independent regional-trend and flash noise. They use a 25.75k underlying error scale and recent revision dispersion, giving ±34.57k for flash and ±17.29k for revision.

### Results on the untouched period

The first two tables give paired RMSE and raw p. Here MAE and direction compare the same model and benchmark. **Wins after deletion** counts how often the model still has lower RMSE when a single month is removed and the best comparator reselected. Coverage uses only bands available before the corresponding print.

<!-- begin test -->

| Target | MAE M / B | Hit M / B | Bias | Coverage | DM | BH q | Wins after deletion |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Regular pay · whole, 3m | 0.098 / 0.108 | 72.7% / 60.6% | 0.034 | 72.7% | 0.93 | 0.488 | 33/33 |
| Regular pay · whole, Oct | 0.163 / 0.236 | 66.7% / 24.2% | 0.009 | 75.8% | 1.40 | 0.331 | 33/33 |
| Regular pay · private, 3m | 0.086 / 0.098 | 90.9% / 78.8% | 0.017 | 75.8% | 1.32 | 0.352 | 33/33 |
| Regular pay · private, Oct | 0.165 / 0.255 | 66.7% / 30.3% | 0.015 | 78.8% | 1.43 | 0.331 | 33/33 |
| Unemployment · 3m | 0.089 / 0.091 | 45.5% / 36.4% | −0.019 | 75.8% | 0.43 | 0.718 | 33/33 |
| PAYE · Nov flash (k) | 24.92 / 30.00 | 72.4% / 55.2% | 9.68 | — | 2.58 | 0.176 | 29/29 |
| PAYE · Oct revision (k) | 14.52 / 14.21 | 80.0% / 90.0% | 3.61 | — | 0.41 | 0.718 | 8/10 |
| Claimant change · Nov (k) | 15.15 / 16.64 | 55.9% / 58.8% | −6.61 | 70.6% | 0.98 | 0.477 | 34/34 |
| Headline y/y | 0.139 / 0.172 | 67.6% / 58.8% | 0.006 | 91.2% | 2.90 | 0.176 | 34/34 |
| Headline m/m | 0.131 / 0.162 | 91.2% / 79.4% | 0.009 | 91.2% | 2.28 | 0.176 | 34/34 |
| Core y/y | 0.151 / 0.153 | 67.6% / 67.6% | −0.011 | 91.2% | 0.80 | 0.555 | 34/34 |
| Core m/m | 0.137 / 0.139 | 79.4% / 79.4% | −0.016 | 91.2% | 1.05 | 0.451 | 34/34 |
| Services y/y | 0.223 / 0.232 | 67.6% / 67.6% | −0.037 | 85.3% | 1.09 | 0.448 | 34/34 |
| Services m/m | 0.206 / 0.214 | 82.4% / 82.4% | −0.038 | 85.3% | 1.09 | 0.448 | 34/34 |
| Goods y/y | 0.168 / 0.288 | 85.3% / 73.5% | 0.052 | 91.2% | 2.09 | 0.176 | 34/34 |
| Goods m/m | 0.164 / 0.298 | 82.4% / 70.6% | 0.051 | 88.2% | 2.14 | 0.176 | 34/34 |

<!-- end test -->

- Annual headline RMSE fell **18.3%** against the basket. The best single month for the comparison was October 2024, but the lead survives every one-month deletion. DM p is 0.0167, 0.0066 and 0.0079 at zero, three and six lags. The gain in goods y/y is 43.7%. Core and services y/y improve by only 1.8% and 3.1%, with unchanged directional hit rates.
- Among primary release targets with a [pre-2024 benchmark winner](development_lock.json), the winners changed only for the two single-month pay rates and the flash. For those three the development winner was Last. Its holdout RMSE was 0.327pp for whole pay, 0.362pp for private and 43.92k for flash, with respective model p-values of 0.117, 0.108 and 0.025. No payroll revision winner existed before 2024. The flash’s development sample had only 12 adjacent observations and one lag-12 match.
- Across the 27 non-benchmark tests, eight earn raw EDGE including three secondary specifications. The two annual and two monthly headline/goods results overlap materially. Adjusted q-values use the entire non-benchmark family. Treat each label as a comparison to its own benchmark.

### How much depends on tariff resets?

RMSE in pp, model / seasonal basket. The first two columns partition the holdout into January, April, July and October versus the other months. The last two pool prior Novembers from 2012 to 2025, with and without November 2020 and November 2021. These are descriptive subsets. [All CPI slices](cpi_slices.csv) also report the best comparator within each subset and the monthly results.

<!-- begin slices -->

| Target | Reset months (12) | Other months (22) | Nov only (14) | Nov ex (12) |
| --- | ---: | ---: | ---: | ---: |
| Headline y/y | 0.211 / 0.275 | 0.159 / 0.182 | 0.260 / 0.303 | 0.231 / 0.252 |
| Core y/y | 0.268 / 0.281 | 0.167 / 0.163 | 0.221 / 0.214 | 0.215 / 0.206 |
| Services y/y | 0.451 / 0.460 | 0.206 / 0.220 | 0.105 / 0.089 | 0.112 / 0.095 |
| Goods y/y | 0.171 / 0.476 | 0.224 / 0.292 | 0.364 / 0.458 | 0.298 / 0.351 |

<!-- end slices -->

The 12 reset months generate **68.5%** of the holdout reduction in headline annual squared error, 0.372 of 0.543 pp². November belongs to the other 22 months, where headline MAE improves from 0.146pp to 0.130pp. Core loses to the seasonal basket in that subset. In prior Novembers both core and services lose, including after removing the two pandemic Novembers.

### Full rolling history and exclusion check

RMSE and raw p against the best benchmark in each column. **Ex** omits May 2020 through December 2021 from scoring. Those observations remain in the information set after publication. This leaves the holdout unchanged. The direct PAYE tests begin only in December 2023 for flash and October 2025 for revisions on dates with all benchmarks.

<!-- begin history -->

| Target | n | Best | Full M / B | p | n ex | Best ex | Ex M / B | p ex |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Regular pay · whole, 3m | 177 | Carry | 0.162 / 0.185 | 0.1673 | 157 | Carry | 0.147 / 0.165 | 0.0169 |
| Regular pay · whole, Oct | 177 | Last | 0.381 / 0.473 | 0.1227 | 157 | Last | 0.306 / 0.406 | &lt;0.0001 |
| Regular pay · private, 3m | 177 | Carry | 0.165 / 0.189 | 0.3535 | 157 | Carry | 0.134 / 0.155 | 0.0008 |
| Regular pay · private, Oct | 177 | Last | 0.477 / 0.576 | 0.2731 | 157 | Last | 0.371 / 0.464 | &lt;0.0001 |
| Unemployment · 3m | 177 | Last | 0.109 / 0.115 | 0.0647 | 157 | Last | 0.106 / 0.110 | 0.2791 |
| PAYE · Nov flash (k) | 30 | AR(1) | 31.27 / 38.12 | 0.0176 | 30 | AR(1) | 31.27 / 38.12 | 0.0176 |
| PAYE · Oct revision (k) | 10 | Zero | 16.42 / 17.81 | 0.6912 | 10 | Zero | 16.42 / 17.81 | 0.6912 |
| Claimant change · Nov (k) | 178 | AR(1) | 76.36 / 76.13 | 0.9535 | 158 | AR(1) | 69.03 / 69.43 | 0.2503 |
| Headline y/y | 178 | Basket | 0.256 / 0.359 | 0.0697 | 158 | Basket | 0.241 / 0.350 | 0.1009 |
| Headline m/m | 178 | Basket | 0.237 / 0.336 | 0.0707 | 158 | Basket | 0.223 / 0.328 | 0.1014 |
| Core y/y | 178 | Basket | 0.262 / 0.266 | 0.0146 | 158 | Basket | 0.240 / 0.245 | 0.0131 |
| Core m/m | 178 | Basket | 0.253 / 0.257 | 0.0113 | 158 | Basket | 0.228 / 0.233 | 0.0107 |
| Services y/y | 178 | Basket | 0.304 / 0.313 | 0.0012 | 158 | Basket | 0.294 / 0.304 | 0.0014 |
| Services m/m | 178 | Basket | 0.292 / 0.301 | 0.0013 | 158 | Basket | 0.280 / 0.290 | 0.0017 |
| Goods y/y | 178 | Basket | 0.335 / 0.553 | 0.0378 | 158 | Basket | 0.314 / 0.546 | 0.0565 |
| Goods m/m | 178 | Basket | 0.315 / 0.518 | 0.0267 | 158 | Basket | 0.294 / 0.508 | 0.0438 |

<!-- end history -->

The full-history headline p moves from 0.0697 to 0.1009 after the exclusion despite a lower RMSE in both samples. Claims lose narrowly on the full history. The specified exclusion retains the initial spring 2020 shock. The payroll sample is too short for this check to distinguish regimes.

<details>
<summary>Secondary CPI forecasts and revised-history diagnostics</summary>

The trend variant adds half of the difference between recent and longer-run average monthly inflation to classes without a proxy. The −7.7k October PAYE diagnostic uses regional trends alone. Accounting for the flash and expected revision gives the −16.8k revised change. The latest-pay diagnostics reuse the pay projection against the 17 November LMS vintage. Each secondary or diagnostic row has the same number of holdout observations as its primary series except for the revised PAYE proxy, which has 33. The [live grid](variants.csv) includes all benchmark forecasts and [scores.csv](scores.csv) includes every specification on all five samples.

<!-- begin other -->

| Target | Variant | Now | Best | RMSE M / B | MAE | Hit | DM p | Label |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Headline y/y | `drivers_trend` | 3.86 | Basket | 0.185 / 0.219 | 0.144 | 64.7% | 0.0521 | EDGE |
| Headline m/m | `drivers_trend` | −0.007 | Basket | 0.176 / 0.203 | 0.137 | 88.2% | 0.1312 | WATCH |
| Core y/y | `drivers_trend` | 3.08 | Basket | 0.210 / 0.212 | 0.156 | 64.7% | 0.7861 | WATCH |
| Core m/m | `drivers_trend` | +0.068 | Basket | 0.202 / 0.205 | 0.140 | 79.4% | 0.6805 | WATCH |
| Services y/y | `drivers_trend` | 3.94 | Basket | 0.314 / 0.325 | 0.220 | 67.6% | 0.5149 | WATCH |
| Services m/m | `drivers_trend` | −0.009 | Basket | 0.297 / 0.308 | 0.202 | 82.4% | 0.5126 | WATCH |
| Goods y/y | `drivers_trend` | 3.66 | Basket | 0.211 / 0.368 | 0.169 | 85.3% | 0.0461 | EDGE |
| Goods m/m | `drivers_trend` | −0.004 | Basket | 0.215 / 0.374 | 0.166 | 82.4% | 0.0419 | EDGE |
| Revised PAYE proxy (k) | `RG6` | −7.7 | Last | 16.50 / 20.11 | 13.43 | 72.7% | 0.1103 | WATCH |
| Latest whole pay, 3m | `pay_bridge` | 3.43 | Carry | 0.084 / 0.121 | 0.069 | 75.8% | 0.1429 | WATCH |
| Latest private pay, 3m | `pay_bridge` | 3.06 | Carry | 0.072 / 0.120 | 0.055 | 84.8% | 0.1322 | WATCH |

<!-- end other -->

</details>

## Data limits and vintage bias

The exercise is **partly pseudo-real-time**. Date filters protect publication lags. They cannot remove historical revisions inside a single later file. The [input manifest](manifest.json) pins all 76 required downloads, including the staging README. The 17 November LMS and 18 November MM23 are the latest staged releases. MM22 PPI stops in January 2025 and is excluded.

**Regular pay.** The first-print proxies cover 161 whole-economy months and 42 private months. The whole series covers all 33 holdout windows. [Contemporaneous Bank readings](code/boe_private.csv) and five dated private-pay extracts cover 21 of 33. The other 12 use revised LMS. Single-month growth and sector pay levels come from one LMS vintage. An independent calendar differs on 11 of 37 overlapping whole-pay observations, only one in the holdout (May 2024). The Bank and the dated private extracts agree on all three overlaps. Later corrections in calendar archives remain possible.

<!-- begin revisions -->

| Matched sample | n | First RMSE | Latest RMSE | Apparent cut | Mean rev. | RMS rev. | Illustrative scale |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Regular pay · whole, 3m | 33 | 0.129 | 0.084 | 35.0% | +0.027 | 0.106 | 0.135 |
| Regular pay · private, 3m | 21 | 0.140 | 0.069 | 50.9% | +0.029 | 0.123 | 0.141 |

<!-- end revisions -->

These [matched comparisons](wage_slices.csv) hold the pay forecast fixed. Mean and RMS revisions are latest minus early in pp. The last column illustrates √(latest RMSE² + RMS revision²) assuming the mean product of the latest forecast error and revision is zero. It is a scale estimate. It cannot correct for leakage through predictors or establish the true revision covariance. The apparent improvements of 35% and 51% show why the all-latest numbers would overstate precision.

**Unemployment and claimants.** Retrospective calendar actuals proxy initial releases. MGSC and MGRZ are dated by the middle of their three-month windows. Vacancies become available one publication cycle ahead of the corresponding LFS end month. The model uses experimental stocks in the August–November 2023 interruption, then returns to the LFS. It uses the available earlier stock panels for the August–October 2026 publications. Reweighting, seasonal factors and survey breaks remain in other revised regressors. Over January 2012 to June 2023 the LMS unemployment rate minus the calendar print averaged +0.026pp with RMS 0.090pp. Subsequent calendar priors for claimant changes averaged 5.82k below initial reports with RMS 21.91k. Both are large beside the holdout gains. [Revision diagnostics](revisions.json) include differences of gaps and pay comparisons.

**PAYE coverage.** In [variants.csv](variants.csv) the revision uses November, the incoming flash month. In [nowcast.json](nowcast.json) it uses October, the month revised. The staged LMS lacks the required national flash and second monthly changes. The public archives contain 45 flash observations from December 2022 and 23 estimated revisions from October 2024, with gaps. The previous field in one early calendar repeated the preceding flash in all 20 comparable releases. Those observations supply no revision information. The later calendar pairs may still contain corrections. [October](https://github.com/PolicyEngine/uk-growth-with-ai/blob/33361dcaee33d2c8e58649de731616447616f5d7/analysis/story/raw/ons_labour_market_october2026.html) and [November](https://github.com/PolicyEngine/uk-growth-with-ai/blob/33361dcaee33d2c8e58649de731616447616f5d7/analysis/story/raw/ons_labour_market_november2026.html) 2026 bulletin archives agree with the corresponding payroll changes to 1k.

- Requiring every benchmark, including lag 12, leaves 29 flash and **10 revision** observations in holdout. Revision MAE and hit rate both lose to zero. On all adjacent holdout pairs, flash RMSE is 31.32k versus 38.14k (30, p = 0.018) and revision is 18.34k versus 26.86k (21, p = 0.138). AR(1) falls back to persistence three times for flash in development and three times for revisions on the broader adjacent panel. No fallback enters either primary holdout comparison.
- Only seven flash readings and six revisions come from successive 2026 workbook extracts or chart snapshots. With an adjacent prior from that sequence, flash RMSE is 17.34k versus 32.47k (six months, p = 0.134), while revision RMSE is **13.97k versus 13.45k** (five months). Regional predictors come from a single later vintage. Their revision bias cannot be isolated here. [PAYE comparisons](paye_slices.csv) keep all three samples separate.

**CPI.** All 144 pre-2024 annual headline and core rates agree with archived actuals to publication precision. This does not validate every historical weight or component. Use prior-year weights in January and February to avoid a potentially unpublished update, then current-year MM23 weights from March. The tariff ledger uses comparable GB consumption and applies the Energy Price Guarantee when binding. Electricity and gas can diverge. The monthly collection day, store mix, local holiday dates and booking windows are approximations. [The Bank’s April report](https://www.bankofengland.co.uk/monetary-policy-report/2026/april-2026) discusses advance price collection for travel. Weekly DESNZ data and effective policy terms are retrospective copies.

Varying each one-decimal index independently by ±0.05 in opposing directions gives the following mechanical bounds, holding the forecast monthly move fixed. The endpoints are **separate** from the 68% band. Published annual rates contain information beyond these rounded indices.

<!-- begin anchors -->

| Basket | Oct y/y % | Oct 26 index | Nov 25 index | Call % | Low % | High % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Headline y/y | 3.6 | 144.9 | 139.5 | 3.872 | 3.799 | 3.945 |
| Core y/y | 2.8 | 140.4 | 136.3 | 3.081 | 3.006 | 3.155 |
| Services y/y | 3.7 | 150.1 | 144.4 | 3.931 | 3.860 | 4.001 |
| Goods y/y | 3.5 | 138.6 | 133.7 | 3.684 | 3.608 | 3.760 |

<!-- end anchors -->

## Sources wanted

- Direct ONS, HMRC, Ofgem and GOV.UK releases were outside the permitted host set. The priorities are original LMS and earnings files for each release, claimant count and Universal Credit flow vintages, and every first and second PAYE RTI Table 1 and contemporaneous regional Table 7. These would replace retrospective calendars and single-vintage predictors.
- For CPI, historical unrounded indices and first-published weights at both annual links, the actual dates and price samples for forecourts and travel, vintage DESNZ releases, dated Ofgem unit rates, full duty and relief schedules and a current PPI file would improve attribution.
- FRED/ALFRED UK unemployment retrieval returned HTTP 503. A broader OECD query returned HTTP 403 and the available registered-unemployment level did not supply the required claimant change. Some Bank pages returned HTTP 403. Only accessible dated reports or pinned public archives are cited. A time-stamped historical consensus panel would be needed to test poll surprises.

## Audit trail

[Design and grid committed](https://github.com/mayank201181/Claudemacrotrades/commit/75793441b8b5f5502698130b1a942fc4b8de1ff1) at 16:28:05 UTC, [programs committed](https://github.com/mayank201181/Claudemacrotrades/commit/b667df18c50491ed79db51fff9b65f06c24159f3) at 16:28:53 and [development locked](https://github.com/mayank201181/Claudemacrotrades/commit/3fd15a9d1f262a2886da4cebeb996f270cb9f1de) at 16:29:47 on 14 December. The [receipt](receipt.json) records one holdout pass starting 16:31:58 UTC. All subsequent reporting uses saved output. An independent implementation reconstructed 10,933 numeric development forecasts and 11 unavailable seasonal payroll forecasts. An independent loss calculation verified all 430 score rows. [Checks](checks.csv) record the three failed evidence conditions explicitly. [Reproduction instructions](code/README.md) cover the pinned public inputs, code, scratch ledgers and report.
