"""Expand the audited offer concordance to dated public events.

Run with Python 3.11 or later. No network needed. See deals_verify.py for the
independent mechanical checks on the pinned public source records.
"""
import csv
from datetime import date
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIELDS = (
    'event_id family kind ccy sign date known_date knowledge label amount unit '
    'foreign_share usd_m scale_basis source known_source note'
).split()
PROXY = {
    '501': 'Target Item 5.01 change-of-control report',
    '201': 'Target Item 2.01 completion report',
    '25': 'Form 25-NSE listing withdrawal',
    '15': 'Form 15 deregistration',
    '2file': 'Transaction party Item 2.01 filing, linkage uncertain',
    'notice': 'Completion press notice',
}
CLOSE = {
    'audit': 'Legal completion explicitly identified by filing audit.',
    'steel': '8-K excerpt explicitly identifies completion.',
    'fed': 'RBC resolution plan explicitly identifies completion.',
    'action': 'Corporate action archive cites effective day from an 8-K.',
    'td': 'Issuer confirms the completion day in a TDnet filing.',
    'press': 'Reported completion from a dated public summary, secondary evidence.',
}
CANCEL = {
    '102': 'Item 1.02 termination filing. No settlement.',
    'abandoned': 'Termination reported by the issuer. No settlement.',
}


def urls(*items):
    return '|'.join(dict.fromkeys(s for item in items for s in item.split('|') if s))


def expand(case):
    """One name across stages. Face value is an inclusion check, never FX volume."""
    r = case
    assert Decimal(r['screen_usd_m']) > 5000
    assert r['sign'] in ('0', '1')
    assert bool(r['endpoint']) == bool(r['evidence'])
    terms = urls(r['source'], r['screen_source'])
    financing = r['financing']
    caveat = r['caveat']
    filing = r['terms_by']
    announced = r['announcement']

    def event(stage, day, known, knowledge, src, known_src, note, signed=True):
        date.fromisoformat(day)
        if known:
            date.fromisoformat(known)
            assert known <= day or knowledge == 'post'
        else:
            assert knowledge == 'unknown'
        assert src
        return dict(event_id=f"deal_{r['case']}_{stage}", family='takeover',
                    kind='takeover_' + stage, ccy=r['ccy'],
                    sign=int(r['sign']) if signed else 0, date=day, known_date=known,
                    knowledge=knowledge, label=r['label'], scale_basis='none',
                    source=src, known_source=known_src if known_src != src else '',
                    note=note.strip())

    if announced:
        # A first bid may predate the consideration used in the screen. Do not
        # backdate the signed terms or use the later price as a size predictor.
        mode = ('unknown' if not filing else 'post' if filing > announced else 'exact')
        known_src = r['announcement_source'] if mode == 'exact' else r['finance_source']
        if mode == 'post' and not known_src:
            known_src = r['announcement_source'] if r['case'] == 'spectris' else (
                'https://raw.githubusercontent.com/AlessandroRadice/'
                'Mergers-and-acquisitions-long-run-performance/'
                'ed179158a7d4fd36195449a07a0a9f94c333e771/data/subs.json.gz'
            )
        note = ' '.join(x for x in (r['terms'], caveat) if x)
        yield event('announce', announced, filing, mode,
                    urls(r['announcement_source'], terms), known_src, note)
    else:
        # Late disclosures without the first bid date are coverage only.
        assert filing
        yield event('disclosure', filing, filing, 'by', urls(r['announcement_source'], terms),
                    '', 'Filing date only, first announcement missing. ' + r['terms'], False)
    if r['finance']:
        known = r['finance_by']
        day = r['finance']
        mode = 'unknown' if not known else 'post' if known > day else 'by'
        yield event('finance', day, known, mode, r['source'], r['finance_source'],
                    financing + ' Commitment or disclosure only. No verified currency purchase.')
    if r.get('draw'):
        assert r['finance'] <= r['draw'] <= r['draw_by']
        yield event('draw', r['draw'], r['draw_by'], 'post', r['finance_source'], '',
                    'USD 6.5bn bridge drawn to fund USD acquisition, repayment and costs. '
                    'No JPY sale implied.', False)
    if r['first_estimate']:
        yield event('expected', r['first_estimate'], announced, 'exact', r['source'], '',
                    'Initial estimated settlement subject to extension. No proof of execution.')
    if r['endpoint']:
        stage = r['evidence']
        day, known = r['endpoint'], r['public_by']
        assert day > (announced or filing) or stage in CANCEL
        if stage in PROXY:
            kind = 'proxy'
            description = PROXY[stage] + '. Filing or notice day only. Legal close unconfirmed.'
        elif stage in CLOSE:
            kind = 'close'
            description = CLOSE[stage] + ' No ex ante confirmation of this day.'
        else:
            kind = 'cancel'
            description = CANCEL[stage]
        note = ' '.join(x for x in (description, caveat) if x)
        yield event(kind, day, known, 'post' if known else 'unknown',
                    r['endpoint_source'], '', note, kind != 'cancel')


def build():
    with (HERE / 'deals_evidence.csv').open(encoding='utf-8', newline='') as stream:
        records = list(csv.DictReader(stream))
    assert len(records) == len({r['case'] for r in records}) == len({r['label'] for r in records})
    rows = [event for record in records for event in expand(record)]
    assert len(rows) == len({r['event_id'] for r in rows})
    return sorted(rows, key=lambda r: (r['date'], r['event_id']))


if __name__ == '__main__':
    with (HERE / 'deals.csv').open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator='\n')
        writer.writeheader()
        writer.writerows(build())
