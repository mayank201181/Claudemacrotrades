# Macro Desk data for Astra (read only)

Everything the Macro Desk app shows, readable without signing in, from any HTTP client. Checked 14 Dec 2026 from a
plain `curl`/Python client (no browser): every URL below returned 200.

## 1. Public tabs: raw files on the repo's data branches (no key)

Base: `https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/<branch>/<path>`.
List any branch's files: `https://api.github.com/repos/mayank201181/Claudemacrotrades/git/trees/<branch>?recursive=1`.
Each branch is rewritten by its GitHub job (most after the 06:07 SGT dispatch); `freshness.json` or `meta` fields give
the as-of date. Ignore `site/vercel.json` on every branch. C11 files become available on the first
successful run of each updated job. Each tab's `attention.json` is optional.

| Tab | Branch | Main files |
|---|---|---|
| Countries (20 economies) | `countries-data` | `countries.json`, `snapshot.json`, `freshness.json`, `hist/<country>.json`, `attention.json` |
| CFTC positioning | `cftc-data` | `cftc.json`, `hist.json`, `attention.json` |
| Drivers (dollar + 15 markets vs 5y) | `drivers-data` | `drivers.json`, `freshness.json` |
| Trend labels (TL1) | `trend-data` | `labels.json`, `report.txt`, `attention.json` |
| Desk health | `health-data` | `health.json` |
| Hybrid (dual digitals, correlations) | `hybrid-data` | `hybrid.json`, `brief.json`, `evolving.json`, `implied.json`, `implied/`, `anchors/`, `pairs/`, `evolving/` (~12,700 files) |
| Vol | `vol-data` | `vol.json`, `brief.json`, `assets/<id>.json`, `ranks/`, `snap/`, `swap/`, `term/` |
| Technicals | `technicals-data` | `index.json`, `indicators.json`, `brief.json`, `assets/<id>.json`, `indicator-assets/`, `indicator-studies/`, `attention.json` |
| Technicals 4H | `technicals-h4-data` | `h4.json`, `h4_digest.txt`, `attention.json` |
| Analogs | `analogs-data` | `index.json`, `assets/`, `attention.json` |
| Desk attention (digest input) | `attention-data` | `desk_attention.json`, `desk_attention.txt` |

## 2. Private tabs: the whole-dashboard share link's read function (key + approved device)

Themes and digests (Fable, Opus), the three trade books (Fable, Opus, Gemini), the YouTube/Podcast/Grok/Substack/
Takeaways feeds, Questions, Voices, the Positioning tab, the older Drivers run and the TM1 trend run.

```
POST https://diiwqbxyhtgvozhncoef.supabase.co/rest/v1/rpc/dash_share_all
apikey: sb_publishable_brk4QefQ4bHXdKY1lNBbbA_5LR2AsAr      (public publishable key, same as site/config.js)
Content-Type: application/json
{"p_k": "<link key>", "p_device": "<device token>", "p_fn": "<function>", "p_args": {...}}
```

The link key and device token come from the owner, never from this repo; never write them into a file, log or pull
request. The device is a named row the owner can revoke (Countries tab, "Trades link access").

| `p_fn` | `p_args` | Returns |
|---|---|---|
| `dash_index` | `{}` | book rules and open/pending summary, list of digest editions (date, model, subject, themes) |
| `dash_digest` | `{"p_model": "fable"\|"opus", "p_d": "YYYY-MM-DD"}` | one Takeaways edition with its themes |
| `dash_trades` | `{"p_model": "fable"\|"opus"\|"gemini"}` | the trade book (open, pending, closed, marks) |
| `dash_feed_index` | `{"p_family": "takeaways"\|"youtube"\|"podcast"\|"grok"\|"substack"}` | dates and sources available |
| `dash_feed` | `{"p_family": ..., "p_d": "YYYY-MM-DD"}` | that day's digest copies from every source |
| `dash_feed_of` | `{"p_family": "takeaways", "p_d": ..., "p_sources": ["carbon"], "p_text": true}` | the same for the named sources only; `p_text` false leaves the text out |
| `dash_questions` | `{}` | open questions and prediction-market odds |
| `dash_voices` / `dash_voice` | `{"p_scope": "all"\|"live"}` / `{"p_voice": name, "p_scope": ...}` | voices scorecard |
| `dash_positioning` / `dash_positioning_series` | `{}` / `{"p_series": id}` | positioning tab |
| `dash_drivers` | `{}` or `{"p_as_of": date}` | the October drivers model run |
| `dash_trend` | `{}` or `{"p_run_date": date}` | TM1 trend monitor run |
| `dash_review` | `{}` | review tab (times out on the share route as of 14 Dec 2026) |

## 3. One command for all of it

`dashboard_dump.py` (stdlib Python) writes every public file and every private read into a folder:

```
python3 dashboard_dump.py --out desk_dump                                    # public only
MACRO_DESK_KEY=... MACRO_DESK_DEVICE=... python3 dashboard_dump.py --out desk_dump --days 30
```

Tested 14 Dec 2026: 572 public files (46 MB, hybrid anchors/pairs/evolving left out; add `--full` for them) and all
private reads (5 MB for 3 days) in about four minutes.

## Not included

The Historical data tab (daily OHLC database): private Vercel Blob, sign-in only by design. Technicals candles are
also private; the indicator values above are public.
