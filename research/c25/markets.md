# After a big up day or a big down day

Five-session mean, with direction fixed through 2018. Each entry gives the reading, the number of resolved cases and its grade. Only rows that clear costs and beat ordinary days in both periods can say **continues** or **fades**. A also clears the early false-discovery test. B falls short on one check. C is descriptive. D reverses. For a given market, one event is one date. Up means the displayed quote or yield rose.

An em dash means there is no observed opening print. Delayed yield curves and four sparse currency series are reference-only. Read a VIX result as index behaviour. The [worksheet](markets.csv) includes each mean, fee, period count and rejection explanation. The [tests](tests.csv) give all horizons and band splits. See [cutoffs](cutoffs.md) for dates and charges.

## Requested markets

| Market | Basis | Up · close | Up · open | Down · close | Down · open |
|---|---:|---:|---:|---:|---:|
| EURUSD | core | nothing · 247 · D | nothing · 245 · D | nothing · 219 · D | nothing · 217 · D |
| USDJPY | core | nothing · 242 · D | nothing · 242 · D | nothing · 241 · C | nothing · 241 · C |
| GBPUSD | core | nothing · 222 · D | nothing · 222 · D | **continues** · 247 · B | **continues** · 247 · B |
| USDCHF | core | **continues** · 224 · B | **continues** · 223 · B | nothing · 273 · D | nothing · 272 · D |
| AUDUSD | core | nothing · 192 · D | nothing · 192 · D | **continues** · 250 · B | **continues** · 250 · B |
| NZDUSD | core | nothing · 188 · D | nothing · 188 · D | nothing · 231 · C | nothing · 231 · B |
| USDCAD | core | **continues** · 228 · B | **continues** · 228 · B | nothing · 205 · D | nothing · 205 · D |
| USDSEK | core | nothing · 213 · C | nothing · 213 · C | nothing · 189 · D | nothing · 189 · D |
| USDNOK | core | nothing · 233 · C | nothing · 233 · C | nothing · 160 · D | nothing · 160 · D |
| USDBRL | core | nothing · 19 · C | nothing · 19 · C | nothing · 11 · C | nothing · 11 · C |
| USDMXN | core | nothing · 249 · C | nothing · 249 · C | **fades** · 145 · B | nothing · 145 · C |
| USDZAR | core | nothing · 227 · C | nothing · 227 · C | nothing · 126 · C | nothing · 126 · C |
| USDCNH | core | **continues** · 120 · B | **continues** · 120 · B | nothing · 151 · D | nothing · 151 · D |
| USDINR | proxy | nothing · 318 · C | nothing · 31 · C | nothing · 225 · C | nothing · 27 · C |
| USDIDR | proxy | nothing · 318 · C | nothing · 26 · C | nothing · 300 · C | nothing · 32 · C |
| USDMYR | proxy | nothing · 182 · C | nothing · 23 · C | nothing · 238 · B | nothing · 48 · C |
| USDSGD | core | nothing · 192 · D | nothing · 192 · D | **continues** · 198 · B | **continues** · 198 · B |
| USDTWD | core | nothing · 7 · C | nothing · 7 · C | nothing · 18 · C | nothing · 18 · C |
| USDKRW | core | nothing · 12 · C | nothing · 12 · C | nothing · 15 · C | nothing · 15 · C |
| USDPHP | proxy | nothing · 300 · D | nothing · 30 · C | nothing · 230 · D | nothing · 32 · C |
| USDTHB | core | **continues** · 212 · B | **continues** · 212 · B | nothing · 224 · D | nothing · 224 · D |
| US 2y | fixing | nothing · 255 · C | — | nothing · 256 · D | — |
| US 5y | core | nothing · 221 · C | nothing · 215 · D | nothing · 204 · D | nothing · 202 · C |
| US 10y | core | **continues** · 228 · B | **continues** · 223 · B | nothing · 188 · C | nothing · 187 · C |
| US 30y | core | **continues** · 226 · B | **continues** · 220 · B | nothing · 182 · D | nothing · 179 · D |
| Germany 2y | fixing | nothing · 287 · D | — | nothing · 280 · C | — |
| Germany 10y | fixing | nothing · 271 · C | — | nothing · 211 · D | — |
| UK 10y | fixing | nothing · 223 · D | — | nothing · 201 · D | — |
| Japan 10y | fixing | nothing · 254 · C | — | nothing · 236 · C | — |
| Australia 10y | fixing | **continues** · 211 · B | — | **fades** · 178 · B | — |
| S&P 500 | core | nothing · 230 · D | nothing · 230 · D | **fades** · 267 · B | **fades** · 267 · B |
| Nasdaq 100 | core | nothing · 236 · D | nothing · 236 · D | nothing · 256 · C | nothing · 256 · C |
| Russell 2000 | core | **continues** · 173 · B | **continues** · 173 · B | nothing · 234 · D | nothing · 234 · D |
| Euro Stoxx 50 | core | nothing · 160 · C | nothing · 160 · C | nothing · 206 · D | nothing · 206 · D |
| DAX | core | nothing · 210 · D | nothing · 210 · D | nothing · 276 · C | nothing · 276 · C |
| FTSE 100 | core | nothing · 205 · C | nothing · 205 · C | nothing · 280 · D | nothing · 280 · D |
| Nikkei 225 | core | **continues** · 222 · A | **continues** · 222 · A | nothing · 249 · C | nothing · 249 · C |
| TOPIX | core | **continues** · 170 · B | **continues** · 170 · B | nothing · 223 · C | **fades** · 223 · B |
| KOSPI | core | **continues** · 195 · B | **continues** · 195 · B | **fades** · 279 · B | **fades** · 279 · B |
| TAIEX | core | nothing · 213 · C | nothing · 213 · C | nothing · 264 · C | nothing · 264 · C |
| Hang Seng | core | **continues** · 227 · B | nothing · 227 · D | nothing · 237 · C | nothing · 237 · C |
| HSCEI | core | nothing · 241 · D | nothing · 241 · D | **fades** · 210 · B | **fades** · 210 · B |
| CSI 300 | core | **continues** · 178 · B | **continues** · 178 · B | nothing · 175 · C | nothing · 175 · C |
| Nifty | core | nothing · 147 · C | nothing · 147 · C | nothing · 161 · C | nothing · 161 · C |
| STI | core | **continues** · 218 · A | **continues** · 218 · A | nothing · 261 · C | nothing · 261 · C |
| ASX 200 | core | nothing · 169 · D | nothing · 169 · D | nothing · 276 · D | nothing · 276 · D |
| JCI | core | nothing · 231 · D | nothing · 231 · D | nothing · 238 · D | nothing · 237 · C |
| Bovespa | core | **continues** · 196 · B | **continues** · 196 · B | nothing · 213 · D | nothing · 213 · D |
| Brent | core | nothing · 152 · D | nothing · 145 · D | nothing · 174 · D | nothing · 168 · D |
| WTI | core | nothing · 188 · D | nothing · 179 · C | nothing · 227 · C | nothing · 216 · C |
| US natural gas | core | nothing · 243 · D | nothing · 214 · D | nothing · 197 · C | **continues** · 172 · B |
| TTF | core | nothing · 63 · C | nothing · 58 · C | nothing · 54 · C | nothing · 50 · C |
| Gold | core | nothing · 214 · C | nothing · 214 · C | nothing · 241 · D | nothing · 239 · D |
| Silver | core | **continues** · 126 · B | **continues** · 123 · B | nothing · 130 · D | nothing · 130 · D |
| Copper | core | nothing · 267 · C | nothing · 248 · D | nothing · 215 · D | nothing · 210 · D |
| VIX | core | **fades** · 325 · A | **fades** · 325 · A | nothing · 173 · C | nothing · 173 · C |


## Additional indices

| Market | Basis | Up · close | Up · open | Down · close | Down · open |
|---|---:|---:|---:|---:|---:|
| DJI | extra | nothing · 250 · D | nothing · 250 · D | **fades** · 269 · B | **fades** · 269 · B |
| SOX | extra | nothing · 208 · D | nothing · 208 · D | nothing · 229 · C | nothing · 229 · C |
| TSX | extra | nothing · 161 · C | nothing · 160 · C | nothing · 284 · D | nothing · 284 · D |
| CAC | extra | **fades** · 193 · B | **fades** · 193 · B | nothing · 273 · C | nothing · 273 · D |
| SMI | extra | **continues** · 208 · B | nothing · 208 · C | nothing · 280 · D | nothing · 280 · D |
| IBEX | extra | nothing · 202 · C | nothing · 202 · C | nothing · 267 · D | nothing · 267 · D |
| SENSEX | extra | **continues** · 204 · B | **continues** · 204 · B | nothing · 222 · D | nothing · 222 · D |
| SHCOMP | extra | **continues** · 223 · A | **continues** · 223 · B | nothing · 252 · D | **fades** · 252 · B |
| MXX | extra | **continues** · 216 · B | **continues** · 216 · B | nothing · 237 · C | nothing · 237 · C |
| KOSDAQ | extra | **continues** · 146 · A | **continues** · 146 · A | **fades** · 317 · A | **fades** · 317 · A |
| AEX | extra | **continues** · 201 · B | nothing · 201 · C | nothing · 273 · D | nothing · 273 · C |
