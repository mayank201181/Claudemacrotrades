# Additional offline JavaScript checks

[The receipt](results.json) reports the supplemental tests separately from the ordinary Node test glob and the Technicals renderer. Each column of counts covers a single checkout. `standalone_exit` is the process exit code for each additional script.

[The runner](replay.py) stages disposable copies of the site and tests, installs the locked dependencies from the offline npm cache, then runs the existing tests with network sockets and SQLite construction disabled. The Technicals identity and chart tests use generated responses. The shared TypeScript tests only read the checkout. The Hybrid and Vol renderers use the saved public snapshots and include their simulated share views. No credentials or user records are required.

The A59 timing file runs just its two market-clock tests. The query case and the database-backed ingestion suites are excluded. The A59 service checks use JavaScript stubs for all data access.

Use Node 24 with Playwright and its Chromium browser installed. Set `npm_config_cache` if needed. The fourth argument below must be a scratch directory outside the checkouts.

```sh
python research/c05/ancillary/replay.py ORIGINAL ASSEMBLED SNAPSHOTS SCRATCH
```
