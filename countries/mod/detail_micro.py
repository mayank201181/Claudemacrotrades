"""Dated series from Eurostat JSON-stat and OECD SDMX, using publisher selection keys."""
import calendar,csv,io,json,math,re
from functools import lru_cache
from datetime import date

def period(value):
    year=int(value[:4])
    if len(value)==4:return date(year,12,31).isoformat()
    part=value[5:]
    month=3*int(part[1:]) if part.startswith('Q') else int(part.lstrip('M'))
    return date(year,month,calendar.monthrange(year,month)[1]).isoformat()

@lru_cache(maxsize=3)
def es_data(body):return json.loads(body)
@lru_cache(maxsize=3)
def oc_data(body):return list(csv.DictReader(io.StringIO(body.decode('utf-8-sig'))))
def ilo_rows(rows,keys):
    """ILOSTAT rplumber CSV (type=both) -> SDMX-CSV rows. sdmx.ilo.org answers 403 to cloud runners since 14 Dec 2026.
    The flow, frequency and classification are fixed by the request URL; SOURCE is matched by area, because rplumber
    labels sources in English where the SDMX feed used the survey's own name, so an area with two sources is refused."""
    area=keys.get('REF_AREA');mine=[r for r in rows if r.get('ref_area')==area]
    if len({r.get('source') for r in mine})>1:raise ValueError('ILO area has more than one source: '+str(area))
    out=[]
    for r in mine:
        t=r['time'];t=t[:4]+'-'+t[4:] if len(t)>4 and t[4] in 'QM' else t
        out.append({**{k:v for k,v in keys.items()},'TIME_PERIOD':t,'OBS_VALUE':r.get('obs_value',''),'OBS_STATUS':r.get('obs_status','')})
    return out
def parse(body,row):
    p=row['params']
    if p.get('format')=='es':
        j=es_data(body); dims=j['id'];indices={k:j['dimension'][k]['category']['index'] for k in dims}; coords=[]
        for k in dims:
            if k=='time':coords.append(0);continue
            value=p['keys'].get(k)
            if value is None:
                if len(indices[k])!=1:raise ValueError('Ambiguous Eurostat dimension '+k)
                value=next(iter(indices[k]))
            if value not in indices[k]:return []
            coords.append(indices[k][value])
        out={}
        for code,t in indices['time'].items():
            coords[dims.index('time')]=t; idx=0
            for n,pos in zip(j['size'],coords):idx=idx*n+pos
            values=j['value'];v=values.get(str(idx)) if isinstance(values,dict) else values[idx]
            if v is not None:out[period(code)]=float(v)
    else:
        out={};rows=oc_data(body)
        if rows and 'ref_area' in rows[0]:rows=ilo_rows(rows,p['keys'])
        for r in rows:
            if any(r.get(k)!=v for k,v in p['keys'].items()):continue
            if r.get('OBS_STATUS') in ['L','M'] or not r.get('OBS_VALUE'):continue
            d=period(r['TIME_PERIOD']);v=float(r['OBS_VALUE'])*(10**int(r.get('UNIT_MULT',0) or 0) if p.get('natural_unit') else p.get('scale',1))
            if d in out and v!=out[d]:raise ValueError('series dimension collision')
            if math.isfinite(v):out[d]=v
    if p.get('difference') or p.get('growth_months'):
        months=p.get('step_months') or p['growth_months'];new={}
        for d,v in out.items():
            y,m=map(int,d[:7].split('-'));yy,mm=divmod(y*12+m-1-months,12);prev=date(yy,mm+1,calendar.monthrange(yy,mm+1)[1]).isoformat()
            if prev in out and (out[prev] or not p.get('growth_months')):new[d]=round(100*(v/out[prev]-1) if p.get('growth_months') else v-out[prev],7)
        out=new
    return sorted(out.items())
