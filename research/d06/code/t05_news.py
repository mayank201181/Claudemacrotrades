"""T05. Validate the hand-reviewed strike weekends before reading any prices.

Rerun the broad weekend search in the pinned public archives. No linked story,
linked alert PDF, embedded script or other external resource is fetched.
"""
from collections import Counter
from hashlib import sha256
from io import BytesIO
import re
from urllib.parse import urlsplit
from zipfile import ZipFile

import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from sources import CODE, END, HOSTS, NY, WORK
from t02_sources import download, public_text, wires

ROOT = WORK / 't05'
START = pd.Timestamp('2019-01-01')
LAST = END.tz_localize(NY) + pd.Timedelta(hours=17)
GEO = (r'(?i)houth|yemen|hormuz|red[ -]sea|arabian sea|\bgulf\b|persian|tanker|abqaiq|fujairah|saudi|'
       r'aramco|\boman\b|kuwait|\buae\b|qatar|ras tanura|emirati|bahrain|\baden|abu dhabi|dubai|ahvaz|'
       r'bushehr|oil ?field|khurais|hodeid|hudaid|hudayd|sana.a|bandar|doha|muscat|kharg|eilat|yanbu|'
       r'bab.el.mand|shipping|suez|arabi|oil facil|oil depot|terminal|refiner|oil plant|oil infrastruct|'
       r'energy infrastruct|ras laff|centcom|destroyer|\bships?\b|southern iraq|basra|warship|vessel|'
       r'oil expor|petrochemical|oil tank|chemical tank|iran|tehran|ukmto|jeddah|jazan|jizan|mokha|mocha')
ACTION = (r'(?i)drone|\bhit|strik|blast|bomb|missile|raid|explosi|barrage|struck|attack|launch|target|'
          r'fire|shoot|sabotag|shot|intercept|sunk|sinks|torped|claim|blaze|down|kill|destroy|rock|burn|'
          r'shelling|projectile|fuel leak|damage|injur|assault|air defence|seiz|mine|hijack|operation')


def sources():
    ROOT.mkdir(parents=True, exist_ok=True)
    paths = {}
    for x in pd.read_csv(CODE / 't05_sources.csv').itertuples():
        path = ROOT / x.file
        url = urlsplit(x.url)
        assert path.name == x.file and url.scheme == 'https' and url.hostname in HOSTS
        if not path.exists():
            download(x.url, path)
        digest = sha256(path.read_bytes()).hexdigest()
        if url.hostname == 'raw.githubusercontent.com':
            assert digest == x.sha256, f'Changed archive {x.file}'
        elif digest != x.sha256:
            print(f'{x.file} response changed. Checking dated fields in use.')
        paths[x.file] = path
    return paths


def newsweek(t):
    """Conservative headline clock in New York. UTC stamps converted first."""
    t = t.tz_convert(NY)
    return ((t.weekday() == 4 and t.hour >= 17) or t.weekday() == 5
            or (t.weekday() == 6 and t.hour < 18)) and t <= LAST


def wire_ids(wanted, candidates):
    pieces = []
    ids = pa.array([k[1:] for k in wanted if k.startswith('W')])
    with ZipFile(wires()) as archive:
        for f in sorted(archive.namelist()):
            if '/headlines/' not in f or not f.endswith('.parquet'):
                continue
            if int(re.search(r'publication_year=(\d+)', f)[1]) < 2019:
                continue
            fields = ['article_id', 'provider', 'headline_semantics', 'publication_day', 'headline']
            t = pq.read_table(BytesIO(archive.read(f)), columns=fields)
            dates = t['publication_day']
            mask = pc.and_(pc.greater_equal(pc.day_of_week(dates), 4),
                           pc.less_equal(dates, END.date()))
            t = t.filter(mask)
            lead = pc.and_(pc.match_substring_regex(t['headline'], GEO),
                           pc.match_substring_regex(t['headline'], ACTION))
            # This screen also retrieves Friday controls and non-English citations.
            keep = pc.is_in(pc.utf8_slice_codeunits(t['article_id'], 0, 10), value_set=ids)
            subset = t.filter(pc.or_(lead, keep)).to_pandas()
            pieces.append(subset)
    x = pd.concat(pieces, ignore_index=True)
    d = pd.to_datetime(x.publication_day)
    # Store only archive pointers, never vendor text, in scratch for manual replay.
    candidates.append(pd.DataFrame({'key': 'W' + x.article_id, 'day': d, 'source': x.provider}))
    x['key'] = 'W' + x.article_id.str[:10]
    return x[x.key.isin(wanted)].set_index('key', verify_integrity=True)


def screen(files):
    review = pd.read_csv(CODE / 't05_review.csv', parse_dates=['friday'], keep_default_na=False)
    assert review.friday.is_unique and review.friday.is_monotonic_increasing
    assert review.friday.dt.weekday.eq(4).all() and review.friday.between(START, END).all()
    assert set(review.scope) == {'direct', 'exclude', 'other', 'unclear'}
    wanted = set(' '.join(review.evidence).split() + ' '.join(review.crosscheck).split())
    candidates = []
    w = wire_ids(wanted, candidates)
    b = pd.read_csv(files['BBCNewsRSSFeeds_BBC_News_Data_Edited.csv'], encoding='latin1',
                    dtype=str, usecols=['ID', 'pub Date', 'Title', 'Description'])
    b['key'] = 'B' + b.ID
    b['day'] = pd.to_datetime(b['pub Date'], format='%d/%m/%Y')
    b['text'] = b.Title.fillna('') + ' ' + b.Description.fillna('')
    c = pd.read_csv(files['chokepoint-early-warning-system_headlines_clean.csv'])
    c['key'] = 'C' + (c.index + 2).astype(str)
    c['day'] = pd.to_datetime(c.date)
    c['text'] = c.title
    for panel, src in [(b, 'BBC sample'), (c, 'Chokepoint study')]:
        match = (panel.day.dt.weekday.ge(4) & panel.day.between(START, END)
                 & panel.text.str.contains(GEO) & panel.text.str.contains(ACTION))
        candidates.append(panel.loc[match, ['key', 'day']].assign(source=src))
    b = b[b.key.isin(wanted)].set_index('key', verify_integrity=True)
    c = c.set_index('key', verify_integrity=True)
    # Incident dates only. They may support, but never originate, a news observation.
    html = files['attacks-houthis_myplot.html'].read_text()
    q = Counter(re.findall(r'event_date: (\d{4}-\d\d-\d\d)', html))
    e = files['EIA41413.html'].read_text()
    assert 'Saturday, September 14, 2019' in e and 'Abqaiq' in e and 'Khurais' in e
    u = pd.read_csv(files['hormuz-incident-log_incidents.csv'])
    u['time'] = pd.to_datetime(u.reported_utc, utc=True).dt.tz_convert(NY)
    u = u[u.time.map(newsweek)].copy()
    u['key'] = 'U' + u.ukmto_number.astype(str)
    u['day'] = u.time.dt.tz_localize(None).dt.normalize()
    candidates.append(u[['key', 'day']].assign(source='Maritime log'))
    u = u[u.key.isin(wanted)].set_index('key', verify_integrity=True)
    posts = public_text()
    recent = []
    for key, (time, body) in posts.items():
        if newsweek(time) and re.search(GEO, body) and re.search(ACTION, body):
            src = 'T' if len(key) > 10 else 'F'
            recent.append((src + key, time.tz_localize(None).normalize(), src))
    candidates.append(pd.DataFrame(recent, columns=['key', 'day', 'source']))
    leads = pd.concat(candidates, ignore_index=True).sort_values(['day', 'key'])
    leads.to_csv(ROOT / 'screen_pointers.csv', index=False)
    citations = []
    rows = []
    for r in review.itertuples(index=False):
        anchor = r.friday
        reports, timed, markers = [], [], []
        for key in (r.evidence.split() + r.crosscheck.split()):
            check = key in r.crosscheck.split()
            stamp, code, detail = None, key[0], ''
            if code == 'W':
                ix = w.loc[key]
                day = pd.Timestamp(ix.publication_day)
                detail = ix.provider + ' · ' + ix.headline_semantics
            elif code == 'B':
                day, detail = b.at[key, 'day'], 'BBC feed sample'
            elif code == 'C':
                day, detail = c.at[key, 'day'], c.at[key, 'domain']
            elif code == 'Q':
                day = pd.Timestamp(key[1:])
                assert q[day.date().isoformat()] > 0
                detail = 'Incident-day check only'
            elif code == 'E' and key == 'E41413':
                day, detail = pd.Timestamp('2019-09-14'), 'EIA incident-day check only'
            elif code == 'U':
                item = u.loc[key]
                stamp = item.time
                day = item.day
                detail = item.type + ' · ' + item.place
                if key == 'U240':
                    assert '1535UTC' in item.details and '11 Dec 2026' in item.details
                if r.scope == 'direct':
                    assert item.type == 'Attack'
            elif code in ('T', 'F'):
                stamp, text = posts[key[1:]]
                assert (len(key) > 11) == (code == 'T')
                assert re.search(GEO, text)
                day = stamp.tz_localize(None).normalize()
                detail = 'Presidential post' if code == 'T' else 'FinancialJuice'
            else:
                raise ValueError(key)
            assert anchor <= day <= anchor + pd.Timedelta(days=2) and day <= END
            if check:
                assert stamp is None or stamp <= LAST
            elif stamp is not None:
                assert newsweek(stamp)
                timed.append(stamp)
            elif r.scope != 'exclude' and code not in 'QE':
                assert day.weekday() >= 5
            if not check and code not in 'QE':
                reports.append(day)
                if 'quarantined' not in detail:
                    markers.append(key)
            citations.append([anchor.date(), key, 'crosscheck' if check else 'source', day.date(),
                              '' if stamp is None else stamp.isoformat(), detail])
        if r.scope != 'exclude':
            assert reports, r
        mode = 'clock' if timed else ('day' if markers else 'day-Q')
        rows.append(dict(**r._asdict(), event=min(reports) if reports else pd.NaT,
                         timing=mode, first_clock_NY=min(timed).isoformat() if timed else ''))
    refs = pd.DataFrame(citations, columns=['friday', 'key', 'use', 'source_day', 'reported_NY', 'origin'])
    refs.to_csv(CODE / 't05_evidence.csv', index=False)
    return pd.DataFrame(rows).set_index('friday', verify_integrity=True)
