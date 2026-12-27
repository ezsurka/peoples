"""Swiss Federal Statistical Office, individual language returns and G0 municipal geography."""
import csv
import json
import re
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import numpy as np
from pyproj import Transformer
import shapefile
from shapely.geometry import LineString, shape, Point

ROOT = Path('built')
FILENAME = 'v7/ch.csv'
GEO = 'v7/chHist.zip'
PORTAL = 'https://statistik.admin.ch/en/asset/32067221'
LANGUAGES = {'Langue - Allemand':'de', 'Langue - Français':'fr', 'Langue - Italien':'it',
             'Langue - Romanche':'roh', 'Langue - Langue non nationale':'nonch'}
TOT = {'Population présente - Total', 'Population résidante - Total'}
WGS = Transformer.from_crs(2056, 4326, always_xy=True)
YEARS = [1880, 1888, 1900, 1910, 1920, 1930, 1941, 1950, 1960, 1970, 1980, 1990, 2000]


def tables():
    rows = defaultdict(dict)
    with open(FILENAME, encoding='utf-8-sig', newline='') as stream:
        for i, row in enumerate(csv.reader(stream), 1):
            # The 1860 and 1870 language observations count households. Do not mix
            # those with people or use the later harmonised survey subsamples.
            measure = row[9]
            if (measure not in LANGUAGES and measure not in TOT) or not 1880 <= int(row[0]) <= 2000:
                continue
            key = (int(row[0]), int(row[1]), row[2], row[6], int(row[8]))
            assert key[0] in YEARS and measure not in rows.get(key, {})
            if row[-1] != 'A':
                assert key[:3] == (1980, 714, 'Vellerat') and row[-1]=='S'
                continue
            rows[key][measure] = (int(row[10]), i)
    return rows


def match(reader, rows):
    # A historic ID can have successive outlines and some IDs in the statistics
    # refer to a successor. Check names and dates too. 7700 is a placeholder for
    # localities that ceased to exist under that name before national numbering.
    hist = {}
    named = defaultdict(list)
    for r in reader.iterRecords():
        if r.CODE_ISO != 'CH' or r.GARTE != 11:
            continue
        for y in YEARS:
            if r.VALID_FROM <= date(y, 12, 1) <= r.VALID_TO:
                assert (y, r.GDEHISTID) not in hist
                hist[y, r.GDEHISTID] = r
                named[y, r.KTKZ, r.GDENAME].append(r)
    result = {}
    used = set()
    for key in sorted(rows):
        year, code, name, canton, h = key
        candidates = named[year, canton, name]
        geom = hist.get((year, h))
        if len(candidates) == 1:
            geom = candidates[0]
        assert geom and geom.KTKZ==canton and geom.GDENR in (code,7700), key
        if name != geom.GDENAME:
            assert (name,geom.GDENAME) in {('Walenstadt','Wallenstadt'),('Möriken-Wildegg','Möriken')}
            assert geom.GDEHISTID==h
        assert (year, geom.oid) not in used
        used.add((year,geom.oid))
        result[key] = geom
    print(len(result),'matched municipalities,',sum(k[4]!=r.GDEHISTID for k,r in result.items()),'historic ID differences')
    return result


def outlines(reader, matched):
    # Simplify shared arcs at the same junctions in both directions. Keep holes
    # and detached parts. The points for charts come from E_CNTR and N_CNTR.
    shapes = {}
    neighbors = {}
    for q in matched.values():
        idx = q.oid
        if idx in shapes:
            continue
        g = shape(reader.shape(idx).__geo_interface__)
        parts = [g] if g.geom_type=='Polygon' else list(g.geoms)
        shapes[idx] = (q,parts)
        for part in parts:
            for ring in [part.exterior, *part.interiors]:
                points=list(ring.coords)[:-1]
                for i,b in enumerate(points):
                    a,c=points[i-1],points[(i+1)%len(points)]
                    pair=(a,c) if a<c else (c,a)
                    if neighbors.setdefault(b,pair)!=pair:
                        neighbors[b]=None

    def ring_coords(ring):
        pts = list(ring.coords)
        joins = [j for j,v in enumerate(pts[:-1]) if neighbors[v] is None]
        if len(joins) < 2:
            simple = list(ring.simplify(16, preserve_topology=True).coords)
        else:
            simple = []
            for start,end in zip(joins,joins[1:]+joins[:1]):
                seg = pts[start:end+1] if end>start else pts[start:-1]+pts[:end+1]
                reverse = seg[0]>seg[-1]
                if reverse:
                    seg.reverse()
                if len(seg)>2:
                    seg=list(LineString(seg).simplify(16, preserve_topology=False).coords)
                if reverse:
                    seg.reverse()
                simple.extend(seg[:-1])
            simple.append(simple[0])
            if len(simple)<4:
                simple=pts
        x,y = WGS.transform(*np.array(simple).T)
        xy=np.column_stack((x, -np.rad2deg(np.arcsinh(np.tan(np.deg2rad(y))))))
        return np.rint(xy*10000).astype(int).ravel().tolist()

    out={}
    fallback=0
    for idx,(r,parts) in sorted(shapes.items()):
        pt=Point(r.E_CNTR,r.N_CNTR)
        if not any(poly.covers(pt) for poly in parts):
            pt=max(parts,key=lambda p:p.area).representative_point()
            fallback+=1
        x,y=WGS.transform(pt.x,pt.y)
        out[idx]=[round(x,5),round(y,5),r.GDEHISTID,
                  [[ring_coords(ring) for ring in [poly.exterior,*poly.interiors]] for poly in parts]]
    print(len(out),'dated outlines,',fallback,'inside-point fallbacks')
    return out


def read(key):
    return json.loads((ROOT/(key+'.json')).read_text())


def put(key, value):
    (ROOT/(key+'.json')).write_text(json.dumps(value,ensure_ascii=False,separators=(',',':')))


def main():
    raw=tables()
    with shapefile.Reader(GEO) as f:
        matched=match(f,raw)
        geo=outlines(f,matched)
    labels=read('extraLabels')
    labels.update(roh='Romansh',nonch='Non-national languages')
    counts, totals = Counter(), Counter()
    municipalities={}
    for key,r in matched.items():
        year,k,name,canton,h=key
        row=raw[key]
        total=row['Population présente - Total' if year==1880 else 'Population résidante - Total'][0]
        vals=sorted(((v,row[title][0]) for title,v in LANGUAGES.items()),key=lambda t:-t[1])
        assert len(row)==6 and total==sum(v for _,v in vals) and min(v for _,v in vals)>=0 and total>0
        series=municipalities.setdefault(k,[])
        assert not series or series[-1][0]<year
        vals=[a for group,n in vals if n for a in (group,n)]
        series.append([year,'L','wCH'+str(year),total,vals,row['Langue - Allemand'][1],
                       f'{name} · {canton} · BFS {k} · {h}',r.oid])
        counts[year]+=1
        totals[year]+=total
    assert len(municipalities)==3370 and sum(counts.values())==40277
    # Follow the census table's municipal code through changes of name or
    # area. Join renumbered series only when the name (without a canton
    # qualifier) and the official centre match and the dates are disjoint.
    def identity(r):
        name=re.sub(r' \([A-Z]{2}\)$','',r[6].split(' · ')[0])
        return name,tuple(geo[r[7]][:2])
    series_by_name=defaultdict(list)
    for k,series in municipalities.items():
        for r in series:
            series_by_name[identity(r)].append((k,r))
    # In Thurgau several successors inherited the number of a different,
    # contemporary municipality. Prefer the same name and centre, then group
    # renames and centre moves only for codes with disjoint reporting years.
    merged=defaultdict(list)
    for rows in series_by_name.values():
        rows.sort(key=lambda t:t[1][0])
        assert len({r[0] for _,r in rows})==len(rows)
        merged[rows[-1][0]].append([r for _,r in rows])
    municipalities={}
    for k,ls in sorted(merged.items()):
        assigned=set()
        for series in sorted(ls,key=lambda v:-v[-1][0]):
            dates={r[0] for r in series}
            if dates & assigned:
                municipalities[str(k)+'-'+str(series[-1][7])]=series
            else:
                municipalities.setdefault(str(k),[]).extend(series)
                assigned.update(dates)
    for series in municipalities.values():
        series.sort(key=lambda r:r[0])
    assert sum(map(len,municipalities.values()))==40277
    print(len(municipalities),'individual histories')
    ext=read('ext')
    titles=read('tableTitles')
    files=dict(csv.reader(open('sources.tsv'),delimiter='\t'))
    with open('additional-tables.csv',newline='') as stream:
        manifest=[r for r in csv.reader(stream) if not r[0].startswith('wCH')]
    for year in YEARS:
        key='wCH'+str(year)
        measure='Mother tongue' if year<=1980 else 'Main language'
        desc=('People present on census day.' if year==1880 else 'Resident population.')+' The five original language columns sum to this total. Municipality codes can persist through mergers and changes of name.'
        ext[key]=['Swiss Federal Statistical Office','Switzerland','Municipality',PORTAL,'swiss',desc]
        titles[key]=f'{year} · Municipality · {measure}'
        manifest.append([key,'Switzerland',year,measure,'Municipality',ext[key][0],files[FILENAME],'',counts[year],0,0,0,0,0,int(year==1980),desc])
        print(year,counts[year],totals[year])
    places=[p for p in read('census') if not p[5][0][2].startswith('wCH')]
    for k,series in sorted(municipalities.items()):
        x,y=geo[series[-1][7]][:2]
        names=list(dict.fromkeys(r[6].split(' · ')[0] for r in reversed(series)))
        places.append([names[0],names[1] if len(names)>1 else '',series[-1][6].split(' · ')[1],x,y,series,'CH'+str(k),None])
    put('census',places)
    put('swiss',geo)
    put('extraLabels',labels)
    put('ext',ext)
    put('tableTitles',titles)
    with open('additional-tables.csv','w',newline='') as stream:
        csv.writer(stream).writerows(manifest)


if __name__=='__main__':
    main()
