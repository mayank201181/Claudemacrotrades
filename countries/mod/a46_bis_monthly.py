"""BIS monthly domestic-currency series. Check every dimension before emitting numeric points."""
import calendar
import csv
import io
from datetime import date


def parse(body, row):
    p = row['params']
    dimensions = p['dimensions']
    result = {}
    for record in csv.DictReader(io.StringIO(body.decode('utf-8-sig'))):
        if any(record.get(name) != expected for name, expected in dimensions.items()):
            continue
        if record['UNIT_MULT'] != str(p['unit_multiplier']):
            raise ValueError('BIS changed its reported unit scale')
        year, month = map(int, record['TIME_PERIOD'].split('-'))
        end = date(year, month, calendar.monthrange(year, month)[1]).isoformat()
        if end in result:
            raise ValueError('Several observations in one month for the selected BIS series')
        result[end] = float(record['OBS_VALUE'])
    if not result:
        raise ValueError('BIS did not return the requested national series')
    if p.get('transform') == 'growth_12m':
        levels = {key[:7]: value for key, value in result.items()}
        breaks = p.get('a46', {}).get('breaks', [])
        out = []
        for day, value in sorted(result.items()):
            previous = str(int(day[:4]) - 1) + day[4:7]
            if previous in levels and levels[previous] and not any(previous < changed <= day[:7] for changed in breaks):
                out.append((day, 100 * (value / levels[previous] - 1)))
        return out
    return sorted(result.items())
