"""Bundle the validated regional editions, index their extents, and audit emitted rings."""
from pathlib import Path
import json,sys,math
from collections import defaultdict
import shapely as geo
from refine_areas import inventory,geometry,encode,check


def minimised(shape):
    # Overlay intersections introduce collinear vertices at every crossing.
    # Drop only those vertices with less than a micrometre of deviation.
    g=shape.simplify(1e-8,preserve_topology=True)
    if not g.is_valid or g.symmetric_difference(shape).area>1e-5:g=shape
    return [[[int(x) if x.is_integer() else x for x in ring] for ring in part] for part in encode(g)]


def combine(paths,verify):
    output={'calendars':{},'counts':{},'areas':{}}
    if verify:
        fixed,base,_=inventory()
        checked=set()
    for path in sorted(paths):
        data=json.loads(path.read_text())
        output['calendars'].update(data['calendars'])
        output['counts'].update(data['counts'])
        editions=defaultdict(dict)
        for k,variants in data['areas'].items():
            assert k not in output['areas']
            for v in variants:
                dates,source,edition,children,parts=v
                g=geometry(parts)
                v[4]=minimised(g)
                final=geometry(v[4])
                v.append([math.floor(b) if i<2 else math.ceil(b) for i,b in enumerate(final.bounds)])
                if verify:
                    assert final.area>0 and final.is_valid
                    assert len(set(children))==len(children)>0
                    for date in dates:
                        assert k not in editions[date]
                        editions[date][k]=final
            output['areas'][k]=variants
        for t,changed in sorted(editions.items()):
            signature=tuple((k,id(g)) for k,g in changed.items())
            if signature not in checked:check(changed,base)
            checked.add(signature)
            assert len(changed)==data['counts'][path.stem][str(t)][0]
        print(path.stem,len(data['areas']),'owners',len(editions),'editions checked',flush=True)
    return output


if __name__=='__main__':
    data=combine(Path(sys.argv[1]).glob('*.json'),'--verify' in sys.argv)
    print('Regional layers',len(data['counts']),'areas',len(data['areas']),'variants',sum(map(len,data['areas'].values())))
    Path(sys.argv[2]).write_text(json.dumps(data,separators=(',',':'),ensure_ascii=False))
