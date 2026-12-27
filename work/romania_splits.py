"""Reconstruct larger Romanian 1956 returns from published village membership.

The 1956 ethnic table is tabulated on 1992 commune geography. A village
population check is independent of its commune's nationality breakdown.
"""
import json
import re
from collections import defaultdict
from pathlib import Path

import shapely
from link_places import norm
from spatial import polygon, read


def commune_tables():
    for path in sorted(Path('pdf').glob('??.txt')):
        current = None
        for page, block in enumerate(path.read_text().split('\f'), 1):
            for line in block.splitlines():
                t = ' '.join(line.split())
                if re.match('^(Municipiul|Ora[șş]ul|Comuna) ', t):
                    if current:
                        yield current
                    name = re.split(' [–-] ', t)[0].split(' ', 1)[1]
                    current = ['v'+path.stem, page, name, [], None]
                if not current:
                    continue
                villages = current[3]
                if re.match(r'^\d+\. ', t):
                    village = re.sub(r'\([a-z]\)', '', t.split(' ', 1)[1])
                    villages.append([re.split(' [–-] ', village)[0], page, 0])
                m = re.match(r'1956(n?) (\d+)', t)
                if m:
                    if villages:
                        villages[-1][2] = int(m[2])
                    elif m[1]:
                        current[4] = int(m[2])
        if current:
            yield current


def dissolve(tiles, units):
    pieces = [polygon(rings) for uid in units for rings in tiles[uid][7]]
    merged = shapely.union_all(pieces, grid_size=1)
    assert merged.is_valid and merged.area > 0
    return [[[round(x) for pt in loop.coords for x in pt]
             for loop in (p.exterior, *p.interiors)]
            for p in shapely.get_parts(merged) if p.geom_type=='Polygon']


def generate():
    data = read('official')
    links, tiles = data['links'], data['tiles']
    members, totals, units = (defaultdict(set) for _ in range(3))
    for p in read('census'):
        k = p[6]
        for r in p[5]:
            if len(r[2])!=3 or not r[2].startswith('v'):
                continue
            unit = links.get(k, {}).get(r[2], [None])[0]
            members[r[2], norm(r[6])].add((r[5],unit,k))
            units[unit].add(k)
            for m in p[5]:
                if m[2]=='RC1956':
                    totals[r[2],norm(r[6]),m[3]].add(k)
    output, used = {}, set()
    for source,page,name,villages,pop in commune_tables():
        keys = totals.get((source,norm(name),pop))
        if not keys or len(keys)!=1 or not villages:
            continue
        if pop!=sum(v[2] for v in villages) or not all(v[2]>0 for v in villages):
            continue
        seat, = keys
        counts = {}
        for label,pn,n in villages:
            rows = {(uid,k) for p,uid,k in members[source,norm(label)] if abs(p-pn)<=1}
            if len(rows)!=1:
                break
            uid,k = rows.pop()
            if not uid or k in counts:
                break
            counts[k] = [uid,n]
        if len(counts)!=len(villages):
            continue
        ids = sorted({v[0] for v in counts.values()})
        if len(ids)<2 or set.union(*(units[i] for i in ids))!=set(counts):
            continue
        # A frontier village inside a neighbouring county is insufficient
        # evidence to include that entire municipality (e.g. Valea Uzului).
        if not all(tiles[uid][6] in counts for uid in ids):
            continue
        # A wider return can only replace an entire set of smaller footprints.
        assert seat in counts and not used.intersection(ids)
        assert [k for k in counts if 'RC1956' in links[k]]==[seat]
        used.update(ids)
        output[seat] = dict(source=source,page=page,units=ids,villages=counts,
                            rings=dissolve(tiles,ids))
    assert len(output)==49 and len(used)==102
    Path('built/communes.json').write_text(json.dumps(output,separators=(',',':')))
    print('Larger 1956 returns',len(output),'cover',len(used),'modern areas')


if __name__=='__main__':
    generate()
