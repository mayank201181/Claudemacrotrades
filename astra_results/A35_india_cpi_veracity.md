# India CPI — what the A30 OECD feed contains

The production request selects OECD.SDD.STES:DSD_KEI@DF_KEI(4.0), monthly India consumer prices (CP), growth rate (GR), ACTIVITY=_Z, ADJUSTMENT=_Z. TRANSFORMATION=GY is the year-on-year rate and G1 is the one-month rate. The rows report no seasonal-adjustment flag beyond _Z (‘not applicable’). BASE_PER is blank and UNIT_MULT is zero. The response does not name the Indian statistical producer. [Exact A30 request](https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_KEI@DF_KEI,/USA+EA+GBR+JPN+CAN+AUS+NZL+CHE+CHN+KOR+TWN+IND+IDN+PHL+MYS+SGP+THA+BRA+MEX+ZAF.M+Q.CP.GR._Z._Z.G1+GY?format=csvfile)

| A30 line | OECD latest | Industrial Workers observations compared | All-period largest difference (pp) | Latest twelve largest difference (pp) | Combined observations compared (current base) | Largest OECD minus Combined (absolute pp) |
|---|---|---:|---:|---:|---:|---:|
| cpi_yoy | 2026-09-30 | 61 from 2021-09-30 | 2.66454e-14 | 2.30926e-14 | 9 | 1.0309 |
| cpi_mom | 2026-09-30 | 72 from 2020-10-31 | 4.39648e-14 | 2.26485e-14 | 20 | 0.29973 |

The OECD values reproduce the Labour Bureau’s All-India CPI for Industrial Workers in the recent overlap. For 2026-09-30, OECD reports 5.56687% y/y, the Industrial Workers index gives 5.56687%, and MoSPI’s national Combined print is 5.54%. In 2026-10-31, the Combined release reached 6.09%. The Labour Bureau index covers industrial-worker households. The MoSPI headline covers rural and urban households combined. Reading the OECD flow label as India’s national headline therefore misidentifies the recent observations. The agreement is direct numerical evidence, independent of any unlocated OECD series-specific source note. It does not prove which provider supplied every historical vintage.

Calculation uses the Labour Bureau’s same-base monthly index divided by its lagged value, with no rounding or seasonal adjustment. It uses separately published MoSPI year-on-year inflation and same-base ratios for monthly inflation. [Industrial Workers published table](https://labourbureau.gov.in/all-india-index) · [Labour Bureau scope](https://labourbureau.gov.in/consumer-price-index-numbers-for-industrial-workers) · [MoSPI API](https://api.mospi.gov.in/api/cpi/getCPIData?base_year=2024&series=Current&limit=100&sector_code=3&division_code=0&state_code=1) · [MoSPI October release](https://mospi.gov.in/uploads/latestReleases/latest_release_1794478693814_7c90e80f-9e64-4aa4-b44a-1dc727b0fed9_Press_Release_of_CPI_for_October_2026_.pdf)

The OECD G20 inflation methodology identifies MoSPI’s total national CPI as the Indian input for its G20 aggregate. That document covers a different product and cannot establish the supplier of KEI’s India CP rows. [G20 methodology](https://www.oecd.org/content/dam/oecd/en/data/methods/CPI-G20-methodology.pdf)

Replace both A30 targets with MoSPI All India Combined using within-base inflation calculations and the official series transition. Preserve the old OECD/IW-equivalent series only under its own population label. The CSV provides period-by-period evidence.

Archived inputs: raw/a35_aggregator/9da287d18a60e2a292bd19ec63b1ad8c40a295e048d562df7e393bf53e4bf273.body, raw/debt/2e9ffb347f9c9d26bc8b37.bin.gz, raw/apac/9d4fd27a00610705663b.xz. Rebuild with scripts/india_aggregator_veracity.py.
