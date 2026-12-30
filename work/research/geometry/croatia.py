"""Aggregate the remaining 1900 returns on the unclaimed contiguous 1910 cells."""
import csv
import gzip
import json
from boundaries import ROOT, MAP, geo, decode, tile

# Name, 1900 reporting places, 1910 outline components. The overlapping
# changes around Zagreb cannot be resolved to three separate footprints.
GROUPS = [
    ('Požeški Brestovac', ['H6805007'], ['H6805007','H6805010','H6805012']),
    ('Rešetari', ['H6806008'], ['H6806007','H6806008']),
    ('Odra, Sesvete i Šestine', ['H7207005','H7215003','H7215006'],
     ['H7207005','H7215003','H7215005','H7215006'])
]


def build():
    root = ROOT.parents[1]
    with (root/'croatia-1900.csv').open() as stream:
        roster = list(csv.reader(stream))[1:]
    raw = dict(json.loads((root/'built/prov.json').read_text()))
    claimed = {k for row in roster for k in row[5].split('|') if k}
    county = {k for k in raw if k.startswith(('H68','H72')) and len(k)==8}
    unlinked = {row[4] for row in roster if row[4] and not row[5]}
    assert unlinked == {p for _,points,_ in GROUPS for p in points}
    # Mošćenica is outside these reporting groups. Pračno has no atlas point.
    assert county-claimed-{'H7208006'} == {k for _,_,keys in GROUPS for k in keys}
    additions = {}
    for name,points,keys in GROUPS:
        uid = 'C00'+points[0]
        assert not claimed.intersection(keys)
        claimed.update(keys)
        # A commune can itself contain an exclave. Require shared edges
        # between component communes, preserving the original exclaves.
        shapes = [decode(raw[k]) for k in keys]
        g = shapes.pop(0)
        while shapes:
            i = next(i for i,s in enumerate(shapes) if g.intersection(s).length>0)
            g = g.union(shapes.pop(i))
        additions[uid] = [points,keys,tile(name,1910,'',' + '.join(keys),g)]
    raw = json.dumps(additions,ensure_ascii=False,separators=(',',':')).encode()
    (MAP/'croatia.json.gz').write_bytes(gzip.compress(raw, mtime=0))


if __name__ == '__main__':
    build()
