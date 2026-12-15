"""Monthly observation averages. These can never stand in for next opens."""
from pathlib import Path
from hashlib import sha256
import json
import io
import requests
import pandas as pd

SOURCE = "https://raw.githubusercontent.com/datasets/s-and-p-500/main/data/data.csv"
KEYS = {"SHILLER_SP":"SP500", "SHILLER_RATE":"Long Interest Rate", "SHILLER_CPI":"Consumer Price Index"}


def build(raw: Path, target: Path, cutoff: pd.Timestamp, fetch: bool):
    raw.mkdir(exist_ok=True, parents=True)
    name = raw / "data.csv"
    receipt = raw / "receipt.json"
    if fetch and not receipt.exists():
        r = requests.get(SOURCE, timeout=40)
        r.raise_for_status()
        name.write_bytes(r.content)
        receipt.write_text(json.dumps(dict(url=SOURCE, sha256=sha256(r.content).hexdigest(),
                                           retrieval_utc=pd.Timestamp.now(tz='UTC').isoformat()), indent=2))
    body = name.read_bytes()
    assert sha256(body).hexdigest() == json.loads(receipt.read_text())['sha256']
    data = pd.read_csv(io.BytesIO(body), parse_dates=['Date']).set_index('Date')
    assert data.index.is_unique and data.index.is_monotonic_increasing
    # An entire calendar month of additional delay. Reject latest price-only
    # additions from the mirror and any rows with missing joint observations.
    joint = data[list(KEYS.values())].apply(pd.to_numeric, errors='coerce')
    joint = joint[(joint > 0).all(axis=1)].rename(columns={v:k for k,v in KEYS.items()})
    joint["SHILLER_RATE"] *= 100
    joint['available_utc'] = (joint.index + pd.DateOffset(months=2)).tz_localize('UTC')
    joint = joint[joint.available_utc <= cutoff].rename_axis('reference')
    target.mkdir(exist_ok=True, parents=True)
    joint.to_csv(target / 'shiller.csv')
    pd.DataFrame([dict(asset=k, source=SOURCE, status='descriptive_only',
                       detail='Monthly average. Retrospective archive, no executable open',
                       first=joint.index.min().date(), last=joint.index.max().date(),
                       n=len(joint)) for k in KEYS]).to_csv(target / 'coverage_long.csv',index=False)


if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument('root', type=Path)
    p.add_argument('cutoff', type=pd.Timestamp)
    a = p.parse_args()
    build(a.root/'raw'/'long', a.root/'a', a.cutoff, True)
