"""FRED public CSV download (no key)."""
import datetime as dt
import io
import re

import pandas as pd

from .http import get

# FRED's graph CSV answers HTTP 403 to GitHub's runners and often to cloud addresses since 18-19 Dec 2026 (21:16-00:52
# UTC); ALFRED, the St. Louis Fed's own vintage service, serves the same series' current vintage from the same address.
# A single-series fredgraph URL is asked again there; the header "observation_date,ID_YYYYMMDD" becomes
# "observation_date,ID" so the parsers see FRED's layout. Anything else in the answer is refused.
def alfred_url(url):
    from urllib.parse import urlsplit, parse_qs, urlunsplit
    p = urlsplit(url)
    ids = parse_qs(p.query).get("id") or [""]
    if p.netloc != "fred.stlouisfed.org" or p.path != "/graph/fredgraph.csv" or not re.fullmatch(r"[A-Za-z0-9_]+", ids[0]):
        return None
    return urlunsplit((p.scheme, "alfred.stlouisfed.org", "/graph/alfredgraph.csv", p.query, ""))


def alfred_body(body, url):
    from urllib.parse import urlsplit, parse_qs
    sid = parse_qs(urlsplit(url).query)["id"][0]
    head, _, rest = body.removeprefix(b"\xef\xbb\xbf").partition(b"\n")
    if not re.fullmatch(b"observation_date," + re.escape(sid.encode()) + rb"_\d{8}\r?", head):
        return None
    return b"observation_date," + sid.encode() + b"\n" + rest


def fetch(sid, start="2000-01-01"):
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd={start}"
    try:
        text = get(url).text
    except Exception as exc:  # noqa: BLE001
        body = alfred_body(get(alfred_url(url)).content, url)
        if body is None:
            raise exc
        text = body.decode()
    df = pd.read_csv(io.StringIO(text))
    df.columns = ["date", "v"]
    s = pd.Series(pd.to_numeric(df["v"], errors="coerce").values,
                  index=[dt.date.fromisoformat(str(x)[:10]) for x in df["date"]]).dropna()
    if len(s) < 100:
        raise RuntimeError(f"FRED {sid}: only {len(s)} rows")
    return s.sort_index()
