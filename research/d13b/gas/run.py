"""Run from any directory with python -B. First populate the cache with inputs.py."""
import json
from inputs import BASE
from cases import sources, ledgers
import randomize
import diagnose
from chart import chart


def main():
    curve,events,frames = sources()
    cases,paths = ledgers(curve, events, frames)
    stats = diagnose.fresh(cases)
    comp = frames['TTF=F'][['close']].rename(columns={'close':'M1'})
    stats.update(randomize.run(curve, comp, events))
    stats.update(diagnose.matches(curve,events,cases))
    grid = diagnose.fragility(curve,cases)
    diagnose.path_summary(curve,cases)
    diagnose.now(curve,frames,cases)
    diagnose.strips(frames)
    diagnose.storage_update()
    chart(cases,paths)
    cell = grid[(grid.start==-1)&(grid.end==1)].set_index('sample')
    assert (cell.loc['all13',['hits','n']].to_numpy()==[11,13]).all()
    assert (cell.loc['linked',['hits','n']].to_numpy()==[stats['hits'],stats['n']]).all()
    assert stats['base_n']==5361 and stats['base_hits']+stats['flat']==2755
    assert stats['shuffles']>=10000 and stats['family']==940
    result = json.dumps(stats,indent=2,allow_nan=False)
    (BASE/'stats.json').write_text(result+'\n')
    print(result)


if __name__=='__main__':
    main()
