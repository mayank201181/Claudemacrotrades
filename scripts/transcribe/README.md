# Transcriber (podcasts and YouTube without Podwise)

Set up 15 Nov 2026 by the thread "Build podcast and YouTube transcription service". The running copy is
`/mnt/project-files/transcribe/` (keep `transcribe.py`, `shows.tsv`, `youtube_channels.tsv`, `youtube_watch.tsv` and
`youtube_searches.tsv` byte-identical with this folder). It runs beside Podwise. Since 15 Nov (the owner's yes) the Opus Podcast and YouTube digests read these transcripts
first and send only what they lack to Podwise, which stays as the backup.

- **Podcasts (live):** `shows.tsv` holds the 30 Apple show ids of the Podcast Digest's SHOW MAP, The Macro
  Trading Floor, and since 15 Nov nine shows the digests cited that the list lacked (the backtest found them), and since 29 Dec Stray
  Reflections and Goldman's The Markets, and since 31 Dec nine from the source review (50 in all). The iTunes lookup API gives each RSS feed; episodes of the last 74 hours that are not in
  `state.json` are downloaded from the enclosure, cut into 10-minute parts and transcribed on DeepInfra's hosted
  NVIDIA Nemotron 3.5 Transcribe (US$0.002 an audio minute; env `deepinfra_api_key`, already in the Full access
  environment). Three episodes at once, six parts each. No speaker labels; numbers as spoken.
- **YouTube (live from 16 Nov):** cloud addresses cannot fetch YouTube audio or captions (yt-dlp and caption
  fetches both get YouTube's bot check from the container, 15 Nov 2026; never work around it), so captions come
  through Supadata (env `SUPADATA_API_KEY`; the owner's Mega plan, 30,000 credits a month, one credit a video).
  New uploads of all 517 channels in `youtube_channels.tsv` (400 of the YouTube digest's universe and, since
  29 Dec, 109 that only that digest's searches had found, and since 31 Dec eight from the source review) come through YouTube's public Atom feeds, no key; up to 950 a
  day are transcribed, A-tier first, then B, then firehose, then the open search, markets channels first within a tier (a Saturday had 336 new videos). Sixteen at a time; the
  `--cap-minutes` clock applies, and a rerun continues. A transcript under 150 words is marked SHORT CLIP.
  A feed lists 15 uploads, which at 04:20 SGT is about five hours of Bloomberg Television. So a channel whose 15 all
  fall inside the window is also asked for its regular videos, its Shorts and its live streams apart (feeds `UULF<id>`,
  `UUSH<id>` and `UULV<id>`, no key), and where one of those is full too, for Supadata's list of that kind, one credit, read down to
  the first one an earlier day's run transcribed. That list has no times, so those items print `before <time>`: the
  public feed's oldest. Until 28 Dec 2026 the Shorts were not asked for and Supadata's list only for market channels:
  on 23 and 24 Dec that lost about 70 Shorts and 40 regular videos a day (Al Jazeera, Reuters, CNA, NDTV Profit,
  Arirang and others), so expect about 110 more a day, some 16,000 credits a month in all. Until 29 Dec live streams
  came from the first feed alone.
- **When YouTube's feeds fail (30 Dec 2026, live from the night to 31 Dec):** on 30 Dec every channel feed gave error 503. A channel whose feed fails
  is now read from Supadata's list (one credit; two more where Shorts or live streams are in use), everything above the
  first video an earlier day's run transcribed. No times come with it, so an item prints `before <time of asking>`; up to 200
  new videos in a run get their exact time, one credit each and slow (2 to 60 seconds). The provider often knows only the day; then the item keeps `before`.
  Against the feeds of 30 Dec it found 344 of 367 new videos. The first 40 feeds failing stops the
  asking. Ceiling 2,000 credits a day over all runs together (`FALLBACK_CREDITS`, the owner's coordinator, 30 Dec), counted in
  `work/feed_fallback_<date>.json` beside the running copy; A tier goes first, then the busiest channels, and the index
  names the channels left out. With fewer than 4,000 credits left in the month there is no fallback. `topup.py` in
  project files uses the same function. The watched channels of the open search have no fallback, its searches go on.
- **Captions are paid once a night (31 Dec 2026):** the runs of 00:20 (private copy), 04:20, 06:20 and 07:00 ask for many of the same
  videos; on 30 Dec 621 were paid twice, with the same text. A text now stays 10 hours in `captions/` beside the running script and the next run
  takes it from there. Files older than 20 hours are removed by the next run. The cache works only where that folder exists, so a checkout of the repo never holds transcripts.
- **Videos without captions (31 Dec 2026; the owner's yes, 28 Dec, 10:35 SGT):** a video that gives no text (captions not
  there yet, a live stream still running, a failed request) is noted in `waiting/` beside the running script, one small file each. The
  next three nights ask again, one request a night over all runs, after the open search; of the 57 without a text on 29 and 30 Dec,
  21 had captions by the evening of the 30th. A refusal costs a credit too (HTTP 206; a 400 does not). A video taken late carries its true
  publication time and today's index date. `run --upload` also puts the list `youtube_waiting_latest` on Drive (lengths from the provider, one credit a video once; shows and speeches
  first, then clips under three minutes, then what is over 110 minutes: a three-hour stream broke Gemini's run on 30 Dec; among them the
  title score of the open search decides, and CNBC International Live stands last, because its streams are closed to Gemini's region); the Gemini
  app works through it and writes one text file (`##### VIDEO <id>`, then `SPEECH`, `NO SPEECH` or `NOT AVAILABLE`, the text, `##### END <id>`).
  `transcribe.py take <file>` keeps it in `listened/`; the next run puts its texts in the day's files, and their header says
  that Gemini listened. A block without its END line is not used. Daily: two tasks in the Gemini app at 17:00 and 20:00 SGT, which read
  `listen_rules.txt` in the Drive folder `youtube_listen`; at 23:43 SGT the Haiku feeder thread downloads the day's `listened_YYYYMMDD_N` as
  plain text and runs `take` on each. Details, limits and undo: `docs/status/156.md`. Both folders exist only beside the running copy, never in the repo.
- **Open search (29 Dec 2026):** videos of channels nobody follows. The 49 searches of `youtube_searches.tsv` (the YouTube
  digest's own), up to 8 more that a small model writes from the day's headlines (each by views and by relevance, last 24
  hours, three credits a search), and the newest uploads of the 113 busy or mixed channels in `youtube_watch.tsv` give
  about 2,000 candidates a night. DeepSeek V4.1 Flash on DeepInfra scores each title from 0 to 10 (about US$0.02 a night);
  the best 100 with a score of 5 or more are transcribed after
  the followed channels, and the search starts nothing after 150 seconds, so a slow night costs them nothing. At most 4 come from one channel, and they carry tier `S` in the index. When fewer
  than 2,000 credits are left in the month the searches are skipped and the index says so. Look-back, 16 Nov to 29 Dec 2026:
  of the videos the Opus digest cited and we lacked, 304 were of followed channels (feeds that overflowed; 296 of them are
  in the provider's lists, the rest mostly live streams) and 190 of others: 103 are on channels followed now, 44 more score 6 or higher.
- **Output:** `transcripts/<SGT date>/<show>__<slug>.md` per item (header, then text; podcasts carry `[h:mm:ss]`
  offsets). Each run rebuilds the SGT day's files from `state.json`: `podcast_transcripts_<date>.md` (Drive title
  `podcast_transcripts_latest`), `youtube_transcripts_<date>_pNN.md` (about 2.4 MB each, A-tier first; Drive title
  `youtube_transcripts_latest_pNN`) and `transcripts_index_<date>.md` (Drive title `transcripts_index_latest`: the
  date on line 1, reading notes, then one TSV row per item: kind, id, file, show or channel, tier, published SGT,
  minutes, words, title). Every item starts with `=== ITEM <id> ===` (the video id, or `pod-` and ten hex of the
  guid's sha1). `--upload` stages them and prints one CREATE_FILE block per file, the index last, for exact Drive
  uploads into folder 1LLeuELL8CLpWmtcywt2DiCpJVopNgyqm (readers take the newest copy of each title).
  `bundle [--upload]` rebuilds and restages the day's files without transcribing.
  `status.csv` has one line per run; `state.json` is the done list.
- **Packing (2 Jan 2027):** the project's shared folder holds 50,000 files at most, and above that new files are not kept. The 04:20
  run ends by putting the single texts of each day older than four days into `transcripts/<SGT date>.zip` (names inside
  `<date>/<file>`), removing a loose text only after it was read back equal from the archive, for at most about 75 seconds;
  the next night goes on where it stopped. The day's big files and the index stay loose. To rebuild the big files of a packed
  day, unpack its zip first and move it away: `bundle` stops when it finds one. `backtest/` is packed in `backtest.zip`.
- **Schedule:** the scheduled task "Feeder: podcast transcripts" (`trig_011ybXd1mZjsDPYWFyu7VtX6`, daily 04:20
  SGT) wakes the Haiku feeder thread with `scripts/feeders/prompts/transcripts.txt`.
- **First run, 15 Nov 2026 17:18 SGT:** 5 episodes, 225 audio minutes, US$0.45, 4.3 minutes wall.

    cd /tmp && python3 -I /mnt/project-files/transcribe/transcribe.py run --dry      # what it would do
    cd /tmp && python3 -I /mnt/project-files/transcribe/transcribe.py run --upload   # the daily run
    python3 -I /mnt/project-files/transcribe/transcribe.py one <audio url>           # one file, ad hoc
    python3 -I /mnt/project-files/transcribe/transcribe.py status

## Backtest (15 Nov 2026)

`backtest.py prepare | transcribe | score` transcribes every episode of the listed shows over a window and every
YouTube video the digests cited, then checks each digest's cited items against our transcripts (coverage, names,
numbers, against a wrong-transcript baseline). Its data stays in `/mnt/project-files/transcribe/backtest/`, never
here (digest text is private).
