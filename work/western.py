"""Build the three ONS and three CSO small-area series from downloaded official files."""
import csv, io, json, zipfile, sys, re, math
from collections import defaultdict, Counter
from pathlib import Path
import numpy as np
import pyproj
import shapefile
import shapely as geo
from shapely.geometry import shape

def guid(x):
    return x.upper().replace('-','')

def pages(root,key):
    for f in sorted(root.glob(key+'-[0-9]*.json')):
        yield from json.loads(f.read_bytes())['features']

def polys(g):
    if g.geom_type in ('Polygon','MultiPolygon'):
        return g
    return geo.union_all([part for part in geo.get_parts(g) if part.geom_type in ('Polygon','MultiPolygon')])

def project(geoms,source,target):
    tr=pyproj.Transformer.from_crs(source,target,always_xy=True)
    return geo.transform(geoms,tr.transform,interleaved=False)

def shapes(root,key,cache):
    # WKB cache is a local speed-up, never an input to a release.
    cached=cache/(key+'.json')
    if cached.exists():
        return {k:geo.from_wkb(bytes.fromhex(w)) for k,w in json.loads(cached.read_bytes()).items()}
    d={}
    if key=='ed11':
        with zipfile.ZipFile(root/'ed11.zip') as archive:
            reader=shapefile.Reader(**{ext:io.BytesIO(archive.read('Electoral Divisions/Census2011_Electoral_Divisions_generalised20m.'+ext)) for ext in ('shp','shx','dbf')},encoding='cp1252')
            for item in reader.iterShapeRecords():
                code=str(item.record.CSOED).zfill(5)
                assert code not in d
                d[code]=shape(item.shape.__geo_interface__)
    else:
        for item in pages(root,key):
            p=item['properties']
            code=p['CODE'] if key.startswith('ew') else guid(p['GUID'] if key=='ed16' else p['ED_GUID'])
            assert code not in d
            d[code]=shape(item['geometry'])
    g=project(list(d.values()),29903 if key=='ed11' else 4326,3035)
    for i in np.flatnonzero(~geo.is_valid(g)):
        g[i]=polys(geo.make_valid(g[i]))
    assert all(geo.area(g)>0)
    print(key,len(d),geo.count_coordinates(g),'valid coverage',geo.coverage_is_valid(g))
    cached.write_text(json.dumps(dict(zip(d,geo.to_wkb(g,hex=True)))))
    return dict(zip(d,g))

def normalise(gs):
    for i in np.flatnonzero(~geo.is_valid(gs)):
        gs[i]=polys(geo.make_valid(gs[i],method='structure',keep_collapsed=False))
    return gs

def boundaries(layer):
    keys=sorted(layer)
    gs=np.array([layer[k] for k in keys])
    # Simplify the shared chains once on the projected census mesh.
    short=geo.coverage_simplify(gs,30)
    for i in np.flatnonzero(~geo.is_valid(short)|geo.is_empty(short)):
        short[i]=gs[i].simplify(8)
    g=project(short,3035,3857)
    g=geo.transform(g,lambda a:np.rint(a*[1,-1]*(1e4/111319.49079327358)))
    normalise(g)
    # A few source chains differ by one rounding step. Trim any overlap
    # once, at display precision. Preserve all inhabited polygons.
    ix,jx=geo.STRtree(g).query(g,predicate='intersects')
    fixes=0
    for i,j in zip(ix[ix<jx],jx[ix<jx]):
        if not g[i].relate_pattern(g[j],'F********'):
            g[j]=polys(g[j].difference(g[i]))
            fixes+=1
    assert (geo.is_valid(g)&(geo.area(g)>0)).all()
    print('Reduced',len(g),geo.count_coordinates(g),'overlap corrections',fixes,flush=True)
    return dict(zip(keys,g))

def reduced(root,key,cache):
    path=cache/(key+'.small')
    if not path.exists():
        d=boundaries(shapes(root,key,cache))
        path.write_text(json.dumps(dict(zip(d,geo.to_wkb(list(d.values()),hex=True)))))
    return {k:geo.from_wkb(bytes.fromhex(w)) for k,w in json.loads(path.read_bytes()).items()}


LABELS={
    'gbwb':'White British','gbwi':'White Irish','gbgt':'Gypsy or Irish Traveller',
    'gbwo':'Other White','gbwc':'White and Black Caribbean','gbwa':'White and Black African',
    'gbws':'White and Asian','gbmo':'Other mixed','gbin':'Indian','gbpk':'Pakistani',
    'gbbd':'Bangladeshi','gbas':'Other Asian','gbca':'Black Caribbean','gbaf':'Black African',
    'gbbo':'Other Black','gbar':'Arab','iewt':'White Irish Traveller','iebl':'Black or Black Irish',
    'ieas':'Asian or Asian Irish','ieu':'Not stated','ieot':'Other background',
}
SERIES={
    'ew01':('KS006','https://www.nomisweb.co.uk/census/2001/ks006',7194,52041984),
    'ew11':('KS201EW','https://www.nomisweb.co.uk/census/2011/ks201ew',7201,56075912),
    'ew21':('TS021','https://www.ons.gov.uk/datasets/TS021/editions/2021/versions/1',7264,59597771),
    'ed11':('SAPS 2.2','https://www.cso.ie/en/census/census2011reports/census2011smallareapopulationstatisticssaps/',3409,4525281),
    'ed16':('SAPS 2.2','https://www.cso.ie/en/census/census2016reports/census2016smallareapopulationstatistics/',3409,4689921),
    'ed22':('SAPS 2.2','https://www.cso.ie/en/census/census2022/census2022smallareapopulationstatistics/',3420,5084879),
}
# Select mutually exclusive categories. Never add parent totals to their children.
COLUMNS={
    'ew01':([2,3,4,6,7,8,9,11,12,13,14,16,17,18,20,21],
            'gbwb gbwi gbwo gbwc gbwa gbws gbmo gbin gbpk gbbd gbas gbca gbaf gbbo cn ot'),
    'ew11':([2,3,4,5,7,8,9,10,12,13,14,15,16,18,19,20,22,23],
            'gbwb gbwi gbgt gbwo gbwc gbwa gbws gbmo gbin gbpk gbbd cn gbas gbaf gbca gbbo gbar ot'),
    'ew21':([2,3,4,5,6,8,9,10,12,13,14,15,17,18,19,20,21,23,24],
            'gbbd cn gbin gbpk gbas gbaf gbca gbbo gbws gbwa gbwc gbmo gbwb gbwi gbgt rm gbwo gbar ot')
}

def year(key):
    return int(key[2:])+2000

def read_csv(root,key):
    if key=='ew21':
        with zipfile.ZipFile(root/'ts021.zip') as archive:
            text=archive.read('census2021-ts021-msoa.csv').decode('utf-8-sig')
    else:
        f=('ks'+key[2:] if key.startswith('ew') else key)+'.csv'
        text=(root/f).read_bytes().decode('utf-8-sig' if key=='ed11' else 'cp1252')
    return csv.reader(io.StringIO(text))

def source_data(root,key,out):
    table,url,n,pop=SERIES[key]
    uk=key.startswith('ew')
    owner='ONS' if uk else 'CSO'
    tag=('wGB' if uk else 'wIE')+str(year(key))+'N'
    unit='Middle layer area' if uk else 'Electoral division'
    rgn='England and Wales' if uk else 'Ireland'
    note='Usual residents. The source is the ethnic group table for Middle layer Super Output Areas (MSOAs).' if uk else 'Usual residents present in the State. Small Area Population Statistics, Theme 2, Table 2.2. The table gives broad ethnic or cultural backgrounds.'
    if key=='ew21':
        note+=' ONS disclosure controls can cause differences between totals at different geographic levels.'
    out['ext'][tag]=[owner+' · '+table,rgn,unit,url,'western',note]
    out['titles'][tag]=str(year(key))+' · '+('Ethnic group' if uk else 'Ethnic or cultural background')
    reader=read_csv(root,key)
    hdr=next(reader)
    if uk:
        start=4 if key=='ew11' else 3
        columns,cats=COLUMNS[key]
        columns=[i+start for i in columns]
        total=start
    else:
        columns=[hdr.index('T2_2'+k) for k in ('WI','WIT','OW','BBI','AAI','OTH','NS')]
        total=hdr.index('T2_2T')
        cats='gbwi iewt gbwo iebl ieas ieot ieu'
    ids=cats.split()
    assert len(set(ids))==len(columns)
    data={}
    for i,r in enumerate(reader,2):
        if key=='ed22' and i==2:
            assert int(r[total])==pop
            continue
        if uk:
            code=r[2]
            label=r[1]
        else:
            code=r[0][1:] if key=='ed11' else guid(r[0])
            label=r[2]
        pairs=sorted([(j,int(r[c].replace(',',''))) for j,c in zip(ids,columns)],key=lambda p:-p[1])
        count=int(r[total].replace(',',''))
        assert code not in data and sum(v for _,v in pairs)==count>0 and pairs[-1][1]>=0
        flat=[item for k,v in pairs if v for item in (k,v)]
        name=label.title().replace("'S ","'s ") if key=='ed22' else label
        printed=r[2] if uk else r[1] if key=='ed16' else r[0]
        data[code]=[name,[year(key),'N',tag,count,flat,i,label+' · '+printed]]
    assert len(data)==n and sum(r[3] for _,r in data.values())==pop,key
    return data

def relink(root,key,other,a,b):
    # Use the ONS concordance including its complex splits. Both dates
    # participate in the transitive closure, so each unit has one owner.
    if key=='ew11':
        for item in pages(root,'look'):
            x=item['attributes']
            yield x['MSOA11CD'],x['MSOA21CD']
        return
    if key=='ed11':
        for item in pages(root,'ed16'):
            p=item['properties']
            k=p['GEOGID'].split('_')[1]
            # The two Creeve IDs in Roscommon are reversed between files.
            # Use actual location, also checked against the 2011 DBF totals.
            yield {'30034':'30084','30084':'30034'}.get(k,k),guid(p['GUID'])
        return
    common=set(a)&set(b)
    for k in sorted(common):
        yield k,k
    # A retained Irish GUID can cover just one successor. Check both
    # directions and whole source areas, including the 2019 Cork changes.
    for s,target in [(a,b),(b,a)]:
        keys=list(target)
        tree=geo.STRtree(list(target.values()))
        for k,g in s.items():
            if k in common and key=='ew01':
                continue
            candidates=[(g.intersection(target[keys[i]]).area/g.area,keys[i]) for i in tree.query(g)]
            best=max(candidates)
            for share,v in candidates:
                if (share,v)==best or share>=.10:
                    yield (k,v) if s is a else (v,k)

def families(root,keys,geo_by_date):
    parent={}
    def owner(e):
        parent.setdefault(e,e)
        if e!=parent[e]:
            parent[e]=owner(parent[e])
        return parent[e]
    for k,l in zip(keys,keys[1:]):
        a,b=geo_by_date[k],geo_by_date[l]
        for x,y in relink(root,k,l,a,b):
            assert x in a and y in b,(k,l,x,y)
            parent[owner((l,y))]=owner((k,x))
    grouped=defaultdict(lambda:defaultdict(list))
    for k in keys:
        for x in sorted(geo_by_date[k]):
            grouped[owner((k,x))][k].append(x)
    assert all(len(group)==len(keys) for group in grouped.values())
    print('Historic areas',len(grouped),Counter(tuple(map(len,g.values()))for g in grouped.values()))
    return list(grouped.values())


def rings(g):
    def flat(line):
        return [int(x) if x.is_integer() else round(x,8) for xy in line.coords for x in xy]
    return [[flat(p.exterior),*(flat(i) for i in p.interiors)] for p in geo.get_parts(g) if p.geom_type=='Polygon']

def point(g):
    p=max(geo.get_parts(g),key=lambda p:p.area).representative_point()
    return [round(p.x/1e4,6),round(math.degrees(math.atan(math.sinh(math.radians(-p.y/1e4)))),6)]

def build_country(out,co,keys,root,cache):
    # The full source polygons determine region ownership. The simplified
    # polygons are used only for display and the point inside each area.
    data={k:source_data(root,k,out) for k in keys}
    geogs={k:shapes(root,k,cache) for k in keys}
    for k in keys:
        assert geogs[k].keys()==data[k].keys()
    groups=families(root,keys,geogs)
    del geogs
    short={k:reduced(root,k,cache) for k in keys}
    final=keys[-1]
    units=out['fixed']['units']
    owners=out['fixed']['owners']
    calendar=out['calendars'][co]={}
    for k in keys:
        calendar[year(k)]=len(groups)
    for group in groups:
        # Keep a canonical local identity only for the same reporting unit.
        # Where an Irish GUID survived a split, it cannot link both sizes.
        identity={}
        for k in reversed(keys):
            for code in group[k]:
                unit='U'+co+k[2:]+'_'+code
                if co=='GB':
                    local=identity.setdefault(code,unit)
                elif k=='ed11':
                    lookup={'30034':'30084','30084':'30034'}.get(code,code)
                    guid16=next(v for v in group['ed16'] if data['ed16'][v][1][6].endswith('_'+lookup))
                    local=identity[('ed16',guid16)]
                elif k=='ed16' and len(group[k])==len(group[final])==1 and code==group[final][0]:
                    local=identity[(final,code)]
                else:
                    local=unit
                identity[k,code]=local
        polygons={}
        for k in keys:
            for c in group[k]:
                g=short[k][c]
                name,r=data[k][c]
                unit=identity[k,c]
                pid='P'+unit[1:]
                coords=point(g)
                new=[name,*coords,year(k),co,c,pid,rings(g)]
                previous=out['tiles'].get(unit)
                if previous:
                    out['vintages'].setdefault(unit,[]).append([previous[3],previous[5],previous[-1]])
                out['tiles'][unit]=new
                original=out['records'].get(pid)
                records=(original[5] if original else [])+[r]
                alias=next((x[6].split(' · ')[0] for x in records if x[6].split(' · ')[0].lower()!=name.lower()),'')
                region=('Wales' if c.startswith('W') else 'England') if co=='GB' else 'Ireland'
                out['records'][pid]=[name,alias,region,*coords,records,pid,'']
                out['links'].setdefault(pid,{})[r[2]]=[unit,'MSOA' if co=='GB' else 'CSO ED']
            polygons[k]=[identity[k,c] for c in group[k]]
        anchor=max(group[final],key=lambda c:data[final][c][1][3])
        lead=identity[final,anchor]
        master=lead if len(group[final])==1 else 'Z'+lead[1:]
        units[master]=polygons[final]
        if master!=lead:
            merged=geo.union_all([short[final][x]for x in group[final]])
            seat=out['tiles'][lead]
            out['tiles'][master]=[*seat[:5],' + '.join(group[final]),seat[6],rings(merged)]
        for k,ids in polygons.items():
            for child in ids:
                if child!=master:
                    assert owners.setdefault(child,master)==master
            if len(ids)>1:
                out['unions'].setdefault(master,{})[year(k)]=[ids,None if k==final else rings(geo.union_all([short[k][c] for c in group[k]]))]
    print(co,len(units),'historic areas so far',len(out['tiles']),'polygons',len(out['records']),'place series')

def build(root,cache):
    cache.mkdir(exist_ok=True,parents=True)
    out=dict(tiles={},links={},ext={},titles={},records={},fixed=dict(units={},owners={}),labels=LABELS,
             vintages={},unions={},calendars={})
    build_country(out,'GB',['ew01','ew11','ew21'],root,cache)
    build_country(out,'IE',['ed11','ed16','ed22'],root,cache)
    out['census']=list(out.pop('records').values())
    return out

if __name__=='__main__':
    data=build(Path(sys.argv[1]),Path(sys.argv[2]))
    dest=Path(sys.argv[3])
    dest.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))
    print(dest,dest.stat().st_size)
