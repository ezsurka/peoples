"""Check every saved historic edition against the union of its dated local tiles."""
from refine_areas import inventory,geometry
import json,shapely as geo
_,_,local=inventory()
out=json.load(open('built/refinements.json'))
repaired={}
for k,vs in out['local'].items():
    for years,rings in vs:
        g=geometry(rings)
        for t in years:
            assert (k,t) not in repaired
            repaired[k,t]=g
def cell(k,t):
    return repaired[k,t] if (k,t) in repaired else local(k,t)
print('Loaded',len(repaired))
records=0
repeated=set()
unique=set()
for k,vs in out['areas'].items():
    for years,src,v,ids,parts,bb,trim,co in vs:
        assert parts or len(ids)==1
        combined=geometry(parts) if parts else None
        known=set()
        for t in years:
            cells=[cell(i,t) for i in ids]
            stamp=tuple(id(g) for g in cells)
            if stamp in known:continue
            known.add(stamp)
            shape=combined if parts else cells[0]
            total=sum(g.area for g in cells)
            assert abs(total-shape.area)<1e-4,(k,t,total,shape.area)
            diff=(cells[0] if len(cells)==1 else geo.union_all(cells)).symmetric_difference(shape).area
            assert diff<1e-4,(k,t,diff)
            records+=1
        for t in years:
            assert (k,t) not in unique
            unique.add((k,t))
            for i in ids:
                assert (i,t) not in repeated
                repeated.add((i,t))
print('Checked', records,'distinct shapes from', len(repeated), 'cells in',len(unique),'editions')
