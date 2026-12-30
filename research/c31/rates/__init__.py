"""Digest-pinned government ten-year histories. See README for timing limits."""
from pathlib import Path

from .readers import Capture, CLOCK, HERE, read_10y


def build(work, offline=False, publish=False, verify=False):
    """Save local bp panels externally. Publication is explicit and price-free."""
    from ..markets.acquire import save

    if publish and verify:
        raise ValueError('Choose publish or verify')
    work = Path(work).resolve()
    panel = work / 'panel'
    if any(p == HERE.parents[2] or HERE.parents[2] in p.parents
           for p in (panel.resolve(), (work / 'rates' / 'cache').resolve())):
        raise ValueError('Price cache and output must be outside the checkout')
    panel.mkdir(parents=True, exist_ok=True)
    read = Capture(work / 'rates' / 'cache', offline=offline)
    marks, refs = read_10y(read)
    if set(marks) != set(CLOCK):
        raise ValueError('Incomplete C31 10Y coverage')
    hashes = {key: save(key, x, panel) for key, x in marks.items()}
    if publish or verify:
        from .audit import ledgers

        for name, table in ledgers(read, marks, refs, hashes, work / 'rates').items():
            target = HERE / name
            body = table.to_csv(index=False, float_format='%.6g', lineterminator='\n').encode()
            if verify:
                if body != target.read_bytes():
                    raise ValueError(f'10Y replay changed {name}')
            else:
                target.write_bytes(body)
    return hashes
