"""Shared source lookup for dated Japanese issuer disclosures. No price inputs."""
import csv
from datetime import date
import json
from pathlib import Path

if __package__:
    from . import indices_buybacks as jp
else:
    import indices_buybacks as jp


class Filings:
    """Look up by file ID only inside the pinned public TDnet release lists."""
    def __init__(self, cache: Path, documents: Path | None = None):
        self.docs = documents or cache / 'japan'
        jp.lists(cache)
        folders = json.loads((cache / 'tekigikaizi.json').read_bytes())['tree']
        self.records = {}
        self.texts = {}
        for folder in folders:
            key = folder['path']
            if not (key[:8].isnumeric() and folder['type'] == 'tree'):
                continue
            filename = f'tekigikaizi/{key}/manifest.json'
            published = json.loads((cache / filename).read_bytes())
            assert key[:8] == published['date']
            for r in published['items']:
                if r['status'] == 'uploaded':
                    self.records[r['file_id']] = dict(r, day=date.fromisoformat(published['date']),
                                                      manifest=jp.BASE + filename)

    def day(self, fid):
        return self.records[fid]['day']

    def source(self, *ids):
        return '|'.join(jp.url(self.records[fid]) for fid in dict.fromkeys(ids) if fid)

    def public(self, *ids):
        return '|'.join(dict.fromkeys(self.records[fid]['manifest'] for fid in ids if fid))

    def text(self, fid):
        if fid not in self.texts:
            self.texts[fid] = jp.doc(self.records[fid], self.docs)
        return self.texts[fid]

    def check(self, fid, code, *terms):
        assert self.records[fid]['ticker'] == code
        text = self.text(fid)
        for phrase in terms:
            assert phrase in text, (fid, phrase)
        return text

    def latest(self, *ids):
        return max((fid for fid in ids if fid),
                   key=lambda f: (self.day(f), self.records[f]['time'], f))


def authorisations():
    with (jp.OUT / 'indices_buybacks_windows.csv').open(encoding='utf-8') as f:
        data = list(csv.DictReader(f))
    result = {r['filing']: r for r in data}
    assert len(result) == len(data)
    return result
