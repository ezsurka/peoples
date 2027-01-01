"""Select whole observations for the interactive edition, without altering research inputs."""
from collections import Counter, defaultdict
from functools import lru_cache
import gzip
import math
import json
import re
from pathlib import Path

ROOT = Path('extent')
FULL = set('AL AT BA BG CZ GR HR HU MD ME MK RO RS SI SK XK YU'.split())
PARTS = set('IT-BOL IT-TRS IT-VG PL-GAL UA-BUK UA-GAL UA-ZAK'.split())
COUNTRIES = FULL | {'IT', 'PL', 'UA', 'TR'}
# Hlučín north of the old frontier was outside the Dual Monarchy.
# Keep the point test for modern Czech as well as Polish and Ukrainian returns.
WHOLE = (FULL - {'CZ'}) | {'EL'}
NATIONAL = re.compile(r'^[+wx]?('+'|'.join(sorted(WHOLE))+r')\d')
HISTORICAL = ('+Boh10', '+tyrovora10', '+Gal00', 'wPMR', 'xYU', 'tkuk', 'wTR1927L')



@lru_cache(maxsize=1)
def edges():
    # A horizontal ray only needs the segments spanning its latitude band.
    buckets = defaultdict(list)
    for ring in json.loads(gzip.decompress((ROOT/'selection.gz').read_bytes())):
        for (x,y),(u,v) in zip(ring, ring[1:]):
            if y != v:
                for i in range(int(min(y,v)*100), int(max(y,v)*100)+1):
                    buckets[i].append((x,y,u,v))
    return dict(buckets)


def inside(x,y):
    odd = False
    for a,b,c,d in edges().get(int(y*100), ()):
        if (b>y) != (d>y) and x < a+(c-a)*(y-b)/(d-b):
            odd = not odd
    return odd


def select(values, ids):
    return {k:v for k,v in values.items() if k in ids}


def reduce_map(data):
    data.update(json.loads(gzip.decompress((ROOT/'context.gz').read_bytes())))
    data['cities'] = [p for p in data['cities'] if inside(p[1],p[2])]
    def eligible(p):
        # A published national locality can lie on a delta, pier or small
        # island missing from the preview coastline. Do not lose that return.
        if any(NATIONAL.match(r[2]) or r[2].startswith(HISTORICAL) for r in p[5]):
            return True
        if not inside(p[3],p[4]):
            return False
        # Homonymous imperial district seats can be geocoded far away.
        # Exclude an out-of-scope district if its assigned point is also
        # outside its own source polygon's bounding box (e.g. Ostrów).
        link=data['official']['links'].get(p[6],{}).get('xRU1897L')
        if not link:
            return True
        row=data['official']['tiles'][link[0]]
        if inside(*row[1:3]):
            return True
        x=p[3]*10000
        y=-math.degrees(math.asinh(math.tan(math.radians(p[4]))))*10000
        return any(min(ring[::2])<=x<=max(ring[::2]) and min(ring[1::2])<=y<=max(ring[1::2])
                   for ring,*holes in row[-1])
    data['census'] = [p for p in data['census'] if eligible(p)]
    ids = {p[6] for p in data['census']}
    if not data.get('chapter'):
        script=Path('site/atlas.js').read_text()
        data['mapMenu']=sorted(ids.intersection(re.findall(r",'c','([^']+)'",script)))
        areas=script.split('const regions={')[1].split('};')[0]
        data['mapAreas']=['basin','empire','balkan','romania','galicia']
        for k,l,b,r,t in re.findall(r"(\w+):\['[^']+',(-?[\d.]+),(-?[\d.]+),(-?[\d.]+),(-?[\d.]+)\]", areas):
            if inside((float(l)+float(r))/2,(float(t)+float(b))/2):
                data['mapAreas'].append(k)
    geo, fixed, spatial = data['official'], data['fixed'], data['spatial']
    geo['links'] = select(geo['links'],ids)
    spatial['targets'] = select(spatial['targets'],ids)
    spatial['named'] = select(spatial['named'],ids)
    spatial['anchors'] = {k:v for k,v in spatial['anchors'].items() if inside(v[1],v[2])}
    # A selected seat can need an off-centre parent or a detached part.
    # Retain geometry dependencies, never the parent’s unrelated census rows.
    cells = ids | set(spatial['targets'].values()) | set(spatial['anchors'])
    cells.update(link[0] for refs in geo['links'].values() for link in refs.values())
    cells.update(k for k,v in geo['tiles'].items() if v[4] in WHOLE or inside(v[1],v[2]) and v[4]!='CH')
    for layer in data['localAreas'].values():
        cells.update(layer)
    spatial['parents'] = select(spatial['parents'],cells)
    cells.update(spatial['parents'].values())
    common=data.get('common',{})
    unions=data['partition']['unions']
    for k,g in unions.items():
        if not g.get('swiss') and g['anchor'] in cells:
            cells.add(k)
    cells.update('RO56_'+k for k in data['communes'] if k in ids)
    divided=data['frontiers'].get('divided',{})
    for k,v in divided.items():
        if v[0] in cells:
            cells.add(k)
    while True:
        count = len(cells)
        for k in list(cells):
            for links in (fixed['owners'],common.get('parents',{})):
                if k in links:
                    cells.add(links[k])
            if k in unions:
                cells.update(unions[k]['units'])
            if k in common.get('areas',{}):
                cells.update(common['areas'][k][0])
            cells.update(fixed['units'].get(k,[]))
        if count == len(cells):
            break
    for k in ('tiles','vintages','unions'):
        geo[k]=select(geo.get(k,{}),cells)
    data['partition']['unions']=select(unions,cells)
    data['partition']['clipped']=select(data['partition'].get('clipped',{}),cells)
    data['partition']['cores']=select(data['partition']['cores'],cells)
    data['partition']['seats']=select(data['partition']['seats'],ids)
    for k in common:
        common[k]=select(common[k],cells)
    data['communes']=select(data['communes'],ids)
    data['frontiers']['divided']={k:v for k,v in divided.items() if k in cells and
                                  (v[0] in spatial['anchors'] or v[0] in ids)}
    data['frontiers']['edits']=select(data['frontiers']['edits'],cells)
    data['swiss']={}
    data['comparisons']=select(data['comparisons'],cells)
    for k in ('owners','extra','units','edits'):
        fixed[k]=select(fixed.get(k,{}),cells)
    if 'refinements' in data:
        for k in ('areas','local','namesakes'):
            data['refinements'][k]=select(data['refinements'][k],cells)
        for k in ('local','areas'):
            data['borderFills'][k]=select(data['borderFills'][k],cells)
    if 'placeNames' in data:
        data['placeNames']['places']=select(data['placeNames']['places'],cells)
    print('Map selection',data.get('chapter','atlas'),len(ids),'places,',len(geo['tiles']),'official outlines')
    return (ROOT/'modern.bin').read_bytes()


def regional(data):
    for key in ('countryReturns','countrySurveys','countryRates'):
        # Never put a whole Polish, Italian, Ukrainian or Turkish total on the
        # included fragment of the country. Only its separate regional series fit.
        data[key]={k:v for k,v in data[key].items() if (k.split('-')[0] in FULL or k in PARTS) and inside(v[1],v[2])}
    data['countryPartitions']=select(data['countryPartitions'],data['countryReturns'])
    sources=Counter(r[2] for p in data['census'] for r in p[5])
    data['additions']=select(data['additions'],sources)
    totals=Counter()
    for p in data['census']:
        for row in p[5]:
            if row[2] in data['additions']:
                totals[row[2]]+=row[3]
    for k,m in data['additions'].items():
        m['rows']=sources[k]
        m['population']=totals[k]
    for key in ('countryReturns','countrySurveys','countryRates'):
        sources.update(r[2] for row in data[key].values() for r in row[3])
    sources.update(row[2] for rows in data['countryPartitions'].values() for _,row in rows)
    sources.update(r[2] for rows in data['communeReturns'].values() for r in rows.values())
    data['ext']=select(data['ext'],sources)
    index=data['dataIndex']
    index['national']=[k for k in index['national'] if k in FULL]
    index['names']=select(index['names'],COUNTRIES)
    index['reviewed']={
        kind:{marker:years for marker,years in entries.items() if marker.split('-')[0] in FULL}
        for kind,entries in index['reviewed'].items()
    }
    index['added']=[k for k in index['added'] if k.split('-')[1] in FULL]

