"""Census points mapped into one published polygon inventory per region."""
from collections import defaultdict, Counter
import json
from pathlib import Path
import numpy as np
import shapely as geo
from shapely.geometry import shape
from official_areas import GEO, LOCAL
from local_areas import merge, pack, parts
from spatial import labels, read

ROOT=Path('v23/raw')
CATALOG={
    'BA':('BIH3',2013,142,('+BA',)),
    'ME':('MNE1',2017,23,('+ME',)),
    'XK':('XKX2',2017,38,('+XK',)),
    'MD':('MDA1',2020,37,('wMD','wPMR04')),
    'UA':('UKR3',2021,10375,('wUA','tkuk')),
}


def projected(g):
    return merge([geo.transform(g,LOCAL,interleaved=False)])


def inventory(co):
    source,year,count,_=CATALOG[co]
    rows=json.loads((ROOT/(source+'.geojson')).read_bytes())['features']
    assert len(rows)==count
    result={}
    for row in rows:
        meta=row['properties']
        assert meta['shapeGroup']==source[:3] and meta['shapeType']=='ADM'+source[-1]
        name=meta['shapeName'].removeprefix('Municipality of ').removesuffix(' Municipality')
        code=meta['shapeID']
        assert name and code and code not in result
        result[code]=name,projected(shape(row['geometry']))
    return result


def outline(co,year,areas,seats):
    tables={};groups={};anchors={}
    for code,(name,g) in sorted(areas.items()):
        key=f'U{co}{year%100:02}_{code}'
        a=max(parts(g),key=lambda p:p.area).representative_point()
        x,y=GEO(a.x,a.y)
        anchors[key]=[name,'','',round(x,5),round(y,5)]
        groups[key]=[g]
        tables[key]=[name,round(x,5),round(y,5),year,co,code,seats.get(code)]
    shapes=pack(groups,3035,anchors)
    for k in tables:tables[k].append(shapes[k])
    return tables


def match(co,areas,places):
    src,t,_,prefix=CATALOG[co]
    codes=list(areas)
    shapes=[v[1] for v in areas.values()]
    index=geo.STRtree(shapes)
    byname=defaultdict(list)
    for j,k in enumerate(codes):
        for name,fold in labels([areas[k][0],'']):
            byname[fold].append((name,j))
    seats=defaultdict(list);counts=Counter()
    links={};coverage=defaultdict(set)
    for p in places:
        returns=[r for r in p[5] if r[2].startswith(prefix)]
        if not returns:continue
        point=geo.Point(*LOCAL(*p[3:5]))
        inside=set(index.query(point,predicate='covered_by'))
        candidates=[]
        for name,fold in labels(p):
            for other,j in byname.get(fold,()):
                dist=shapes[j].distance(point)
                if dist>2500:continue
                gap=shapes[j].representative_point().distance(point)
                if j not in inside and gap>10000:continue
                candidates.append((name!=other,j not in inside,gap,j))
        if candidates:
            folded,outside,_,j=min(candidates)
            reason='accent' if folded else 'exact'
            if outside:counts['name over point']+=1
        elif len(inside)==1:
            j=next(iter(inside));reason='inside'
        else:
            counts['unmatched']+=len(returns)
            continue
        code=codes[j];unit=f'U{co}{t%100:02}_{code}'
        if reason in ('accent','exact') and j in inside:seats[code].append(p[6])
        links[p[6]]={r[2]:[unit,reason] for r in returns}
        for r in returns:
            coverage[r[2]].add(unit)
            counts[reason]+=1
    print(co,'matches',counts,'units by table',{k:len(v)for k,v in sorted(coverage.items())},flush=True)
    return links,{k:v[0] for k,v in seats.items() if len(v)==1}


def generate():
    data={'tiles':{},'links':{}}
    ps=read('census')
    for co,(_,year,_,_) in CATALOG.items():
        areas=inventory(co)
        links,seats=match(co,areas,ps)
        data['tiles'].update(outline(co,year,areas,seats))
        for pid,sources in links.items():data['links'].setdefault(pid,{}).update(sources)
    Path('built/regional.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))


if __name__=='__main__':generate()
