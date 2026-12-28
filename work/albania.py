"""Albanian census tables on the 2011 and 2023 INSTAT geographies."""
from collections import Counter, defaultdict
from pathlib import Path
import json

import shapely as geo
from shapely.geometry import shape, Point

from balkan_tables import normal
from city_returns import cells
from local_areas import merge
from official_areas import LOCAL
from regional import projected, outline
from settlement_repairs import record
from spatial import read

BASE = Path('v27/raw')
# Keep the named categories as published. Home language differs from
# mother tongue. The 2023 table contains no breakdown of other languages.
TABLES = {
    (2011,'N'): ('albania-ethnic-comm2011.htm','al gr rm ar mk eg me ot refuse na',
                 (2800138,2312356,24243,8301,8266,5512,3368,366,2644,390938,44144)),
    (2011,'L'): ('albania-lang-comm2011.htm','al gr mk rm ot na',
                 (2800138,2765610,15196,4443,4025,7021,3843)),
    (2023,'N'): ('albania-ethnic2023.htm','al gr eg rm bg bs ar mk sr me ot alMixed alNone refuse na',
                 (2402113,2186917,23485,12375,9813,7057,2963,2459,2281,584,511,3798,770,1142,13507,134451)),
    (2023,'U'): ('albania-lang2023sl.htm','al ot alSeveral refuse na',
                 (2402113,2187788,37033,13719,29120,134453)),
}


def table(year, measure):
    file,labels,control = TABLES[year,measure]
    path = (Path('bal') if year==2011 else BASE)/file
    counties = {}
    local = {}
    sums = defaultdict(Counter)
    for line,html in enumerate(path.read_text(encoding='utf-8-sig').splitlines(),1):
        if not html.startswith(('<tr><th>','<tr><td>')):continue
        name,total,*values = cells(html)
        if line==14:
            assert (int(total),*map(int,values))==control
            continue
        heading = year==2023 or '<th>' in html
        if heading:
            county = name.upper()
        v = Counter({k:int(n) for k,n in zip(labels.split(),values,strict=True) if n not in ('0','-','*')})
        undisclosed = int(total)-sum(v.values())
        if undisclosed:
            assert not heading and '*' in values and undisclosed>0
            v['su'] = undisclosed
        if heading:
            assert county not in counties
            counties[county] = record(year,measure,'wAL'+str(year)+measure,v,line,county)
        else:
            assert (county,name) not in local
            local[county,name] = record(year,measure,'+AL2011'+measure,v,line,name+' · '+county)
            sums[county].update(v)
    assert len(counties)==12 and len(local)==(373 if year==2011 else 0)
    # Every published cell must be compatible with the county control.
    # Do not backfill an individual's answer from a suppressed cell.
    check = Counter()
    for county,r in counties.items():
        v = Counter(dict(zip(r[4][::2],r[4][1::2])))
        if year==2011:
            observed = sums[county]
            assert sum(observed.values())==r[3]
            assert all(observed[k]<=v[k] for k in labels.split())
        check.update(v)
    assert (sum(check.values()),*(check[k] for k in labels.split()))==control
    return counties,local


def geography(year):
    features = json.loads((BASE/f'al{year}.geojson').read_bytes())['features']
    assert len(features)==373
    for f in features:
        yield f['properties'],projected(shape(f['geometry']))


def matches(name, row):
    other = row['commune_n']
    if normal(name)==normal(other):return True
    if name.startswith('QENDËR '):
        return other=='QENDËR' or name=='QENDËR LESKOVIK' and other=='LESKOVIK'
    return (row['prefecture'],name,other) in {
        ('KUKËS','FAJZË','FAJZA'),('SHKODËR','GUR I ZI','GURI I ZI')
    }


def generate(data):
    data['labels'].update(alMixed='Mixed affiliation',alNone='No affiliation',alSeveral='Several languages')
    for (year,measure),(file,_,_) in TABLES.items():
        src = 'wAL'+str(year)+measure
        note = ('Published county total including all 2011 communes. Withheld local figures remain grouped in the local view.'
                if year==2011 else 'The census publishes this breakdown for the county. No village shares are inferred.')
        if measure=='U':note += ' The question concerns the language usually spoken at home.'
        data['ext'][src] = ['Population Statistics','Albania','County','https://pop-stat.mashke.org/'+file,
                            'municipal' if year==2011 else 'pop',note]
    county_n,local_n = table(2011,'N')
    county_l,local_l = table(2011,'L')
    latest_n,_ = table(2023,'N')
    latest_u,_ = table(2023,'U')
    assert set(local_n)==set(local_l)
    assert set(county_n)==set(county_l)==set(latest_n)==set(latest_u)

    # Dissolve all administrative units from one edition. The county
    # published for each 2011 commune is checked against its 2023 successor.
    counties = defaultdict(list)
    totals = Counter()
    codes = {}
    pieces = []
    names = []
    for row,g in geography(2023):
        county = row['emri_qarku']
        code = row['kodi_qarku']
        assert codes.setdefault(county,code)==code
        counties[code].append(g)
        totals[county] += row['popullsia']
        names.append(county)
        pieces.append(g)
    tree = geo.STRtree(pieces)
    assert len(set(codes.values()))==len(codes)==12
    areas = {code:(county.title(),merge(counties[code])) for county,code in codes.items()}
    templates = outline('AL',2023,areas,{})
    for county,code in codes.items():
        unit = 'UAL23_'+code
        pid = 'TOT'+unit
        rows = [county_n[county],county_l[county],latest_n[county],latest_u[county]]
        assert rows[0][3]==rows[1][3] and rows[2][3]==rows[3][3]==totals[county]
        name,x,y = templates[unit][:3]
        data['municipal'][unit] = pid
        data['census'].append([name+' County','', 'Albania',x,y,rows,pid,''])
        data['links'][pid] = {r[2]:[unit,'county'] for r in rows}
        templates[unit][0] = name+' County'
    data['tiles'].update(templates)

    # Replace the earlier point-only sample as a whole. Preserve the old
    # point ID and coordinates only where the actual commune contains them.
    old = {}
    for p in read('census'):
        if not any(r[2].startswith('+AL2011') for r in p[5]):continue
        assert {r[2]for r in p[5]}=={'+AL2011N','+AL2011L'}
        for r in p[5]:
            data['withdraw'].append([p[6],r[2],r[5]])
            if r[1]=='N':old[r[5]]=p
    assert len(old)==206
    candidates = defaultdict(list)
    for row,g in geography(2011):
        candidates[row['prefecture'],int(float(row['population']))].append((row,g))
    areas = {}
    points = {}
    owners = set()
    retained = 0
    for (county,name),r in local_n.items():
        lang = local_l[county,name]
        assert r[3]==lang[3]
        (row,g), = [(q,polygon)for q,polygon in candidates[county,r[3]] if matches(name,q)]
        k = row['ogc_fid']
        assert k not in areas
        # The largest geographic intersection must be unique across the
        # country. No commune crosses into a different comparison county.
        j = max(tree.query(g),key=lambda j:g.intersection(pieces[j]).area)
        assert j not in owners and names[j]==county
        owners.add(j)
        unit = 'UAL11_'+k
        data['owners'][unit] = 'UAL23_'+codes[county]
        prior = old.pop(r[5],None)
        seat = prior and g.covers(Point(*LOCAL(*prior[3:5])))
        if prior:
            assert prior[5][0][3]==r[3]
        label = name.title()
        areas[k] = label,g
        if seat:
            retained += 1
        points[k] = [label,county.title(),[r,lang],prior if seat else None]
    assert not old and len(areas)==len(owners)==373
    pids = {k:p[3][6] if p[3] else 'AL11_'+k for k,p in points.items()}
    templates = outline('AL',2011,areas,pids)
    for k,(label,county,rows,prior) in points.items():
        unit = 'UAL11_'+k
        x,y = prior[3:5] if prior else templates[unit][1:3]
        pid = pids[k]
        other = prior[0] if prior and label!=prior[0] else ''
        data['census'].append([label,other,county+' · Albania',x,y,rows,pid,prior[7] if prior else ''])
        data['links'][pid] = {r[2]:[unit,'commune'] for r in rows}
    data['tiles'].update(templates)
    print('Albania',len(points),'communes,',retained,'confirmed previous locations,',len(counties),'county comparisons')
