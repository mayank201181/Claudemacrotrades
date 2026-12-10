Synthetic feed samples for test_cb_feeds.py. Every title, link and time here is invented; only the markup of each
file follows the real feed it is named after (shapes noted from live fetches on 9 Dec 2026). "Now" in the tests is
2026-12-09 13:30 UTC, so the 36-hour window opens at 2026-12-08 01:30 UTC. The two BoC-shaped cases (an item dated a year ahead, an error page served with status 200) sit in
rba_speeches.xml and boe_speeches.xml. Feeds with no file here fail with
"no sample", which is the failure path the tests want.
