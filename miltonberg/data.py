"""Public inputs for the Milton Berg-style model: Yahoo daily bars, NYSE breadth (Unicorn 1965 to Feb 2020, then the
WSJ markets diary collected daily from the first run), FRED 3-month T-bill rate for the cash leg."""
import io, json, pathlib, datetime as dt
from zoneinfo import ZoneInfo
import pandas as pd, requests

UA = {'User-Agent': 'Mozilla/5.0'}
SYMS = {'SP500': '^GSPC', 'OTC': '^IXIC', 'NDX100': '^NDX', 'R2K': '^RUT', 'SOX': '^SOX', 'VIX': '^VIX', 'VXN': '^VXN'}
UNICORN = {'adv': 'NYSE_advn', 'dec': 'NYSE_decln', 'upv': 'NYSE_advv', 'dnv': 'NYSE_declv', 'unchv': 'NYSE_unchv'}
LIVE_BREADTH = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/milton-data/breadth_live.csv'


def yahoo(sym):
    r = requests.get(f'https://query1.finance.yahoo.com/v8/finance/chart/{requests.utils.quote(sym)}',
                     params={'period1': -1325635200, 'period2': int(dt.datetime.now().timestamp()) + 86400, 'interval': '1d'},
                     headers=UA, timeout=60)
    r.raise_for_status()
    d = r.json()['chart']['result'][0]
    q = d['indicators']['quote'][0]
    # Yahoo stamps US index bars at the New York open (13:30/14:30 UTC), so the UTC date is the session date.
    idx = pd.to_datetime(d['timestamp'], unit='s').normalize()
    df = pd.DataFrame({k: q[k] for k in ['open', 'high', 'low', 'close', 'volume']}, index=idx, dtype=float)
    df = df[~df.index.duplicated(keep='last')].dropna(subset=['close'])
    return completed(df)


def completed(df, now=None):
    """Drop today's bar while the New York session is still open (before 16:15 ET): the model trades on closes, so
    an intraday quote must never be published as a close (Codex P1, PR #647)."""
    now = now or dt.datetime.now(ZoneInfo('America/New_York'))
    if len(df) and df.index[-1].date() >= now.date() and (now.hour, now.minute) < (16, 15):
        df = df.iloc[:-1]
    return df


def unicorn():
    out = {}
    for k, f in UNICORN.items():
        r = requests.get(f'http://unicorn.us.com/advdec/{f}.csv', headers=UA, timeout=60)
        r.raise_for_status()
        s = pd.read_csv(io.StringIO(r.text), header=None, names=['d', 'v'])
        out[k] = pd.Series(s.v.values.astype(float), index=pd.to_datetime(s.d.astype(str)))
    b = pd.DataFrame(out)
    return b[(b.adv + b.dec) > 0]


def _num(x):
    return float(str(x).replace(',', '')) if x not in (None, '', '-') else None


def wsj_diary():
    """Today's NYSE composite breadth from the WSJ markets diary: adv/dec issues and up/down volume."""
    q = json.dumps({'application': 'WSJ', 'marketsDiaryType': 'overview'})
    r = requests.get('https://www.wsj.com/market-data/stocks', params={'id': q, 'type': 'mdc_marketsdiary'}, headers=UA, timeout=30)
    r.raise_for_status()
    j = r.json()['data']
    rows = {}
    for s in j['instrumentSets']:
        for ins in s['instruments']:
            rows[(s['headerFields'][0]['label'], ins['name'])] = _num(ins.get('NYSE'))
    get = lambda lab, name: next((v for (l, n), v in rows.items() if l.lower().startswith(lab) and n.lower().startswith(name)), None)
    rec = {'adv': get('issues', 'advancing'), 'dec': get('issues', 'declining'),
           'upv': get('share', 'advancing'), 'dnv': get('share', 'declining'), 'unchv': get('share', 'unchanged')}
    stamp = j.get('timestamp') or ''
    return rec, stamp


def live_breadth():
    """Breadth collected by earlier runs. Only a 404 (data branch not created yet) starts an empty history; any other
    failure raises, so a transient read error can never publish a truncated file over the stored one (Codex P1)."""
    empty = pd.DataFrame(columns=['adv', 'dec', 'upv', 'dnv', 'unchv'], index=pd.DatetimeIndex([], name='date'), dtype=float)
    r = requests.get(LIVE_BREADTH, headers=UA, timeout=30)
    if r.status_code == 404:
        return empty
    r.raise_for_status()
    b = pd.read_csv(io.StringIO(r.text), parse_dates=['date']).set_index('date')
    if not {'adv', 'dec', 'upv', 'dnv'} <= set(b.columns):
        raise ValueError('breadth_live.csv has unexpected columns')
    return b


SEED = pathlib.Path(__file__).with_name('tb3ms_seed.csv')


def tbill():
    """3-month T-bill rate (TB3MS, monthly) for the cash leg. FRED's graph CSV answers 403 to GitHub runners since
    19 Dec 2026 and ALFRED (St. Louis Fed's vintage service, same values) can time out, so: FRED, then ALFRED twice,
    then the copy in tb3ms_seed.csv (ALFRED vintage 11 Dec 2026). A monthly rate a month old only moves the cash leg."""
    try:
        r = requests.get('https://fred.stlouisfed.org/graph/fredgraph.csv', params={'id': 'TB3MS'}, headers=UA, timeout=60)
        r.raise_for_status()
        text = r.text
    except requests.RequestException:
        text = None
        for _ in range(2):
            try:
                r = requests.get('https://alfred.stlouisfed.org/graph/alfredgraph.csv', params={'id': 'TB3MS'}, headers=UA, timeout=90)
                r.raise_for_status()
                if r.text.lstrip('\ufeff').startswith('observation_date,TB3MS_'):
                    text = r.text
                    break
            except requests.RequestException:
                pass
        if text is None:
            print('tbill: FRED and ALFRED unavailable, using', SEED.name, flush=True)
            text = SEED.read_text()
    t = pd.read_csv(io.StringIO(text.lstrip('\ufeff')))
    return pd.Series(t.iloc[:, 1].astype(float).values, index=pd.to_datetime(t.iloc[:, 0]))
