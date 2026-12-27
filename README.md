# Claudemacrotrades — Macro Desk

Macro Desk is a private dashboard for the morning news, market moves, research and trade review.
The code is public. Keep real trades, themes, positions, digests, personal details and credentials
out of this repository, including tests, screenshots and logs.

Start with [STATUS](STATUS.md) for what is running, paused or awaiting a decision.
On the dashboard, open **News** for today's pages, **Movers** for unusual changes and
**Watch → Next 2 days** for the calendar. **Themes** follows longer debates.
Check **Health** and the date on a reading before relying on it.

## How a record reaches the screen

```text
Mail and Drive → Apps Script → dash-ingest → private Supabase → desk functions ─┐
Public feeds   → GitHub Actions ┬→ selected summaries on data branches ────────┼→ Vercel site
                               └→ private Blob files → authenticated routes ──┘
```

Scheduled tasks also run private copies of scripts to prepare morning files and mail.
A dashboard session, a share link and an approved device give different access.
**Analytics → Historical data** requires a signed-in desk member.

| To follow a change | Start here |
| --- | --- |
| Tabs and access | [Page](site/index.html), [navigation and sign-in](site/app.js), [server routes](site/api/), [shared readers](site/lib/) |
| Messages, marks and rules | [Google scripts](scripts/apps_script/), [edge functions](supabase/functions/), [database records](supabase/migrations/), [proposals](supabase/rules/) |
| Morning inputs and publication | [Scripts](scripts/), [workflows](.github/workflows/), [freshness checks](scripts/desk_health.py) |
| Screens and rankings | [Watch](attention/), [calendar](nextdays/), [Hybrid](hybrid/), [Technicals](technicals/), [Vol](vol/), [Analogs](analogs/) |
| History and comparisons | [Historical data](history/), [Seasonality and Movers](seasonality/), [Drivers](drivers_live/), [trend labels](scripts/trendlabels/) |
| Positions and flows | [CFTC](cftc_live/), [Asia flows](asiaflows/), [foreign equity flows](flows/), [flow calendar](flowcal/) |
| Source coverage | [Countries](countries/), [Milton Berg](miltonberg/), [alternative data](altdata/) |
| Evidence | [Tests](tests/), [studies](research/), [task briefs](astra_tasks/), [results](astra_results/), [change log](docs/history.md) |

## A day in Singapore time

These are scheduled times. Confirm the session inside each file. FX closes at 17:00 New York,
so the local hour changes with US daylight saving. Allow for exchange holidays.

- **06:04** — the [closes snapshot](docs/closes.md) records the last completed session.
- **06:07** — a [marker](.github/workflows/desk-jobs-marker.yml) starts the
  [desk jobs](.github/workflows/desk-jobs-trigger.yml) on main. They include Hybrid, Drivers,
  Technicals, Trend labels and a History append. Attention collects in parallel. Vol follows
  a successful Hybrid. A [History append](.github/workflows/history.yml) starting in the
  first 50 minutes after the New York close waits until 17:50 there.
- **06:38 and 06:46** — the market pack and then the [input bundle](docs/bundle.md) are due.
- **08:30 Tuesday to Saturday** — the stored TM1 monitor runs separately from Trend labels.
- **Throughout the day** — the main Google trigger runs every ten minutes, Grok every five.
  Marks run seven minutes past each hour. [Desk health](.github/workflows/desk-health.yml)
  has two scheduled slots an hour and a [backup clock](.github/workflows/desk-health-clock.yml).

The old daily Takeaways jobs stopped on 23 December 2026. New trades are
[paused under R112](supabase/rules/R112_new_trades_paused.sql). Existing books still need marks.

## Run locally

Use a fresh checkout. From its root, serve the static files on loopback with Python 3.12.

```sh
python3 -m http.server 8765 --bind 127.0.0.1 --directory site
```

Open `http://127.0.0.1:8765/` to inspect the shell. The server supplies no private API.
The page can still contact configured services. Leave login alone and use the fixture checks
below to exercise signed-in screens offline. Stop the server with Ctrl+C.

### Check a change

Use Bash and Node 24. The browser checks need Playwright for Node (tested with 1.66.1)
and a working Chromium installation visible to it. The package locks below do not install that pair.
In a fresh workspace with room for a virtual environment beside the checkout, run setup once.

```sh
python3 -m venv ../.desk-venv
source ../.desk-venv/bin/activate
python -m pip install pytest -r hybrid/requirements.txt -r technicals/requirements.txt -r scripts/freshness_requirements.txt
npm ci --prefix site --ignore-scripts --no-audit --no-fund
npm ci --prefix tests --ignore-scripts --no-audit --no-fund
```

In that shell, check History accuracy, shared TypeScript, dashboard behaviour and the
Movers screen in Chromium. The last check exercises 320, 390 and 1280 pixel widths.

```sh
python -m pytest -q --import-mode=importlib tests/test_history_accuracy*.py
node --test supabase/functions/_shared/*.test.ts
node --test --test-concurrency=1 tests/*.test.cjs
node tests/moves_browser.cjs
```

These are starting checks. Add the tests for the specific job or page you changed.
Use synthetic inputs and keep browser output outside the checkout.

## Change it safely

1. Read [permissions](docs/allowed.md), [review rules](AGENTS.md) and the
   [pull request procedure](CLAUDE.md). Branch from current main and stage files by name.
2. Trace both ends of the change. Check older and duplicate inputs, an interrupted write,
   a missing close and a denied read. Keep share checks intact. Test phone and desktop layouts.
3. Get the required second review for a live change. A commit alone does not update a
   pinned edge import, a private task copy, a manually pasted Google script or an installed
   migration. Record which versions are actually running.
4. For an authorised release, follow [verification](docs/verify.md). Open the output,
   compare independent sources and check Health before updating the handover.

## When something breaks

- **Old or missing number** — check the session, publisher lag and last successful receipt.
  A failed refresh can leave the old mark visible. If the watchdog is over two hours old,
  freshness is unknown. Check [automatic retries](docs/desk_health.md) before intervening.
- **Missing morning page** — check pauses, file date, size, end marker, input counts and delivery.
  The [10:00 warning](site/app.js#L358-L378) has exceptions. Silence does not prove delivery.
- **Access denied** — distinguish a missing session, an expired share and a restricted view.
  Reproduce with fixtures. Preserve the gate and keep credentials out of reports.
- **Repeat failure** — record the affected session, show the gap to the reader, add a failing
  test and recheck after the fix. Report any check you could not run.

For detail see [inputs, scores and Trend](docs/desk_components.md),
[Watch, Movers and charts](docs/watch_and_movers.md) and [History sources and accuracy](docs/historical_data.md).
The [README map](docs/readme_map.md) locates each paragraph of the former guide and records corrections.
