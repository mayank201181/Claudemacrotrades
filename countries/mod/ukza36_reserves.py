"""HM Treasury UK government gross official reserves, including gold and IMF assets."""
from xml.etree import ElementTree
from ukza36_native import month_end
from ukza36_reserve_history import HISTORY

def parse(content,row):
    series=next(t for t in ElementTree.fromstring(content).iter() if t.get('INDICATOR')=='CG_RAFA_USD' and t.get('FREQ')=='M' and t.get('REF_AREA')=='GB' and t.get('UNIT_MULT')=='6')
    live={}
    for ob in series:
        if ob.get('OBS_VALUE') is None:continue
        y,m=map(int,ob.get('TIME_PERIOD').split('-'));live[month_end(y,m)]=float(ob.get('OBS_VALUE'))
    if not live:raise ValueError('Missing UK government gross official reserves')
    return sorted(({**HISTORY,**live}).items())
