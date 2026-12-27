"""Assign the dated census rows to official local units, leaving original IDs intact."""
from collections import Counter, defaultdict
from pathlib import Path
import json
import re
import zipfile

import numpy as np
from pyproj import Transformer
import shapefile
import shapely as geo
from shapely.geometry import shape
from local_areas import merge, pack
from spatial import labels

root=Path('built')
FINE_2011={'AT','LT','MK','EE','BG'}
CURRENT={'PL','RO','HU','SK','CZ','BG','SI','HR','RS','AL','EE','EL'}
GEO=Transformer.from_crs(3035,4326,always_xy=True).transform
LOCAL=Transformer.from_crs(4326,3035,always_xy=True).transform


def load(key):
    return json.load(open(root/(key+'.json')))


def edition(r):
    y,s=r[0],r[2]
    # Keep census-specific geometry (including GISta's own linked series),
    # and never assign a district's entire population to its seat.
    if s.startswith('wPL'):return 'PL',2021
    if s.startswith(('v','RO','RC','wRO')):return 'RO',2021
    if s.startswith(('HU','wHU')):return 'HU',2021
    if s.startswith(('SK','wSK','tksk')):return 'SK',2021
    if s.startswith(('CZ','+CZ')):return 'CZ',2021
    if s.startswith(('SI','+SI','tksi')):return 'SI',2021
    if s.startswith(('HR','+HR')):return 'HR',2021
    if s.startswith(('RS','+RS','tkva','wYV')):return 'RS',2021
    if s.startswith('+MK'):return 'MK',2011
    if s.startswith('+AL'):return 'AL',2021
    if s.startswith('+BG'):return 'BG',2021 if y==2021 else 2011
    if s.startswith('+GR'):return 'EL',2021
    if s in ('wAT011','wAT012'):return 'AT',2011
    if s.startswith('wEE'):return 'EE',2021 if y==2021 else 2011
    if s.startswith('wLT'):return 'LT',2011
    if s.startswith('wLV'):return 'LV',2021


def layers():
    for path,t,states in [('v9/lau21.zip',2021,CURRENT),('v11/raw/lau2011.zip',2011,FINE_2011)]:
        with shapefile.Reader(path) as src:
            for row in src.iterRecords():
                co=row['CNTR_CODE']
                if co not in states:continue
                code=row['LAU_ID']
                assert row['YEAR']==t and row['GISCO_ID']==co+'_'+code
                g=shape(src.shape(row.oid).__geo_interface__)
                yield (co,t),code,row['LAU_NAME'],g
    # Latvia's State Land Service provides parishes and towns below the
    # municipality level. Use the complete geometry before simplification.
    with zipfile.ZipFile('v11/raw/lv2021.zip') as archive:
        rows=json.loads(archive.read('geoBoundaries-LVA-ADM2.geojson'))['features']
        assert len(rows)==589
        for row in rows:
            a=row['properties']
            g=geo.transform(shape(row['geometry']),LOCAL,interleaved=False)
            yield ('LV',2021),a['shapeID'],a['shapeName'],g


def variants(p):
    for name,folded in labels(p):
        yield name,folded
        # The Latvian land registry abbreviates the parish suffix.
        if name.endswith((' pagasts',' pag.')):
            yield name.rsplit(' ',1)[0],folded.rsplit(' ',1)[0]


def village_codes(ps):
    # Commune headings in the village census resolve points near a shared
    # edge. A match needs the full village name and 2011 resident count,
    # then the commune name and county in the 2021 administrative register.
    from augment import romanian, tablerows
    codes=defaultdict(set)
    for feature in json.load(open('v11/raw/ispmn-ro.json'))['features']:
        row=feature['properties']
        codes[romanian(row['megye']),romanian(row['uat_ro'])].add(str(row['sirsup']))
    villages=defaultdict(set)
    county=parent=''
    for j,k,row in tablerows('ro2011.html'):
        if k=='region':
            county=romanian(row[0]);parent=''
        elif k=='parent':
            parent=romanian(row[0])
        elif k=='data' and row[1].isdecimal():
            units=codes[county,parent]
            if len(units)==1:
                villages[romanian(row[0]),int(row[1])].update(units)
    result={}
    for p in ps:
        for r in p[5]:
            if r[2] not in ('RO2011','wRO2011N'):continue
            found=villages[romanian(p[0]),r[3]]
            if len(found)==1:result[p[6]]=next(iter(found))
    return result


def generate():
    ps=load('census')
    ro=load('roCodes')
    village=village_codes(ps)
    cases=defaultdict(lambda:defaultdict(set))
    for p in ps:
        for r in p[5]:
            group=edition(r)
            if group:cases[group][p[6]].add(r[2])
    atlas={p[6]:p for p in ps}
    raw=defaultdict(dict)
    for group,k,name,g in layers():
        assert k not in raw[group] and name
        raw[group][k]=(name,merge([g]))
    assert set(raw)==set(cases)
    tiles={};links=defaultdict(dict);reasons=Counter()
    for (co,t),areas in sorted(raw.items()):
        group=co,t
        rowset=cases[group]
        keys=list(areas)
        shapes=[areas[k][1] for k in keys]
        index=geo.STRtree(shapes)
        codes={};options=defaultdict(list)
        if co=='PL':
            # GISCO codes embed the voivodeship (positions 5–6), followed
            # later by powiat and gmina (positions 10–13). GUS adds type.
            codes={k[4:6]+k[9:13]:k for k in keys if len(k)==13}
            assert len(codes)==len(keys)==2477
        for k,(label,g) in areas.items():
            for n,f in set(variants([label,''])):options[f].append((n,k))
        matched=defaultdict(list);counts=Counter()
        for pid,sources in sorted(rowset.items()):
            p=atlas[pid]
            point=geo.Point(*LOCAL(*p[3:5]))
            covered={keys[i] for i in index.query(point,predicate='covered_by')}
            rule='';k=None
            if co=='PL':
                r=next((r for r in p[5] if r[2]=='wPL21X'),None)
                if r:
                    ter=re.search(r'TERYT (\d{7})$',r[6]).group(1)
                    k=codes[ter[:6]];rule='TERYT'
            elif co=='RO' and pid in ro:
                k=ro[pid];rule='SIRUTA'
            elif co=='RO' and pid in village and areas[village[pid]][1].distance(point)<=2500:
                k=village[pid];rule='parent'
            elif co=='AT':
                r=next(r for r in p[5] if r[2] in sources)
                m=re.search(r' · (\d{5}) ',r[6])
                if m and m[1] in areas:
                    k=m[1];rule='GKZ'
            if not k:
                candidates=[]
                for name,plain in set(variants(p)):
                    for other,k2 in options.get(plain,()):
                        geom=areas[k2][1]
                        # Never pull an unrelated homonym across a frontier.
                        # Outside a unit, require both a near edge and a
                        # representative location within the 10 km ceiling.
                        inside=k2 in covered
                        if not inside and geom.distance(point)>2500:continue
                        gap=geom.representative_point().distance(point)
                        if not inside and gap>10000:continue
                        candidates.append((name!=other,not inside,gap,k2))
                if candidates:
                    folded,_,gap,k=min(candidates)
                    rule='accent' if folded else 'exact'
                elif len(covered)==1:
                    k=next(iter(covered));rule='inside'
            if k is None:
                counts['skipped']+=1
                continue
            assert k in areas,(co,k)
            if k not in covered:counts['outside']+=1
            id='U'+co+str(t)[2:]+'_'+k
            counts[rule]+=1;reasons[rule]+=1
            matched[id].append((pid,k,rule))
            for s in sorted(sources):links[pid][s]=[id,rule]
        if co=='PL':assert counts['TERYT']==len(matched)==2477
        if co=='RO':assert counts['SIRUTA']==len(matched)==3181
        print(co,t,'mapped',len(matched),'of',len(areas),dict(counts),flush=True)
        groups={};anchors={}
        for id,items in sorted(matched.items()):
            k=items[0][1]
            name,g=areas[k]
            # Use an independently verified municipal seat if there is one.
            # Otherwise keep a separate display point strictly inside the tile.
            choices=[pid for pid,_,why in items if why in ('TERYT','SIRUTA','GKZ')]
            if not choices:choices=[pid for pid,_,why in items if why in ('exact','accent')]
            seat=choices[0] if len(choices)==1 else None
            loc=max(g.geoms,key=lambda f:f.area) if g.geom_type=='MultiPolygon' else g
            x,y=GEO(*loc.representative_point().coords[0])
            anchors[id]=[name,'','',round(x,5),round(y,5)]
            groups[id]=[g]
            tiles[id]=[name,round(x,5),round(y,5),t,co,k,seat]
        packed=pack(groups,3035,anchors)
        for id,pieces in packed.items():tiles[id].append(pieces)
    print('Official tiles',len(tiles),'places',len(links),'methods',reasons)
    val={'tiles':tiles,'links':links}
    (root/'official.json').write_text(json.dumps(val,ensure_ascii=False,separators=(',',':')))


if __name__=='__main__':generate()
