"""Use the atlas focus to choose complete census editions, never to crop them."""
from collections import Counter, defaultdict
import csv
from functools import lru_cache
from hashlib import sha256
import gzip
import math
import json
import re
from pathlib import Path

ROOT = Path('extent')
FULL = set('AL AT BA BG CZ GR HR HU MD ME MK RO RS SI SK XK YU'.split())
PARTS = set('IT-BOL IT-TRS IT-VG PL-GAL UA-BUK UA-GAL UA-ZAK'.split())
COUNTRIES = FULL | {'IT', 'PL', 'UA', 'TR'}
WHOLE = FULL | {'EL'}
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


def publication(url, series, year):
    # The 1921 Polish gazetteer is one enumeration issued in provincial files.
    # A publisher or a shared location alone is never evidence of a shared edition.
    path = url.split('#')[0]
    if '/poland-census-1921-ethnic/' in path:
        path = path.rsplit('/', 1)[0]
    return (path or series, year)


def project(x, y):
    return x*10000, -math.degrees(math.asinh(math.tan(math.radians(y))))*10000


@lru_cache(maxsize=1)
def focus():
    rings = [[project(*xy) for xy in ring]
             for ring in json.loads(gzip.decompress((ROOT/'selection.gz').read_bytes()))]
    xs, ys = zip(*(p for ring in rings for p in ring))
    # Spatial buckets avoid comparing a Polish district with every point
    # along the Adriatic. Values use the same Mercator grid as the outlines.
    grid = defaultdict(list)
    for ring in rings:
        for a,b in zip(ring, ring[1:]):
            for cell in boxes(a,b):
                grid[cell].append((a,b))
    return (min(xs), min(ys), max(xs), max(ys)), grid


def boxes(a,b):
    l, r = sorted((int(a[0]//1000), int(b[0]//1000)))
    t, u = sorted((int(a[1]//1000), int(b[1]//1000)))
    for i in range(l,r+1):
        for j in range(t,u+1):
            yield i,j


def side(a,b,p):
    return (b[0]-a[0])*(p[1]-a[1]) - (b[1]-a[1])*(p[0]-a[0])


def contains(rings, xy):
    x,y = xy
    odd = False
    for ring in rings:
        a,b = ring[-2:]
        for i in range(0,len(ring),2):
            c,d = ring[i:i+2]
            if (b>y) != (d>y) and x < a+(c-a)*(y-b)/(d-b):
                odd = not odd
            a,b = c,d
    return odd


def overlaps(parts):
    """Check all components and holes even if the seat lies outside the focus."""
    (l,t,r,u), grid = focus()
    for rings in parts:
        xs,ys = rings[0][::2],rings[0][1::2]
        bounds = min(xs),min(ys),max(xs),max(ys)
        x,y,X,Y = bounds
        if X<=l or Y<=t or x>=r or y>=u:
            continue
        for ring in rings:
            a = ring[-2:]
            for i in range(0,len(ring),2):
                b = ring[i:i+2]
                if inside(b[0]/10000,math.degrees(math.atan(math.sinh(math.radians(-b[1]/10000))))):
                    return True
                for cell in boxes(a,b):
                    for c,d in grid.get(cell,()):
                        if side(a,b,c)*side(a,b,d)<0 and side(c,d,a)*side(c,d,b)<0:
                            return True
                a = b
        # A small focus island may lie wholly inside a large reporting unit.
        for cell in boxes((x,y),(X,Y)):
            for c,d in grid.get(cell,()):
                if x<c[0]<X and y<c[1]<Y and contains(rings,c):
                    return True
    return False


def record_selection(audit, layer, roster, kept, reasons, links):
    """Check source identities as well as counts. No reweighting or deduplication."""
    for key, rows in roster.items():
        chosen = reasons.get(key)
        selected = kept.get(key, [])
        if selected != (rows if chosen else []):
            raise ValueError(f'Partial {layer} import for {key}')
        if audit is not None:
            series,year = key
            digest = sha256(json.dumps(rows,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
            audit.append([layer,series,year,len(rows),len(selected),chosen or 'outside focus',digest,links[key]])


def local_selection(data, audit=None):
    roster, kept, shapes = defaultdict(list), defaultdict(list), defaultdict(set)
    geo = data['official']
    reasons, links = {}, {}
    for p in data['census']:
        seat = inside(*p[3:5])
        for row in p[5]:
            year, _, source = row[:3]
            key = source,year
            roster[key].append((p[6],row))
            meta = data['ext'].get(source, ())
            links[key] = meta[3] if len(meta)>3 else ''
            if key in reasons:
                continue
            if seat:
                reasons[key] = 'location'
            elif NATIONAL.match(source) or source.startswith(HISTORICAL):
                reasons[key] = 'documented territory'
            else:
                link = geo['links'].get(p[6],{}).get(source)
                if link:
                    shapes[key].add(link[0])
    intersecting = {}
    for key, ids in shapes.items():
        if key in reasons:
            continue
        for uid in sorted(ids):
            if uid not in intersecting:
                intersecting[uid] = overlaps(geo['tiles'][uid][-1])
            if intersecting[uid]:
                reasons[key] = 'reporting boundary'
                break
    editions = {publication(links[k], *k) for k in reasons}
    for key in roster:
        if publication(links[key], *key) in editions:
            reasons.setdefault(key,'same edition')
    # A place can carry several unrelated censuses. Select observations,
    # leaving coordinates, place identifiers and original denominators intact.
    places = []
    for p in data['census']:
        rows = [r for r in p[5] if (r[2],r[0]) in reasons]
        if rows:
            places.append(p if len(rows)==len(p[5]) else [*p[:5],rows,*p[6:]])
            for r in rows:
                kept[r[2],r[0]].append((p[6],r))
    record_selection(audit, data.get('chapter','local'), roster, kept, reasons, links)
    data['census'] = places


def write_audit(data, audit, path):
    with open('census-coverage.csv',encoding='utf-8-sig') as file:
        controls = {(r['series'],int(r['year'])):r for r in csv.DictReader(file)}
    communes = defaultdict(list)
    for pid,returns in data['communeReturns'].items():
        for r in returns.values():
            communes[r[2]+'-commune',r[0]].append((pid,r))
    record_selection(audit,'commune',communes,communes,
                     {k:'reporting territory' for k in communes}, {k:'' for k in communes})
    for chapter,values in json.loads(Path('built/chapters.json').read_bytes()).items():
        values['chapter'] = chapter
        local_selection(values,audit)
    for row in audit:
        if row[0] in ('local','commune'):
            ref = controls.pop((row[1],row[2]))
            if row[3] != int(ref['observations']):
                raise ValueError(f'Incomplete import before geographic selection: {row[:5]}')
            row[-1] = ref['source_url']
    if controls:
        raise ValueError(f'Missing source editions: {sorted(controls)}')
    with path.open('w',encoding='utf-8-sig',newline='') as file:
        writer = csv.writer(file,lineterminator='\n')
        writer.writerow(['layer','series','year','imported','selected','reason','rows_sha256','source_url'])
        writer.writerows(sorted(audit,key=lambda r:(r[0],r[2],r[1])))


def reduce_map(data, audit=None):
    data['modernInfo'] = json.loads(gzip.decompress((ROOT/'context.gz').read_bytes()))['modernInfo']
    data['cities'] = [p for p in data['cities'] if inside(p[1],p[2])]
    local_selection(data,audit)

    ids = {p[6] for p in data['census']}
    if not data.get('chapter'):
        script=Path('site/atlas.js').read_text()
        data['mapMenu']=sorted(ids.intersection(re.findall(r",'c','([^']+)'",script)))
        areas=script.split('const regions={')[1].split('};')[0]
        data['mapAreas']=['basin','empire','balkan','romania','galicia','poland','pol1921','ukraine','turkey']
        for k,l,b,r,t in re.findall(r"(\w+):\['[^']+',(-?[\d.]+),(-?[\d.]+),(-?[\d.]+),(-?[\d.]+)\]", areas):
            if inside((float(l)+float(r))/2,(float(t)+float(b))/2):
                data['mapAreas'].append(k)
    geo, fixed, spatial = data['official'], data['fixed'], data['spatial']
    geo['links'] = select(geo['links'],ids)
    spatial['targets'] = select(spatial['targets'],ids)
    spatial['named'] = select(spatial['named'],ids)
    # A selected seat can need an off-centre parent or a detached part.
    # Retain geometry dependencies, never the parent’s unrelated census rows.
    cells = ids | set(spatial['targets'].values())
    cells.update(k for k,v in spatial['anchors'].items() if inside(v[1],v[2]))
    cells.update(link[0] for refs in geo['links'].values() for link in refs.values())
    cells.update(k for k,v in geo['tiles'].items() if v[4] in WHOLE | {'PL','UA'} or inside(v[1],v[2]) and v[4]!='CH')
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
    editions = data.get('refinements',{}).get('areas',{})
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
            # A dated edition with no embedded polygon looks up its single
            # local cell at draw time, even in an unreported comparison area.
            for entry in editions.get(k,()):
                if not entry[4]:
                    cells.add(entry[3][0])
        if count == len(cells):
            break
    spatial['anchors'] = select(spatial['anchors'],cells)
    for k in ('tiles','vintages','unions'):
        geo[k]=select(geo.get(k,{}),cells)
    # Allow panning to the entire geography of the selected editions, including
    # imperial districts east of the European basemap and across the antimeridian.
    west,bottom,east,top = -24,-34,65,-113
    for row in geo['tiles'].values():
        for ring,*holes in row[-1]:
            xs,ys = ring[::2],ring[1::2]
            west,east = min(west,min(xs)/10000),max(east,max(xs)/10000)
            top,bottom = min(top,min(ys)/10000),max(bottom,max(ys)/10000)
    data['panBounds'] = [west,bottom,east,top]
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
    if 'seamless' in data:
        data['seamless']=select(data['seamless'],cells)
        data['surveyContacts']={k:[i for i in v if i in cells] for k,v in data['surveyContacts'].items() if k in cells}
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


def regional(data, audit=None):
    from research.countries import PARTITIONS
    sources = Counter(r[2] for p in data['census'] for r in p[5])
    data['additions'] = select(data['additions'],sources)
    totals = Counter()
    for p in data['census']:
        for row in p[5]:
            if row[2] in data['additions']:
                totals[row[2]] += row[3]
    for key,meta in data['additions'].items():
        if (sources[key],totals[key]) != (meta['rows'],meta['population']):
            raise ValueError(f'Incomplete reporting grid for {key}')

    layers = ('countryReturns','countrySurveys','countryRates')
    editions, reasons = defaultdict(set), {}
    # Scope is the reporting territory, not the location of a national capital.
    # Preserve all countries of the same published wave and every component
    # of a partition, without pulling in unrelated years at those markers.
    for layer in layers:
        for code, point in data[layer].items():
            for year, _, source, *_ in point[3]:
                url = data['ext'][source][3]
                editions[publication(url,source,year)].add(source)
                if (code in COUNTRIES | PARTS or code.split('-')[0] in FULL
                        or code in ('IT-USE','IT-HOME','UA-HOME') or code.removesuffix('-EST') in COUNTRIES):
                    reasons[source] = 'reporting territory'
                elif inside(*point[1:3]):
                    reasons[source] = 'location'
    groups = list(editions.values())
    for (code,year,basis),members in PARTITIONS.items():
        groups.append({f'CT{k}{year}{basis}' for k in (code,*members)})
    while True:
        before = len(reasons)
        for group in groups:
            if not group.isdisjoint(reasons):
                for source in group:
                    reasons.setdefault(source,'same edition')
        if len(reasons)==before:
            break

    names = COUNTRIES | {'RU','BY','LT'}
    for layer in layers:
        roster, kept, links, selected = {}, {}, {}, {}
        for code, point in data[layer].items():
            rows = []
            for row in point[3]:
                year,_,source = row[:3]
                key = source,year
                links[key] = data['ext'][source][3]
                roster[key] = [(code,row)]
                if source in reasons:
                    rows.append(row)
                    kept[key] = [(code,row)]
                    selected[key] = reasons[source]
                    sources[source] += 1
            if rows:
                names.add(code.split('-')[0])
                data[layer][code] = [*point[:3],rows]
        data[layer] = {k:v for k,v in data[layer].items() if any(r[2] in reasons for r in v[3])}
        record_selection(audit,layer,roster,kept,selected,links)
    partitions = {}
    for code, entries in data['countryPartitions'].items():
        for members,row in entries:
            if f'CT{code}{row[0]}{row[1]}' in reasons:
                partitions.setdefault(code,[]).append([members,row])
                sources[row[2]] += 1
    data['countryPartitions'] = partitions
    sources.update(r[2] for rows in data['communeReturns'].values() for r in rows.values())
    data['ext'] = select(data['ext'],sources)
    data['dataIndex']['names'] = select(data['dataIndex']['names'],names)

