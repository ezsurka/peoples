"""Croatia-Slavonia in MSK 1, pp. 458–483, population present by mother tongue.

Reference names and IDs use the GISta political commune index where possible.
Keep the combined Serbian and Croatian column intact. No language inferred
from religion and no allocation of residents by land area.
"""
import csv
from collections import defaultdict
from pathlib import Path

GROUPS = ('hu', 'de', 'sk', 'ro', 'rt', 'sc', 'ot')
# Population, Hungarian, German, Slovak, Romanian, Ruthenian,
# Serbian & Croatian, Other. County totals exclude the four independent cities.
CONTROLS = {
    '65': (302209,14050,4217,156,2,27,268705,15052),
    '66': (209341,60,134,10,1,0,208909,227),
    '67': (228452,601,512,58,3,4,224586,2688),
    '68': (229361,13762,12965,1245,269,181,183112,17827),
    '69': (366660,22783,59941,11330,461,4323,262693,5129),
    '70': (267929,630,797,51,0,2,264022,2427),
    '71': (218171,31001,31141,4169,2,93,146505,5260),
    '72': (480240,1598,1784,101,3,2,469954,6798),
    'H6900001': (15079,756,7086,85,140,22,6649,341),
    'H7000001': (12930,438,858,75,1,2,10739,817),
    'H7100001': (24930,2297,12436,109,19,1,9511,557),
    'H7200001': (61002,2805,4250,87,19,16,46195,7630),
}


def totals(rows):
    return tuple(map(sum,zip(*rows)))


def read_rows():
    controls = defaultdict(list)
    by_place = defaultdict(list)
    outlines = {}
    claimed = {}
    with Path('croatia-1900.csv').open(encoding='utf-8') as file:
        rows = csv.reader(file)
        next(rows)
        for county,pdf,page,name,pid,refs,*values in rows:
            counts = tuple(map(int,values))
            assert len(counts)==8 and min(counts)>=0 and counts[0]==sum(counts[1:])
            assert int(page)==2*(int(pdf)-29)+1 and 258<=int(pdf)<=270
            controls[pid if pid in CONTROLS else county].append(counts)
            # Pračno has no secure match to a 1910 reference unit.
            if not pid:
                assert name=='Pračno' and not refs
                continue
            assert outlines.setdefault(pid,refs)==refs
            for key in refs.split('|') if refs else ():
                assert key.startswith('H'+county) and claimed.setdefault(key,pid)==pid
            by_place[pid].append((name,int(pdf),int(page),counts))

    assert {k:totals(v) for k,v in controls.items()}==CONTROLS
    assert sum(map(len,controls.values()))==533
    assert totals(CONTROLS.values())==(2416304,90781,136121,17476,920,4673,2101580,64753)
    # Karlovac and Slatina absorbed smaller units. Keep the individual rows in
    # the CSV, combine the components only once for the 1910 reference map.
    assert {k:len(v) for k,v in by_place.items() if len(v)>1}=={'H7216000':3,'H7105004':2}
    for pid,entries in by_place.items():
        _,pdf,page,_ = entries[-1]
        pop,*vals = totals(e[3] for e in entries)
        pairs = sorted(zip(GROUPS,vals),key=lambda kv:(-kv[1],kv[0]))
        labels = ' + '.join(e[0] for e in entries)
        pages = sorted({e[2] for e in entries})
        if len(pages)>1:
            labels += ' · pp. '+', '.join(map(str,pages))
        keys = outlines[pid].split('|') if outlines[pid] else []
        # A multi-commune footprint must never share the identity of its seat.
        uid = 'C00'+pid if len(keys)>1 else keys[0] if keys else None
        row = [1900,'L','hr00',pop,[x for k,n in pairs if n for x in (k,n)],pdf,labels,page,uid]
        yield pid,row,keys


def generate(data):
    import shapely as geo
    from spatial import polygon, read
    from partition import encode

    places = {p[6]:p for p in read('census')}
    prov = dict(read('prov'))
    data['hrTiles'] = {}
    data['hrUnions'] = {}
    for pid,row,keys in read_rows():
        p = places[pid]
        assert not any(r[0]==1900 for r in p[5])
        data['amendments'].setdefault(pid,[]).append(row)
        if len(keys)<=1:
            continue
        shape = geo.union_all([polygon(ring) for k in keys for ring in prov[k]])
        assert shape.is_valid and not shape.is_empty
        parts = [[[int(v) for v in ring] for ring in poly] for poly in encode(shape)]
        uid = row[8]
        data['hrUnions'][uid] = keys
        data['hrTiles'][uid] = [p[0],p[3],p[4],1910,'', ' + '.join(keys),pid,parts]

    # The 1910 map contains Zengg, but its point was missing. Both censuses
    # can use the existing Senj location inside that same polygon.
    with Path('hr.csv').open(encoding='utf-8') as file:
        senj, = [r for r in csv.reader(file) if r[0]=='H6610000']
    assert read('spatial')['targets']['HR3191055']=='H6610000'
    assert list(map(int,senj[17:25]))==[7,12,1,0,0,3126,80,70] and int(senj[3])==3296
    data['amendments']['HR3191055'].append([1910,'L','hr',3296,['hr',3126,'sr',80,'ot',70,'de',12,'hu',7,'sk',1]])
    print('Croatia-Slavonia 1900',len(list(read_rows())),'mapped returns,',len(data['hrTiles']),'joined outlines')
