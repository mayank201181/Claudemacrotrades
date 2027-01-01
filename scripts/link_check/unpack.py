"""python3 -I unpack.py data.json RESULT_FILE...   puts the saved answers of the SQL reads in README.md into one data.json."""
import json, sys
out={}
for p in sys.argv[2:]:
    t=open(p,encoding='utf-8').read()
    try: t=json.loads(t)['result']
    except Exception: pass
    s=t.index('[{"data"'); d,_=json.JSONDecoder().raw_decode(t[s:]); out.update(d[0]['data'])
json.dump(out,open(sys.argv[1],'w'),ensure_ascii=False); print({k:(len(v) if hasattr(v,'__len__') else v) for k,v in out.items()})
