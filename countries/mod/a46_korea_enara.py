"""Monthly Bank of Korea ECOS series in the Korean government's national indicator table."""
import calendar
from datetime import date
from html.parser import HTMLParser
import re

class Table(HTMLParser):
    def __init__(self, body):
        super().__init__()
        self.rows, self.cells, self.cell = [], [], None
        self.feed(body.decode('utf-8-sig'))
    def handle_starttag(self, tag, attrs):
        if tag == 'tr':
            self.cells = []
        if tag in ('td', 'th'):
            self.cell = [dict(attrs).get('item-id', ''), []]
    def handle_data(self, data):
        if self.cell is not None:
            self.cell[1].append(data)
    def handle_endtag(self, tag):
        if tag in ('td','th') and self.cell is not None:
            self.cells.append((self.cell[0], ''.join(self.cell[1]).strip()))
            self.cell = None
        if tag == 'tr' and self.cells:
            self.rows.append(self.cells)

def parse(body, row):
    target, field = (row['params'][key] for key in ('series','measure'))
    concept = None
    lookup = {'level':'평잔','yoy':'평잔증가율(%)'}
    for cells in Table(body).rows:
        labels=[value for key,value in cells if key.startswith('C')]
        for label in labels:
            if label in ('본원통화','M1','M2','Lf'):
                concept=label
        if concept != target or lookup[field] not in labels:
            continue
        for key,value in cells:
            if re.fullmatch(r'\d{6}M', key) and value not in ('','-'):
                year,month=int(key[:4]),int(key[4:6])
                yield date(year,month,calendar.monthrange(year,month)[1]).isoformat(),float(value.replace(',',''))
