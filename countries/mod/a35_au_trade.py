"""Australian national merchandise import/exports, by customs valuation or destination."""
import a35_anz
import a35_au_accounts


def discover(body,row):
    p=row['params']
    row['_exports']=a35_anz.raw_series(body,dict(kind='abs',series=p['exports_code']))
    return p['other_series_url']


def discover_second(body,row):
    p=row['params']
    imports=a35_anz.raw_series(body,dict(kind='abs',series=p['other_code']))
    row['_native']={d:n-imports[d] for d,n in row['_exports'].items() if d in imports}
    return p['second_url']


def parse(body,row):
    p=row['params']
    if p['measure']=='share':
        china=a35_anz.raw_series(body,dict(kind='abs',series=p['other_code']))
        return sorted((d,china[d]/val*100) for d,val in row['_exports'].items() if val and d in china)
    return a35_au_accounts.parse(body,row)
