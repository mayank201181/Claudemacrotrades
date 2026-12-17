# C08 chart index

**DESCRIPTIVE** · [Definitions](../definitions.md) · [Counts and matches](event_index.csv) · [FX grid](https://github.com/mayank201181/Claudemacrotrades/blob/7c3de0b6c46bb976bfeaf8e756c1f8fcdc164cfe/research/c08/fx_regime_corr.csv)

## Joint hit rates

[Offline viewer](joint/paths.html) · [Study](../study.md#joint-hit-rate-vs-rho-where-they-disagree) · [Table guide](../README.md#joint-tables)

Download the HTML file and open it in a browser. Choose a quote and turn, enter a path ID, inspect the group mean or select a dated event. The event CSV contains monthly counts and recognition dates. Each matched path refers to the full group.

| Selected example | Mean and placebo | Individual paths and median |
|---|---|---|
| USDJPY down with NKY down into SPX stabilisations | [Excess led](joint/correl.png) | [Dated turns](joint/events_2731.png) |
| AUDJPY up with gold up into second RBA hikes | [Legs only](joint/legs.png) | [Dated turns](joint/events_20324.png) |

## FX regimes

Both frequencies appear in each image. Left halves show raw changes and right halves the Forbes–Rigobon adjustment.

- [Asset managers · above the 90th percentile](regimes/am_long90.png)
- [Asset managers · six weeks after long unwind starts](regimes/am_long_exit.png)
- [Asset managers · below the 10th percentile](regimes/am_short10.png)
- [Asset managers · six weeks after short unwind starts](regimes/am_short_exit.png)
- [Absolute FX move greater than two standard deviations](regimes/big_move.png)
- [December · final two weeks](regimes/dec_last14.png)
- [Dollar · down](regimes/dollar_down.png)
- [Dollar · up](regimes/dollar_up.png)
- [Fed · cutting](regimes/fed_cutting.png)
- [Fed · hiking](regimes/fed_hiking.png)
- [Fed · latest meeting unchanged](regimes/fed_hold.png)
- [OECD growth · down](regimes/growth_oecd_down.png)
- [OECD growth · up](regimes/growth_oecd_up.png)
- [US growth · down](regimes/growth_us_down.png)
- [US growth · up](regimes/growth_us_up.png)
- [Inflation · down](regimes/inflation_down.png)
- [Inflation · up](regimes/inflation_up.png)
- [DTCC implied volatility above its 80th percentile](regimes/iv_hi.png)
- [DTCC implied volatility at or below its 80th percentile](regimes/iv_lo.png)
- [January · first week](regimes/jan_first7.png)
- [Leveraged funds · above the 90th percentile](regimes/lev_long90.png)
- [Leveraged funds · six weeks after long unwind starts](regimes/lev_long_exit.png)
- [Leveraged funds · below the 10th percentile](regimes/lev_short10.png)
- [Leveraged funds · six weeks after short unwind starts](regimes/lev_short_exit.png)
- [Local central bank · cutting](regimes/local_cutting.png)
- [Local equity index · at least 10% below the high](regimes/local_dd.png)
- [Local central bank · hiking](regimes/local_hiking.png)
- [Local equity index · after stabilisation with crowded USD](regimes/local_joint.png)
- [Local central bank · pause](regimes/local_pause.png)
- [Local equity index · first month after stabilisation](regimes/local_stab1.png)
- [Local equity index · second month after stabilisation](regimes/local_stab2.png)
- [March](regimes/march.png)
- [March · final three sessions](regimes/march_last3.png)
- [First two sessions of the month](regimes/month_first2.png)
- [Last three sessions of the month](regimes/month_last3.png)
- [Non-commercial · above the 90th percentile](regimes/nc_long90.png)
- [Non-commercial · six weeks after long unwind starts](regimes/nc_long_exit.png)
- [Non-commercial · below the 10th percentile](regimes/nc_short10.png)
- [Non-commercial · six weeks after short unwind starts](regimes/nc_short_exit.png)
- [Last three sessions of the quarter](regimes/quarter_last3.png)
- [Realized FX volatility above its 80th percentile](regimes/rv_hi.png)
- [Realized FX volatility at or below its 80th percentile](regimes/rv_lo.png)
- [S&P 500 · at least 10% below the high](regimes/sp_dd.png)
- [S&P 500 · after stabilisation with crowded USD](regimes/sp_joint.png)
- [S&P 500 · first month after stabilisation](regimes/sp_stab1.png)
- [S&P 500 · second month after stabilisation](regimes/sp_stab2.png)
- [US tax deadline](regimes/us_tax.png)
- [VIX above its one-year median](regimes/vix_above.png)
- [VIX below its one-year median](regimes/vix_below.png)
- [VIX above its trailing 80th percentile](regimes/vix_hi.png)
- [VIX at or below its trailing 80th percentile](regimes/vix_lo.png)

## Event-time profiles

Each link gives the number of distinct complete event months. Each direction has its own median. A missing link means fewer than five complete months.

### AUS

| Series | Policy | Equity 15% | Equity 10% | FX | Macro |
|---|---:|---:|---:|---:|---:|
| CLI_AUS | [52](events/AUS/CLI_AUS_policy.png) | [26](events/AUS/CLI_AUS_equity15.png) | [51](events/AUS/CLI_AUS_equity10.png) | [37](events/AUS/CLI_AUS_fx.png) | [42](events/AUS/CLI_AUS_macro.png) |
| au_nsw_demand | [43](events/AUS/au_nsw_demand_policy.png) | [29](events/AUS/au_nsw_demand_equity15.png) | [54](events/AUS/au_nsw_demand_equity10.png) | [37](events/AUS/au_nsw_demand_fx.png) | [42](events/AUS/au_nsw_demand_macro.png) |
| copper_gold | [37](events/AUS/copper_gold_policy.png) | [25](events/AUS/copper_gold_equity15.png) | [49](events/AUS/copper_gold_equity10.png) | [37](events/AUS/copper_gold_fx.png) | [39](events/AUS/copper_gold_macro.png) |

### BRA

| Series | Policy | Equity 15% | Equity 10% | FX | Macro |
|---|---:|---:|---:|---:|---:|
| CLI_BRA | [73](events/BRA/CLI_BRA_policy.png) | [101](events/BRA/CLI_BRA_equity15.png) | [167](events/BRA/CLI_BRA_equity10.png) | — | [28](events/BRA/CLI_BRA_macro.png) |
| IP_BRA | [40](events/BRA/IP_BRA_policy.png) | [67](events/BRA/IP_BRA_equity15.png) | [115](events/BRA/IP_BRA_equity10.png) | — | [20](events/BRA/IP_BRA_macro.png) |

### CAN

| Series | Policy | Equity 15% | Equity 10% | FX | Macro |
|---|---:|---:|---:|---:|---:|
| CLI_CAN | [44](events/CAN/CLI_CAN_policy.png) | [52](events/CAN/CLI_CAN_equity15.png) | [93](events/CAN/CLI_CAN_equity10.png) | [22](events/CAN/CLI_CAN_fx.png) | [43](events/CAN/CLI_CAN_macro.png) |
| IP_CAN | [33](events/CAN/IP_CAN_policy.png) | [43](events/CAN/IP_CAN_equity15.png) | [75](events/CAN/IP_CAN_equity10.png) | [16](events/CAN/IP_CAN_fx.png) | [37](events/CAN/IP_CAN_macro.png) |
| indeed_ca | [7](events/CAN/indeed_ca_policy.png) | — | — | — | — |

### CHE

| Series | Policy | Equity 15% | Equity 10% | FX | Macro |
|---|---:|---:|---:|---:|---:|
| CLI_CHE | [16](events/CHE/CLI_CHE_policy.png) | [21](events/CHE/CLI_CHE_equity15.png) | [54](events/CHE/CLI_CHE_equity10.png) | [20](events/CHE/CLI_CHE_fx.png) | [14](events/CHE/CLI_CHE_macro.png) |

### CHL

| Series | Policy | Equity 15% | Equity 10% | FX | Macro |
|---|---:|---:|---:|---:|---:|
| CLI_CHL | [18](events/CHL/CLI_CHL_policy.png) | [17](events/CHL/CLI_CHL_equity15.png) | [28](events/CHL/CLI_CHL_equity10.png) | — | [11](events/CHL/CLI_CHL_macro.png) |
| IP_CHL | [35](events/CHL/IP_CHL_policy.png) | [17](events/CHL/IP_CHL_equity15.png) | [32](events/CHL/IP_CHL_equity10.png) | — | [8](events/CHL/IP_CHL_macro.png) |
| copper_gold | [45](events/CHL/copper_gold_policy.png) | [20](events/CHL/copper_gold_equity15.png) | [39](events/CHL/copper_gold_equity10.png) | — | [30](events/CHL/copper_gold_macro.png) |

### CHN

| Series | Policy | Equity 15% | Equity 10% | FX | Macro |
|---|---:|---:|---:|---:|---:|
| CLI_CHN | [39](events/CHN/CLI_CHN_policy.png) | [90](events/CHN/CLI_CHN_equity15.png) | [132](events/CHN/CLI_CHN_equity10.png) | [11](events/CHN/CLI_CHN_fx.png) | [30](events/CHN/CLI_CHN_macro.png) |
| IP_CHN | [9](events/CHN/IP_CHN_policy.png) | [17](events/CHN/IP_CHN_equity15.png) | [22](events/CHN/IP_CHN_equity10.png) | — | — |
| ORDERS_CHN | [16](events/CHN/ORDERS_CHN_policy.png) | [39](events/CHN/ORDERS_CHN_equity15.png) | [55](events/CHN/ORDERS_CHN_equity10.png) | [11](events/CHN/ORDERS_CHN_fx.png) | [30](events/CHN/ORDERS_CHN_macro.png) |
| PMI_CHN | [16](events/CHN/PMI_CHN_policy.png) | [39](events/CHN/PMI_CHN_equity15.png) | [55](events/CHN/PMI_CHN_equity10.png) | [11](events/CHN/PMI_CHN_fx.png) | [20](events/CHN/PMI_CHN_macro.png) |
| baltic | — | [7](events/CHN/baltic_equity15.png) | [10](events/CHN/baltic_equity10.png) | — | [5](events/CHN/baltic_macro.png) |
| copper_gold | [33](events/CHN/copper_gold_policy.png) | [75](events/CHN/copper_gold_equity15.png) | [112](events/CHN/copper_gold_equity10.png) | [11](events/CHN/copper_gold_fx.png) | [49](events/CHN/copper_gold_macro.png) |
| pw_cp_taiwan | — | — | [5](events/CHN/pw_cp_taiwan_equity10.png) | — | — |
| pw_exp_chn | — | — | [5](events/CHN/pw_exp_chn_equity10.png) | — | — |
| pw_imp_chn | — | — | [5](events/CHN/pw_imp_chn_equity10.png) | — | — |

### DEU

| Series | Policy | Equity 15% | Equity 10% | FX | Macro |
|---|---:|---:|---:|---:|---:|
| CLI_DEU | [90](events/DEU/CLI_DEU_policy.png) | [55](events/DEU/CLI_DEU_equity15.png) | [128](events/DEU/CLI_DEU_equity10.png) | [26](events/DEU/CLI_DEU_fx.png) | [47](events/DEU/CLI_DEU_macro.png) |
| IP_DEU | [96](events/DEU/IP_DEU_policy.png) | [61](events/DEU/IP_DEU_equity15.png) | [127](events/DEU/IP_DEU_equity10.png) | [24](events/DEU/IP_DEU_fx.png) | [33](events/DEU/IP_DEU_macro.png) |
| de_truck | [8](events/DEU/de_truck_policy.png) | [6](events/DEU/de_truck_equity15.png) | [12](events/DEU/de_truck_equity10.png) | [7](events/DEU/de_truck_fx.png) | [9](events/DEU/de_truck_macro.png) |
| indeed_de | [6](events/DEU/indeed_de_policy.png) | — | [6](events/DEU/indeed_de_equity10.png) | — | — |

### EMU

| Series | Policy | Equity 15% | Equity 10% | FX | Macro |
|---|---:|---:|---:|---:|---:|
| CLI_EMU | [21](events/EMU/CLI_EMU_policy.png) | [33](events/EMU/CLI_EMU_equity15.png) | [57](events/EMU/CLI_EMU_equity10.png) | [42](events/EMU/CLI_EMU_fx.png) | [18](events/EMU/CLI_EMU_macro.png) |
| IP_EMU | [30](events/EMU/IP_EMU_policy.png) | [23](events/EMU/IP_EMU_equity15.png) | [49](events/EMU/IP_EMU_equity10.png) | [40](events/EMU/IP_EMU_fx.png) | [15](events/EMU/IP_EMU_macro.png) |
| PMI_EMU | — | — | — | [5](events/EMU/PMI_EMU_fx.png) | — |

### ESP

| Series | Policy | Equity 15% | Equity 10% | FX | Macro |
|---|---:|---:|---:|---:|---:|
| CLI_ESP | [34](events/ESP/CLI_ESP_policy.png) | [68](events/ESP/CLI_ESP_equity15.png) | [114](events/ESP/CLI_ESP_equity10.png) | [26](events/ESP/CLI_ESP_fx.png) | [35](events/ESP/CLI_ESP_macro.png) |
| IP_ESP | [36](events/ESP/IP_ESP_policy.png) | [76](events/ESP/IP_ESP_equity15.png) | [116](events/ESP/IP_ESP_equity10.png) | [24](events/ESP/IP_ESP_fx.png) | [21](events/ESP/IP_ESP_macro.png) |

### FRA

| Series | Policy | Equity 15% | Equity 10% | FX | Macro |
|---|---:|---:|---:|---:|---:|
| CLI_FRA | [33](events/FRA/CLI_FRA_policy.png) | [59](events/FRA/CLI_FRA_equity15.png) | [113](events/FRA/CLI_FRA_equity10.png) | [26](events/FRA/CLI_FRA_fx.png) | [49](events/FRA/CLI_FRA_macro.png) |
| IP_FRA | [31](events/FRA/IP_FRA_policy.png) | [56](events/FRA/IP_FRA_equity15.png) | [101](events/FRA/IP_FRA_equity10.png) | [23](events/FRA/IP_FRA_fx.png) | [40](events/FRA/IP_FRA_macro.png) |
| indeed_fr | [6](events/FRA/indeed_fr_policy.png) | — | [7](events/FRA/indeed_fr_equity10.png) | — | — |

### GBR

| Series | Policy | Equity 15% | Equity 10% | FX | Macro |
|---|---:|---:|---:|---:|---:|
| CLI_GBR | [157](events/GBR/CLI_GBR_policy.png) | [46](events/GBR/CLI_GBR_equity15.png) | [94](events/GBR/CLI_GBR_equity10.png) | [24](events/GBR/CLI_GBR_fx.png) | [49](events/GBR/CLI_GBR_macro.png) |
| IP_GBR | [165](events/GBR/IP_GBR_policy.png) | [48](events/GBR/IP_GBR_equity15.png) | [94](events/GBR/IP_GBR_equity10.png) | [19](events/GBR/IP_GBR_fx.png) | [47](events/GBR/IP_GBR_macro.png) |
| PMI_GBR | [5](events/GBR/PMI_GBR_policy.png) | — | — | [5](events/GBR/PMI_GBR_fx.png) | [5](events/GBR/PMI_GBR_macro.png) |
| indeed_gb | — | — | — | — | [5](events/GBR/indeed_gb_macro.png) |

### HKG

| Series | Policy | Equity 15% | Equity 10% | FX | Macro |
|---|---:|---:|---:|---:|---:|
| hk_mainland | — | [17](events/HKG/hk_mainland_equity15.png) | [20](events/HKG/hk_mainland_equity10.png) | — | — |
| pw_exp_hkg | — | [6](events/HKG/pw_exp_hkg_equity15.png) | [6](events/HKG/pw_exp_hkg_equity10.png) | — | — |

### IDN

| Series | Policy | Equity 15% | Equity 10% | FX | Macro |
|---|---:|---:|---:|---:|---:|
| CLI_IDN | [43](events/IDN/CLI_IDN_policy.png) | [63](events/IDN/CLI_IDN_equity15.png) | [94](events/IDN/CLI_IDN_equity10.png) | — | [13](events/IDN/CLI_IDN_macro.png) |

### IND

| Series | Policy | Equity 15% | Equity 10% | FX | Macro |
|---|---:|---:|---:|---:|---:|
| CLI_IND | [42](events/IND/CLI_IND_policy.png) | [70](events/IND/CLI_IND_equity15.png) | [133](events/IND/CLI_IND_equity10.png) | — | [29](events/IND/CLI_IND_macro.png) |
| IP_IND | [39](events/IND/IP_IND_policy.png) | [60](events/IND/IP_IND_equity15.png) | [115](events/IND/IP_IND_equity10.png) | — | [18](events/IND/IP_IND_macro.png) |
| PMI_IND | — | — | — | — | [5](events/IND/PMI_IND_macro.png) |

### IRL

| Series | Policy | Equity 15% | Equity 10% | FX | Macro |
|---|---:|---:|---:|---:|---:|
| CLI_IRL | [19](events/IRL/CLI_IRL_policy.png) | — | — | [11](events/IRL/CLI_IRL_fx.png) | [17](events/IRL/CLI_IRL_macro.png) |
| IP_IRL | [15](events/IRL/IP_IRL_policy.png) | — | — | [12](events/IRL/IP_IRL_fx.png) | [13](events/IRL/IP_IRL_macro.png) |
| indeed_ie | [6](events/IRL/indeed_ie_policy.png) | — | — | — | — |

### ITA

| Series | Policy | Equity 15% | Equity 10% | FX | Macro |
|---|---:|---:|---:|---:|---:|
| CLI_ITA | [41](events/ITA/CLI_ITA_policy.png) | [68](events/ITA/CLI_ITA_equity15.png) | [114](events/ITA/CLI_ITA_equity10.png) | [26](events/ITA/CLI_ITA_fx.png) | [55](events/ITA/CLI_ITA_macro.png) |
| IP_ITA | [32](events/ITA/IP_ITA_policy.png) | [57](events/ITA/IP_ITA_equity15.png) | [93](events/ITA/IP_ITA_equity10.png) | [24](events/ITA/IP_ITA_fx.png) | [41](events/ITA/IP_ITA_macro.png) |

### JPN

| Series | Policy | Equity 15% | Equity 10% | FX | Macro |
|---|---:|---:|---:|---:|---:|
| CLI_JPN | [69](events/JPN/CLI_JPN_policy.png) | [132](events/JPN/CLI_JPN_equity15.png) | [213](events/JPN/CLI_JPN_equity10.png) | [29](events/JPN/CLI_JPN_fx.png) | [49](events/JPN/CLI_JPN_macro.png) |
| IP_JPN | [75](events/JPN/IP_JPN_policy.png) | [137](events/JPN/IP_JPN_equity15.png) | [217](events/JPN/IP_JPN_equity10.png) | [28](events/JPN/IP_JPN_fx.png) | [48](events/JPN/IP_JPN_macro.png) |

### KOR

| Series | Policy | Equity 15% | Equity 10% | FX | Macro |
|---|---:|---:|---:|---:|---:|
| CLI_KOR | [43](events/KOR/CLI_KOR_policy.png) | [85](events/KOR/CLI_KOR_equity15.png) | [125](events/KOR/CLI_KOR_equity10.png) | — | [29](events/KOR/CLI_KOR_macro.png) |
| IP_KOR | [47](events/KOR/IP_KOR_policy.png) | [73](events/KOR/IP_KOR_equity15.png) | [113](events/KOR/IP_KOR_equity10.png) | — | [22](events/KOR/IP_KOR_macro.png) |
| PMI_KOR | — | — | [7](events/KOR/PMI_KOR_equity10.png) | — | — |
| baltic | — | — | [5](events/KOR/baltic_equity10.png) | — | — |
| kr_exp10 | [8](events/KOR/kr_exp10_policy.png) | [8](events/KOR/kr_exp10_equity15.png) | [20](events/KOR/kr_exp10_equity10.png) | — | [9](events/KOR/kr_exp10_macro.png) |
| kr_exp20 | [8](events/KOR/kr_exp20_policy.png) | [8](events/KOR/kr_exp20_equity15.png) | [20](events/KOR/kr_exp20_equity10.png) | — | [9](events/KOR/kr_exp20_macro.png) |
| kr_exports | [47](events/KOR/kr_exports_policy.png) | [88](events/KOR/kr_exports_equity15.png) | [131](events/KOR/kr_exports_equity10.png) | — | [52](events/KOR/kr_exports_macro.png) |
| kr_imp10 | [8](events/KOR/kr_imp10_policy.png) | [8](events/KOR/kr_imp10_equity15.png) | [20](events/KOR/kr_imp10_equity10.png) | — | [9](events/KOR/kr_imp10_macro.png) |
| kr_imp20 | [8](events/KOR/kr_imp20_policy.png) | [8](events/KOR/kr_imp20_equity15.png) | [20](events/KOR/kr_imp20_equity10.png) | — | [9](events/KOR/kr_imp20_macro.png) |

### MEX

| Series | Policy | Equity 15% | Equity 10% | FX | Macro |
|---|---:|---:|---:|---:|---:|
| CLI_MEX | [18](events/MEX/CLI_MEX_policy.png) | [75](events/MEX/CLI_MEX_equity15.png) | [127](events/MEX/CLI_MEX_equity10.png) | — | [35](events/MEX/CLI_MEX_macro.png) |
| IP_MEX | [18](events/MEX/IP_MEX_policy.png) | [45](events/MEX/IP_MEX_equity15.png) | [86](events/MEX/IP_MEX_equity10.png) | — | [27](events/MEX/IP_MEX_macro.png) |

### MYS

| Series | Policy | Equity 15% | Equity 10% | FX | Macro |
|---|---:|---:|---:|---:|---:|
| IP_MYS | [13](events/MYS/IP_MYS_policy.png) | [9](events/MYS/IP_MYS_equity15.png) | [16](events/MYS/IP_MYS_equity10.png) | — | — |

### NLD

| Series | Policy | Equity 15% | Equity 10% | FX | Macro |
|---|---:|---:|---:|---:|---:|
| CLI_NLD | [25](events/NLD/CLI_NLD_policy.png) | [36](events/NLD/CLI_NLD_equity15.png) | [71](events/NLD/CLI_NLD_equity10.png) | [19](events/NLD/CLI_NLD_fx.png) | [20](events/NLD/CLI_NLD_macro.png) |
| IP_NLD | [25](events/NLD/IP_NLD_policy.png) | [32](events/NLD/IP_NLD_equity15.png) | [76](events/NLD/IP_NLD_equity10.png) | [23](events/NLD/IP_NLD_fx.png) | [10](events/NLD/IP_NLD_macro.png) |

### NOR

| Series | Policy | Equity 15% | Equity 10% | FX | Macro |
|---|---:|---:|---:|---:|---:|
| CLI_NOR | [28](events/NOR/CLI_NOR_policy.png) | [14](events/NOR/CLI_NOR_equity15.png) | [16](events/NOR/CLI_NOR_equity10.png) | — | [18](events/NOR/CLI_NOR_macro.png) |
| IP_NOR | [58](events/NOR/IP_NOR_policy.png) | [17](events/NOR/IP_NOR_equity15.png) | [24](events/NOR/IP_NOR_equity10.png) | — | [16](events/NOR/IP_NOR_macro.png) |

### NZL

| Series | Policy | Equity 15% | Equity 10% | FX | Macro |
|---|---:|---:|---:|---:|---:|
| CLI_NZL | [19](events/NZL/CLI_NZL_policy.png) | [8](events/NZL/CLI_NZL_equity15.png) | [20](events/NZL/CLI_NZL_equity10.png) | [6](events/NZL/CLI_NZL_fx.png) | [9](events/NZL/CLI_NZL_macro.png) |

### PHL

| Series | Policy | Equity 15% | Equity 10% | FX | Macro |
|---|---:|---:|---:|---:|---:|
| IP_PHL | [9](events/PHL/IP_PHL_policy.png) | [15](events/PHL/IP_PHL_equity15.png) | [24](events/PHL/IP_PHL_equity10.png) | — | — |

### SGP

| Series | Policy | Equity 15% | Equity 10% | FX | Macro |
|---|---:|---:|---:|---:|---:|
| IP_SGP | [21](events/SGP/IP_SGP_policy.png) | [20](events/SGP/IP_SGP_equity15.png) | [52](events/SGP/IP_SGP_equity10.png) | [22](events/SGP/IP_SGP_fx.png) | — |

### SWE

| Series | Policy | Equity 15% | Equity 10% | FX | Macro |
|---|---:|---:|---:|---:|---:|
| CLI_SWE | [25](events/SWE/CLI_SWE_policy.png) | [16](events/SWE/CLI_SWE_equity15.png) | [43](events/SWE/CLI_SWE_equity10.png) | — | [15](events/SWE/CLI_SWE_macro.png) |
| IP_SWE | [90](events/SWE/IP_SWE_policy.png) | [22](events/SWE/IP_SWE_equity15.png) | [53](events/SWE/IP_SWE_equity10.png) | — | [14](events/SWE/IP_SWE_macro.png) |

### THA

| Series | Policy | Equity 15% | Equity 10% | FX | Macro |
|---|---:|---:|---:|---:|---:|
| IP_THA | [10](events/THA/IP_THA_policy.png) | [12](events/THA/IP_THA_equity15.png) | [25](events/THA/IP_THA_equity10.png) | — | — |

### TWN

| Series | Policy | Equity 15% | Equity 10% | FX | Macro |
|---|---:|---:|---:|---:|---:|
| IP_TWN | [20](events/TWN/IP_TWN_policy.png) | [34](events/TWN/IP_TWN_equity15.png) | [52](events/TWN/IP_TWN_equity10.png) | — | [12](events/TWN/IP_TWN_macro.png) |
| PMI_TWN | [10](events/TWN/PMI_TWN_policy.png) | [21](events/TWN/PMI_TWN_equity15.png) | [29](events/TWN/PMI_TWN_equity10.png) | — | [9](events/TWN/PMI_TWN_macro.png) |
| tw_orders | [47](events/TWN/tw_orders_policy.png) | [103](events/TWN/tw_orders_equity15.png) | [140](events/TWN/tw_orders_equity10.png) | — | [26](events/TWN/tw_orders_macro.png) |

### USA

| Series | Policy | Equity 15% | Equity 10% | FX | Macro |
|---|---:|---:|---:|---:|---:|
| CLI_USA | [152](events/USA/CLI_USA_policy.png) | [111](events/USA/CLI_USA_equity15.png) | [231](events/USA/CLI_USA_equity10.png) | [72](events/USA/CLI_USA_fx.png) | [103](events/USA/CLI_USA_macro.png) |
| IP_USA | [146](events/USA/IP_USA_policy.png) | [183](events/USA/IP_USA_equity15.png) | [351](events/USA/IP_USA_equity10.png) | [72](events/USA/IP_USA_fx.png) | [104](events/USA/IP_USA_macro.png) |
| PMI_USA | [155](events/USA/PMI_USA_policy.png) | [125](events/USA/PMI_USA_equity15.png) | [262](events/USA/PMI_USA_equity10.png) | [76](events/USA/PMI_USA_fx.png) | [106](events/USA/PMI_USA_macro.png) |
| baa | [155](events/USA/baa_policy.png) | [123](events/USA/baa_equity15.png) | [254](events/USA/baa_equity10.png) | [76](events/USA/baa_fx.png) | [146](events/USA/baa_macro.png) |
| cap_goods | [44](events/USA/cap_goods_policy.png) | [78](events/USA/cap_goods_equity15.png) | [145](events/USA/cap_goods_equity10.png) | [40](events/USA/cap_goods_fx.png) | [70](events/USA/cap_goods_macro.png) |
| cass | [13](events/USA/cass_policy.png) | [17](events/USA/cass_equity15.png) | [36](events/USA/cass_equity10.png) | [9](events/USA/cass_fx.png) | [17](events/USA/cass_macro.png) |
| claims | [150](events/USA/claims_policy.png) | [111](events/USA/claims_equity15.png) | [221](events/USA/claims_equity10.png) | [74](events/USA/claims_fx.png) | [115](events/USA/claims_macro.png) |
| continuing | [150](events/USA/continuing_policy.png) | [111](events/USA/continuing_equity15.png) | [221](events/USA/continuing_equity10.png) | [74](events/USA/continuing_fx.png) | [115](events/USA/continuing_macro.png) |
| copper_gold | [27](events/USA/copper_gold_policy.png) | [48](events/USA/copper_gold_equity15.png) | [93](events/USA/copper_gold_equity10.png) | [29](events/USA/copper_gold_fx.png) | [50](events/USA/copper_gold_macro.png) |
| curve2 | [110](events/USA/curve2_policy.png) | [102](events/USA/curve2_equity15.png) | [196](events/USA/curve2_equity10.png) | [69](events/USA/curve2_fx.png) | [106](events/USA/curve2_macro.png) |
| curve3m | [87](events/USA/curve3m_policy.png) | [93](events/USA/curve3m_equity15.png) | [176](events/USA/curve3m_equity10.png) | [55](events/USA/curve3m_fx.png) | [91](events/USA/curve3m_macro.png) |
| dts_withheld | [20](events/USA/dts_withheld_policy.png) | [38](events/USA/dts_withheld_equity15.png) | [73](events/USA/dts_withheld_equity10.png) | [21](events/USA/dts_withheld_fx.png) | [35](events/USA/dts_withheld_macro.png) |
| freight_tsi | [25](events/USA/freight_tsi_policy.png) | [53](events/USA/freight_tsi_equity15.png) | [97](events/USA/freight_tsi_equity10.png) | [30](events/USA/freight_tsi_fx.png) | [51](events/USA/freight_tsi_macro.png) |
| gasoline | [45](events/USA/gasoline_policy.png) | [78](events/USA/gasoline_equity15.png) | [150](events/USA/gasoline_equity10.png) | [40](events/USA/gasoline_fx.png) | [72](events/USA/gasoline_macro.png) |
| hours | [155](events/USA/hours_policy.png) | [133](events/USA/hours_equity15.png) | [284](events/USA/hours_equity10.png) | [76](events/USA/hours_fx.png) | [160](events/USA/hours_macro.png) |
| indeed_us | [6](events/USA/indeed_us_policy.png) | — | [9](events/USA/indeed_us_equity10.png) | — | [6](events/USA/indeed_us_macro.png) |
| ism_gap | [8](events/USA/ism_gap_policy.png) | [10](events/USA/ism_gap_equity15.png) | [17](events/USA/ism_gap_equity10.png) | [6](events/USA/ism_gap_fx.png) | [9](events/USA/ism_gap_macro.png) |
| jet | [45](events/USA/jet_policy.png) | [78](events/USA/jet_equity15.png) | [150](events/USA/jet_equity10.png) | [40](events/USA/jet_fx.png) | [72](events/USA/jet_macro.png) |
| payrolls | [155](events/USA/payrolls_policy.png) | [133](events/USA/payrolls_equity15.png) | [284](events/USA/payrolls_equity10.png) | [76](events/USA/payrolls_fx.png) | [160](events/USA/payrolls_macro.png) |
| permits | [155](events/USA/permits_policy.png) | [119](events/USA/permits_equity15.png) | [238](events/USA/permits_equity10.png) | [76](events/USA/permits_fx.png) | [133](events/USA/permits_macro.png) |
| petroleum | [45](events/USA/petroleum_policy.png) | [78](events/USA/petroleum_equity15.png) | [151](events/USA/petroleum_equity10.png) | [41](events/USA/petroleum_fx.png) | [72](events/USA/petroleum_macro.png) |
| sahm | [151](events/USA/sahm_policy.png) | [117](events/USA/sahm_equity15.png) | [235](events/USA/sahm_equity10.png) | [74](events/USA/sahm_fx.png) | [132](events/USA/sahm_macro.png) |
| tsa | [9](events/USA/tsa_policy.png) | [10](events/USA/tsa_equity15.png) | [21](events/USA/tsa_equity10.png) | [6](events/USA/tsa_fx.png) | [10](events/USA/tsa_macro.png) |
| wei | [9](events/USA/wei_policy.png) | [10](events/USA/wei_equity15.png) | [18](events/USA/wei_equity10.png) | [6](events/USA/wei_fx.png) | [10](events/USA/wei_macro.png) |

### VNM

| Series | Policy | Equity 15% | Equity 10% | FX | Macro |
|---|---:|---:|---:|---:|---:|
| IP_VNM | [9](events/VNM/IP_VNM_policy.png) | [10](events/VNM/IP_VNM_equity15.png) | [19](events/VNM/IP_VNM_equity10.png) | — | — |
| pw_exp_vnm | — | — | [5](events/VNM/pw_exp_vnm_equity10.png) | — | — |

### WLD

| Series | Policy | Equity 15% | Equity 10% | FX | Macro |
|---|---:|---:|---:|---:|---:|
| CLI_WLD | — | — | — | — | [16](events/WLD/CLI_WLD_macro.png) |
| IP_WLD | — | — | — | — | [16](events/WLD/IP_WLD_macro.png) |
| copper_gold | — | — | — | — | [31](events/WLD/copper_gold_macro.png) |

### ZAF

| Series | Policy | Equity 15% | Equity 10% | FX | Macro |
|---|---:|---:|---:|---:|---:|
| CLI_ZAF | [65](events/ZAF/CLI_ZAF_policy.png) | [44](events/ZAF/CLI_ZAF_equity15.png) | [88](events/ZAF/CLI_ZAF_equity10.png) | — | [17](events/ZAF/CLI_ZAF_macro.png) |
| IP_ZAF | [26](events/ZAF/IP_ZAF_policy.png) | [20](events/ZAF/IP_ZAF_equity15.png) | [51](events/ZAF/IP_ZAF_equity10.png) | — | [10](events/ZAF/IP_ZAF_macro.png) |
