"""Map checked Czech, Galician and Austrian census units to the source shapes."""
from collections import defaultdict, Counter
import csv
import io
import json
from pathlib import Path
import re
import unicodedata
import zipfile

import numpy as np
from pyproj import Transformer
import shapefile
import shapely as geo
from shapely.geometry import shape
from austrian_rows import lang, variants

built = Path('built')


def records(name, fragment, crs=None):
    with zipfile.ZipFile('east/'+name+'.zip') as z:
        prefix, = [k[:-4] for k in z.namelist() if k.endswith('.shp') and fragment in k]
        origin = crs or z.read(prefix+'.prj').decode()
        with shapefile.Reader(**{ext:io.BytesIO(z.read(prefix+'.'+ext))
                                 for ext in ('shp','dbf','shx')}) as table:
            for record in table.iterShapeRecords():
                yield record.record.as_dict(), record.shape, origin


def norm(name):
    s=unicodedata.normalize('NFD',name.lower().replace('ł','l'))
    return re.sub('[^a-z0-9]','',s)


def parts(g):
    if g.geom_type=='Polygon':
        if not g.is_empty:
            yield g
    elif hasattr(g,'geoms'):
        for sub in g.geoms:
            yield from parts(sub)


def merge(group):
    repaired=[]
    for g in group:
        repaired.extend(parts(g if g.is_valid else geo.make_valid(g)))
    return geo.union_all(repaired) if len(repaired)>1 else repaired[0]


def pack(groups, origin, places):
    ids=sorted(groups)
    convert=Transformer.from_crs(origin,3857,always_xy=True).transform
    local=Transformer.from_crs(4326,origin,always_xy=True).transform
    shapes=[merge(groups[k]) for k in ids]
    offsets={k:g.distance(geo.Point(*local(*places[k][3:5]))) for k,g in zip(ids,shapes)}
    print('Shapes',len(shapes),'points outside',sum(v>0 for v in offsets.values()),
          'largest gap (m)',sorted(offsets.items(), key=lambda p:-p[1])[:5],flush=True)
    # Simplify shared borders together. A 25 m tolerance preserves small
    # settlements and keeps high-density views responsive in the browser.
    print('Vertices',sum(geo.get_num_coordinates(shapes)),flush=True)
    reduced=geo.coverage_simplify(shapes,25)
    print('Reduced vertices',sum(geo.get_num_coordinates(reduced)),flush=True)
    def ring(r):
        x,y=convert(*np.asarray(r.coords).T)
        return np.rint(np.column_stack((x,y))*(10000/111319.49079327358)*[1,-1]).astype(int).ravel().tolist()
    out={}
    for k,g,original in zip(ids,reduced,shapes):
        if not g.is_valid or g.is_empty:
            g=original.simplify(12,preserve_topology=True)
        assert not g.is_empty and g.is_valid,(k,g.geom_type)
        out[k]=[[ring(r) for r in [poly.exterior,*poly.interiors]] for poly in parts(g)]
        assert out[k]
    return out


def czech(places):
    # The source assigns modern cadastral areas to 1910 municipalities.
    # Only use the single-unit matches already accepted by expand.py.
    wanted={r[6].split(' · ')[0]:(k,r) for k,p in places.items() for r in p[5]
            if r[2] in ('+Boh10','+Mor10')}
    assert len(wanted)==8441
    groups=defaultdict(list)
    for name in ['bohemia-1910-part1of2','bohemia-1910-part2of2','moravia-1910']:
        for row,raw,crs in records(name,'cadastral',5514):
            code=row['UNIT_ID']
            if code not in wanted:
                continue
            k,r=wanted[code]
            assert row['TOTAL']==r[3] and row['N_MUNI']==1,(code,k,row['TOTAL'],r[3])
            assert row['CHECK']=='ok' and (code in ('BOH0001','MOR0001') or
                   row['STATUS']=='assigned' and row['CONF'] in ('A','B','C'))
            groups[k].append(shape(raw.__geo_interface__))
    assert len(groups)==len(wanted)
    return pack(groups,5514,places)


def supplement(places, groups, source, courts_by_id, crs):
    # The 1900 transcription has administrative annotations in some names,
    # including GO. 1889 and GO. 1896. Match only a unique, unclaimed unit
    # within the named court and keep the full printed name in the source.
    known={(r[5],r[3],r[6].split(' · ')[0]) for p in places.values() for r in p[5] if r[2]=='+Gal00'}
    assert len(known)==5535, 'Run on the imported census before the Galicia supplement'
    courts={r['DC']:norm(r['N1910']) for r,_,_ in records('gal8','_DC')}
    names=defaultdict(set)
    for code,(dc,n1,n2) in courts_by_id.items():
        for label in (n1,n2):
            name=norm(label.split(' (')[0])
            if name and name!='nonexist':
                names[name,courts[dc]].add(code)
    used_shapes={id(g) for shapes in groups.values() for g in shapes}
    candidates=defaultdict(list)
    with open('east/galicia-1900.csv',encoding='utf-8-sig') as file:
        for row in csv.DictReader(file):
            if row['level']!='gemeinde' or not lang(row):
                continue
            total,counts=lang(row)
            if (int(row['pdf_page']),total,row['name']) in known:
                continue
            label=re.sub(r'\s+GO\.\s*(1889|1896)','',row['name'])
            court=row['court'] or row['district']
            hits={k for term in variants(label) for d in variants(court) for k in names[term,d]}
            if len(hits)!=1:
                continue
            k=next(iter(hits))
            if k in groups or k in places or id(source[k]) in used_shapes:
                continue
            candidates[k].append((label,row,total,counts,court))
    ll=Transformer.from_crs(crs,4326,always_xy=True).transform
    added=[]
    for k,matches in sorted(candidates.items()):
        if len(matches)!=1:
            continue
        label,row,total,counts,court=matches[0]
        pt=source[k].representative_point()
        xy=[round(v,5) for v in ll(pt.x,pt.y)]
        names0=label.split(', ',1)
        vals=[x for key,n in sorted(counts.items(),key=lambda item:-item[1]) if n for x in (key,n)]
        assert sum(vals[1::2])==total and min(vals[1::2])>0
        record=[1900,'U','+Gal00',total,vals,int(row['pdf_page']),row['name']+' · '+court]
        places[k]=[names0[0],names0[1] if len(names0)>1 else '','Galicia',*xy,[record],k,'']
        groups[k].append(source[k])
        added.append([k,row['name'],court,courts_by_id[k][1],row['pdf_page'],total])
    print('Additional 1900 returns',len(added),'people',sum(row[-1] for row in added),flush=True)
    with open('galicia-supplement.csv','w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.writer(stream)
        writer.writerow(['atlas_id','printed_name','court','cadastral_name_1910','PDF_page_1900','population_1900'])
        writer.writerows(added)


def galicia(places):
    # Many 1900 returns were located using the same 1910 cadastral ID.
    # For remaining gazetteer points require containment, a name in the
    # printed return matching the source and an unused, unambiguous unit.
    groups=defaultdict(list)
    names={}
    source={}
    courts_by_id={}
    for z in ('gal9','gal10'):
        for row,raw,crs in records(z,'_CmC_part'):
            code='GAL'+row['CmC']
            # Number 217 occurs in two districts. The atlas point is in
            # Biesiady. Treat Bochnia as a separate unit throughout.
            if row['Code_1910']=='02/00/009/009/217/217':
                assert row['N1910_1']=='Bochnia'
                code='GAL009-217'
            courts_by_id[code]=(row['DC'],row['N1910_1'],row['N1910_2'])
            names[code]={norm(row['N1910_1']),norm(row['N1910_2'])}-{''}
            assert code not in source,code
            source[code]=shape(raw.__geo_interface__)
            if code in places:
                groups[code].append(source[code])
    assert len(groups)==5220
    local=Transformer.from_crs(4326,crs,always_xy=True).transform
    keys=list(source)
    tree=geo.STRtree(list(source.values()))
    extras=defaultdict(list)
    for k,p in places.items():
        if not k.startswith('GALG'):
            continue
        r,=[r for r in p[5] if r[2]=='+Gal00']
        printed=set(map(norm,r[6].split(' · ')[0].split(', ')))-{''}
        pt=geo.Point(*local(*p[3:5]))
        hits=[keys[i] for i in tree.query(pt,predicate='within') if printed & names[keys[i]]]
        if len(hits)==1 and hits[0] not in groups:
            extras[hits[0]].append(k)
    for code,ids in extras.items():
        if len(ids)==1:
            groups[ids[0]].append(source[code])
    print('Galicia name + enclosure',len(groups)-5220,flush=True)
    assert 'GALG702550' in groups and 'GALG3094802' in groups
    supplement(places,groups,source,courts_by_id,crs)
    return pack(groups,crs,places)


def courts(places):
    groups=defaultdict(list)
    with shapefile.Reader('sh/gerichtsbezirk',encodingErrors='replace') as reader:
        for record in reader.iterShapeRecords():
            k='J'+str(int(record.record['ID_1']))
            if k in places:
                groups[k].append(shape(record.shape.__geo_interface__))
    assert len(groups)==32
    return pack(groups,3857,places)


if __name__=='__main__':
    places={p[6]:p for p in json.loads((built/'census.json').read_text())}
    result={}
    for layer in (courts,galicia,czech):
        print(layer.__name__,flush=True)
        shapes=layer(places)
        result[layer.__name__]=shapes
        print('Place-years',sorted(Counter(t for k in shapes for t in {r[0] for r in places[k][5]}).items()),flush=True)
    (built/'census.json').write_text(json.dumps(list(places.values()),ensure_ascii=False,separators=(',',':')))
    (built/'localAreas.json').write_text(json.dumps(result,separators=(',',':')))
