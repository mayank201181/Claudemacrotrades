"""Run python tests/history_export.py to verify every cell using both spreadsheet readers."""
import csv
from datetime import date
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from zipfile import ZipFile

import openpyxl


def check_workbook(path, expected):
    with ZipFile(path) as z:
        assert z.testzip() is None
    book = openpyxl.load_workbook(path, read_only=True, data_only=False)
    assert book.sheetnames == list(expected)
    cells = 0
    for name, rows in expected.items():
        sheet = book[name]
        for n, (row, target) in enumerate(zip(sheet.values, rows, strict=True), 1):
            row = list(row)
            if n > 13:
                row[0] = row[0].date().isoformat()
            assert row == target, (name, n, row, target)
            cells += len(target)
    book.close()
    return cells


def check_cases(root):
    subprocess.run(['node', str(Path(__file__).with_suffix('.cjs')), str(root)], check=True)
    output = root / 'roundtrip'
    output.mkdir()
    soffice = shutil.which('soffice') or shutil.which('libreoffice')
    subprocess.run([soffice, '-env:UserInstallation=' + (root/'profile').as_uri(), '--headless',
                    '--convert-to', 'xlsx', '--outdir', str(output), str(root/'year.xlsx'),
                    str(root/'max.xlsx')], check=True, timeout=120)
    for case in ('year','max'):
        items = json.loads((root/f'{case}.json').read_text())
        columns = ['Instrument','Primary','Primary URL','Earlier source','Earlier URL',
                   'Check source','Check URL','Convention','Unit','Splice','Roll','As of']
        expected, union = {}, set()
        closes = [[v] for v in columns] + [['Date']]
        aligned, csv_cells = [], 0
        for item in items:
            meta, data = item['meta'], item['data']
            name, unit = meta['id'], meta['unit']
            primary = f"{meta['source']} · {meta['symbol']} · {meta['primary_first']} – {meta['last']} · {meta['source_note']}"
            prefix = f"{meta['prefix']} · {data['d'][0]} – {meta['prefix_last']} · {meta['prefix_note']}"
            checked = 'Checked' if meta['checked'] else 'Unchecked'
            second = f"{meta['second']} · {checked} · {meta['second_source_note']}"
            splice = meta['prefix'] if meta['bar_type'] == 'close' else 'Close only'
            details = [name + ' · ' + meta['name'], primary, meta['source_url'],
                       prefix if meta['prefix'] else 'None', meta['prefix_url'] or 'None',
                       second if meta['second'] else 'None', meta['second_source_url'] or 'None', 'None', unit,
                       splice + ' before ' + meta['splice'] if meta['splice'] else 'None',
                       meta['roll_note'] or 'None', meta['last']]
            for row, value in zip(closes[:-1], details, strict=True):
                row.append(value)
            closes[-1].append(f'{name} ({unit})')
            headers = ['Date'] + [f'{k} ({unit})' for k in ('Open','High','Low','Close')]
            rows = [[day, *(data[field][i] for field in 'ohlc')] for i,day in enumerate(data['d'])
                    if date.fromisoformat(item['from']) <= date.fromisoformat(day) <= date.fromisoformat(item['to'])]
            expected[name] = [[k,v,None,None,None] for k,v in zip(columns, details, strict=True)] + [headers] + rows
            union.update(r[0] for r in rows)
            aligned.append({r[0]:r[4] for r in rows})
            with (root/f'{case}-{name}.csv').open(newline='', encoding='utf-8-sig') as stream:
                parsed = csv.reader(stream)
                for k,v in zip(columns,details,strict=True):
                    protected = "'" + v if v.startswith('=') else v
                    assert next(parsed) == [k, protected, '', '', '']
                assert next(parsed) == headers
                for actual, target in zip(parsed, rows, strict=True):
                    assert [actual[0], *(float(v) if v else None for v in actual[1:])] == target
                csv_cells += (len(rows)+len(columns)+1)*len(headers)
        expected['Closes'] = closes + [[day, *(series.get(day) for series in aligned)] for day in sorted(union)]
        for folder in [root,output]:
            cells = check_workbook(folder/f'{case}.xlsx', expected)
        print(f'{case}: {len(items)} series, {len(union)} dates, {cells} XLSX cells per reader, {csv_cells} CSV cells')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as directory:
        check_cases(Path(directory))
