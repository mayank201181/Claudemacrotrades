"""Short publisher tail for an A30 row whose long history remains with its original source."""
import importlib
def original(row):
 p=row['params'];original_row={**row,**row.get('_national_state',{}),'params':p['reader_params'],'indicator':p.get('reader_indicator') or row['indicator'],'module':p['reader'],'splice_into':row.get('splice_into') or row.get('replaces') or ''}
 return importlib.import_module(p['reader']),original_row
def _discover(name,body,row):
 reader,native=original(row)
 result=getattr(reader,name)(body,native)
 # Production passes one mutable row through discovery and a shallow copy to parse.
 # Preserve intermediate national numerators, release links and revision flags per row.
 row['_national_state']={k:v for k,v in native.items() if k not in row or (k.startswith('_') and k!='_national_state')}
 return result
def discover(body,row):
 return _discover('discover',body,row)
def discover_second(body,row):
 return _discover('discover_second',body,row)
def parse(body,row):
 reader,native=original(row);observations={}
 for date,value in reader.parse(body,native):
  date=str(date)
  if date in observations and observations[date]!=value:raise ValueError('Conflicting publisher entries at '+date)
  observations[date]=value
 ordered=sorted(observations.items());n=row['params']['window_periods']
 return ordered[-n:] if n else ordered
