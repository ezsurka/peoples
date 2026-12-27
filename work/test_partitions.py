"""Verify the comparison outlines as rendered, including independent map editions."""
from spatial import read, polygon
import numpy as np
import shapely as geo

def verify():
    tiles=read('official')['tiles']
    swiss=read('swiss')
    index=read('partition')
    keys=sorted(read('comparisons'))
    def rings(k):
        if k in index['clipped']:
            return index['clipped'][k]
        if k in index['unions']:
            return index['unions'][k]['rings']
        if k.startswith('F'):
            return swiss[k[1:]][3]
        return tiles[k][7]

    shapes=np.array([geo.union_all([polygon(r) for r in rings(k)]).buffer(0) for k in keys])
    assert geo.is_valid(shapes).all() and (geo.area(shapes)>0).all()
    i,j=geo.STRtree(shapes).query(shapes,predicate='intersects')
    a,b=i[i<j],j[i<j]
    areas=geo.area(geo.intersection(shapes[a],shapes[b]))
    # One coordinate step is 0.0001 projected degrees. Ignore only
    # floating-point noise from re-reading fractional intersections.
    collisions=[(keys[x],keys[y],float(v)) for x,y,v in zip(a,b,areas) if v>1e-6]
    print('Outlines',len(keys),'intersecting pairs checked',len(a),'overlaps',len(collisions))
    assert not collisions,collisions[:8]

if __name__=='__main__':
    verify()
