"""SARB current account as a percentage of GDP, using seasonal annual rates for both."""
import json


def points(body):
    return {r['Period'][:10]:float(r['Value']) for r in json.loads(body) if r.get('Value') is not None}


def discover(body, row):
    row['_ca'] = points(body)
    return row['params']['gdp']


def parse(body, row):
    gdp = points(body)
    return sorted((d,ca/gdp[d]*100) for d,ca in row['_ca'].items() if gdp.get(d))
