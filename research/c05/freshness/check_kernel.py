"""Report exact indicator kernel fingerprints for old-proof compatibility review."""

from hashlib import sha256
from pathlib import Path

from technicals.indicator_retention import spec_hash

if __name__ == "__main__":
    directory = Path("technicals")
    digest = sha256()
    for name in ("indicators.md", "indicators.py", "signals.py", "data.py"):
        digest.update((directory / name).read_bytes())
    print("current", digest.hexdigest())
    for s in ("DE2Y", "DE10Y", "JP10Y", "US10Y"):
        print(s, spec_hash(s))
