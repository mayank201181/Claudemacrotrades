"""Use the first calendar day as the reference-period label for national surveys released during their reporting month."""
import importlib
def native(row):
    return importlib.import_module(row['params']['a36_native_reader'])
def discover(body,row):
    return native(row).discover(body,row)
def discover_second(body,row):
    return native(row).discover_second(body,row)
def parse(body,row):
    for when,value in native(row).parse(body,row):
        yield str(when)[:7]+'-01',value
