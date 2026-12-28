"""Reproduce the two focused census series without mixing in overlapping returns."""
from collections import defaultdict, Counter
from pathlib import Path
import csv, json, html, re
import numpy as np
from pyproj import Transformer
import shapefile
import shapely as geo
from shapely.geometry import shape
from local_areas import merge, parts
from city_returns import cells
from collections_atlas import delta_encode

BASE = Path('v24/raw')
PL = {1921:'poland-ethnic1921',1931:'poland-lang1931'}
TABLE = {1921:'pl rt jw by de ru cz lt local21 ot na',1931:'pl ua rl31 by ru cz lt de yi heb ot na'}
# Each region header is a control total. Warsaw has its own repeat line
# in the 1931 transcription. The 1921 city is printed only once.
HEADERS = {1921:[18,112,168,234,314,376,394,424,462,500,650,728,824,834,973,1055],
           1931:[14,29,105,165,228,287,330,360,386,415,454,550,607,640,703,794,835]}
IT = {2001:10,2011:19,2021:22}
TN = {2001:'https://statweb.provincia.tn.it/pubblicazioniHTML/Annuari%20e%20altre%20pubblicazioni%20di%20carattere%20generale/Annuari%20statistici/Annuario%20statistico%202010/capitolo01/t01_005.html',
      2011:'https://statweb.provincia.tn.it/pubblicazioniHTML/Annuari%20e%20altre%20pubblicazioni%20di%20carattere%20generale/Annuari%20statistici/Annuario%20statistico%202019/capitolo01/t01_005.html',
      2021:'https://statweb.provincia.tn.it/pubblicazioniHTML/Annuari%20e%20altre%20pubblicazioni%20di%20carattere%20generale/Annuari%20statistici/Annuario%20statistico%202022/capitolo01/t01_005.html'}
CODES = {1921:{7405:251,7702:399,7703:403,7806:433,7917:689,8105:994,8110:1019},
         1931:{8013:485}}
SOURCE = 'https://pop-stat.mashke.org/'
ATLAS = 'https://data.atlasfontium.pl/layers/geonode:p_{}0/metadata_detail'


def fresh():
    return dict(census=[], official=dict(tiles={},links={}),fixed=dict(units={},owners={},edits={},extra={}),
                ext={},extraLabels={},incomplete={})


def add(a,k,unit,name,t,kind,source,totals,line,description):
    tile=a['official']['tiles'][unit]
    values=[v for g,n in sorted(totals.items(),key=lambda z:-z[1])if n for v in (g,n)]
    assert sum(values[1::2])==sum(totals.values()) and min(values[1::2])>0
    p=next((p for p in a['census']if p[6]==k),None)
    if p is None:
        p=[name,'',tile[4],tile[1],tile[2],[],k,'']
        a['census'].append(p)
    assert not any(r[0]==t for r in p[5])
    p[5].append([t,kind,source,sum(totals.values()),values,line,description])
    tile[6]=k
    a['official']['links'].setdefault(k,{})[source]=[unit,'exact']


def insert(a,year,co,crs,units):
    # Simplify an entire coverage together. Preserve each shared edge exactly,
    # including when rounding to the atlas coordinate grid.
    ids=sorted(units)
    original=[units[k][1] for k in ids]
    assert geo.coverage_is_valid(original)
    reduced=geo.coverage_simplify(original,55 if co=='PL' else 12)
    to_map=Transformer.from_crs(crs,3857,always_xy=True).transform
    to_wgs=Transformer.from_crs(3857,4326,always_xy=True).transform
    scale=100000/111319.49079327358
    shapes=geo.transform(reduced,to_map,interleaved=False)
    shapes=geo.set_precision(geo.transform(shapes,lambda p:p*scale),1)
    assert all(geo.is_valid(shapes)) and geo.coverage_is_valid(shapes)
    for k,g in zip(ids,shapes):
        label,_,code=units[k]
        cent=max(parts(g),key=lambda q:q.area).representative_point()
        lon,lat=to_wgs(cent.x/scale,cent.y/scale)
        rings=[[(np.asarray(r.coords,dtype=int)*[1,-1]).ravel().tolist()for r in [poly.exterior,*poly.interiors]]
               for poly in parts(g)]
        assert rings
        a['official']['tiles'][k]=[label,round(lon,5),round(lat,5),year,co,code,None,rings]
    print(year,co,len(units),'areas',sum(geo.get_num_coordinates(shapes)),'points')


def pl_headers(t):
    checklist={}
    raw={}
    place={}
    for i,line in enumerate((BASE/(PL[t]+'.htm')).read_text().splitlines(),1):
        if not line.startswith('<tr><th>'):continue
        row=cells(line)
        val=[0 if x in ('-','…')else int(x.strip('{}'))for x in row[1:]]
        assert len(row)==(73 if t==1921 else 14)
        assert val[0]==sum(val[1:]),(i,val)
        if t==1921:val=val[:10]+[sum(val[10:-1]),val[-1]]
        counts=Counter(dict(zip(TABLE[t].split(),val[1:],strict=True)))
        if i==13 or i in HEADERS[t]:
            region=row[0]
            checklist[region]=counts
        else:
            if i==14:region=row[0]
            raw[i]=(region,row[0],counts)
            assert val[0] not in place
            place[val[0]]=i
    assert len(raw)==(264 if t==1921 else 261)
    for h,totals in checklist.items():
        detail=sum((c for g,n,c in raw.values()if g==h or h=='Polska'),Counter())
        assert detail==totals,(t,h,detail,totals)
    print(t,len(raw),sum(checklist['Polska'].values()),'all region and category totals reconcile')
    return raw,place


def read_poland(t):
    edition=1921 if t==1921 else 1932
    table,by_pop=pl_headers(t)
    shapes={}
    used=set()
    with shapefile.Reader(str(BASE/f'p{edition}-shape.zip')) as f:
        for record in f.iterShapeRecords():
            q=record.record
            k,name=q[3],q[2]
            n=q[22 if t==1921 else 35]
            if t==1931 and k in (8402,8403,8404):
                assert n==1171898
                k=8401
            g=merge([shape(record.shape.__geo_interface__)])
            if k in shapes:
                assert t==1931 and k==8401
                shapes[k][0]=merge([shapes[k][0],g])
                continue
            lines=[208,210] if t==1931 and k==7215 else [CODES[t].get(k,by_pop.get(n))]
            if lines==[None]:
                assert t==1921 and (not n or k in (8605,8607,8609,8610)),(k,n)
                shapes[k]=[g,name,{},'',[],name,'outside table']
                continue
            group,first,counts=table[lines[0]]
            tag=first
            if len(lines)>1:
                assert first=='m. Radom' and table[210][1]=='Radom'
                counts=counts+table[210][2]
                tag='Radom city + county'
            assert not used.intersection(lines)
            used.update(lines)
            check=[]
            if n!=sum(counts.values()):
                check.append('Layer population '+str(n))
            if t==1931:
                other=q[48:85:3]
                other[2]+=other.pop(10)
                for col,v in zip(TABLE[t].split(),other,strict=True):
                    if v!=counts[col]:check.append(f'Layer {col} {v}')
            if k==8401 and t==1931:check.append('Four Warsaw polygons dissolved')
            if k==7215 and t==1931:check.append('City and county combined')
            # The 1921 label fields are interchanged for these two codes.
            # Their totals and relative positions agree with the census names.
            if t==1921 and k in (7704,7708):check.append('Layer name reversed')
            if not (t==1921 and k in (7704,7708)) and k not in (7806,8211,7511,8401):
                assert name[:2].lower()==re.sub('^m. (st. )?','',first)[:2].lower(),(k,name,first)
            shapes[k]=[g,tag,counts,group,lines,name,' / '.join(check)]
    assert used==set(table)
    return dict(sorted(shapes.items()))


def common(a,b):
    # Connect districts only by positive area, never a shared edge or name.
    # A former district split across two later ones forces both into one
    # comparison footprint. Never split a census population by surface area.
    post=list(b)
    tree=geo.STRtree([b[i][0]for i in post])
    parent={i:i for i in post}
    def root(k):
        if parent[k]!=k:parent[k]=root(parent[k])
        return parent[k]
    assignment={}
    for k,(g,*_) in a.items():
        pairs=[(g.intersection(b[post[j]][0]).area,post[j])for j in sorted(tree.query(g))]
        pairs=sorted((s,i)for s,i in pairs if s>0)
        assert abs(sum(s for s,i in pairs)-g.area)<.1
        best=pairs[-1][1]
        assignment[k]=best
        for _,i in pairs:parent[root(i)]=root(best)
    owners={1921:{k:root(i) for k,i in assignment.items()},1931:{k:root(k) for k in post}}
    assert set(owners[1921].values())==set(owners[1931].values())
    return owners


def pl_study():
    a=fresh()
    a['extraLabels'].update(rl31='Ruthenian or “local”',local21='“Local”',lt='Lithuanian')
    maps={t:read_poland(t)for t in PL}
    owners=common(*maps.values())
    groups=defaultdict(lambda:{t:[] for t in PL})
    same={}
    for t,refs in owners.items():
        for k,r in refs.items():groups[r][t].append(k)
    for root,yrs in groups.items():
        e,l=yrs.values()
        if len(e)==len(l)==1:
            same[l[0]]=e[0]
    def unit(t,k):
        if t==1931 and k in same:return 'D21_'+str(same[k])
        return 'D'+str(t)[-2:]+'_'+str(k)
    # Editions may simplify a shared border differently at new junctions.
    # Pin a Tiles series only where both the source and rendered polygon agree.
    def polygon(tile):
        return merge([geo.Polygon(rr[0],rr[1:]) for piece in tile[-1]
                      if (rr:=[np.asarray(z).reshape(-1,2)for z in piece])])
    for t,layer in maps.items():
        y=1921 if t==1921 else 1932
        tmp=fresh()
        insert(tmp,y,'PL',2180,{unit(t,k):(n,g,str(k))for k,(g,n,*_)in layer.items()})
        for k,tile in tmp['official']['tiles'].items():
            if k in a['official']['tiles']:
                old=a['official']['tiles'][k]
                if old[-1]==tile[-1] or polygon(old).equals(polygon(tile)):
                    continue
                tag=int(tile[5])
                del same[tag]
                k=unit(t,tag)
            a['official']['tiles'][k]=tile
    # Build all comparison outlines from one edition. For single districts
    # common to both years the exact original area has just one contributor.
    fixed={}
    members={}
    for r,yrs in groups.items():
        e,l=yrs.values()
        chosen=max(l,key=lambda k:sum(maps[1931][k][2].values()))
        fid='DHF_'+str(r)
        name=' + '.join(maps[1931][k][1].removeprefix('m. ') for k in l)
        if len(l)>2:name=maps[1931][chosen][1]+' + '+str(len(l)-1)+' districts'
        if len(l)==2 and len({maps[1931][k][1].removeprefix('m. ') for k in l})==1:
            name=maps[1931][l[0]][1].removeprefix('m. ')+' city and county'
        g=merge([maps[1931][k][0]for k in l])
        old=merge([maps[1921][k][0]for k in e])
        assert g.symmetric_difference(old).area<1,(r,g.area,old.area)
        fixed[fid]=name,g,' + '.join(map(str,l))
        members[fid]=yrs
        a['fixed']['units'][fid]=[unit(1931,k) for k in l]
        for t,ids in yrs.items():
            for k in ids:
                u=unit(t,k)
                assert a['fixed']['owners'].setdefault(u,fid)==fid
        if any(not maps[1921][k][2]for k in e):
            a['incomplete'][fid]=1921
    insert(a,1932,'PL',2180,fixed)
    columns='pl rt jw by de ru cz lt local21 ua rl31 yi heb ot na'.split()
    with open('Poland-1921-1931.csv','w',encoding='utf-8-sig',newline='')as f:
        wr=csv.writer(f)
        wr.writerow(['year','question','region','return','population','Polish','Ruthenian','Jewish','Belarusian','German','Russian','Czech','Lithuanian','local','Ukrainian','Ruthenian_or_local','Yiddish','Hebrew','other','unavailable','boundary_year','teryt_h','layer_label','historic_tile','historic_complete','crosscheck','source_lines','source_url','boundary_url'])
        for t,layer in maps.items():
            src='dp'+str(t)
            measure='Nationality' if t==1921 else 'Mother tongue'
            url=SOURCE+PL[t]+'.htm'
            y=1921 if t==1921 else 1932
            note='District-level '+measure.lower()+'. The 1921 transcription predates corrections. Only districts with a printed return contribute.' if t==1921 else 'Mother tongue. The 1932 district map fits the tabulation. Warsaw is counted once. Radom city and county are combined.'
            a['ext'][src]=['Population Statistics','Poland','District or city',url,'districts',note]
            for k,(g,n,c,h,lines,label,check)in layer.items():
                if not c:continue
                u=unit(t,k);pid='P'+u
                add(a,pid,u,n,t,'N' if t==1921 else 'L',src,c,lines[0],n+' · '+h)
                fid='DHF_'+str(owners[t][k])
                ids='8401 + 8402 + 8403 + 8404' if t==1931 and k==8401 else k
                wr.writerow([t,measure,h,n,sum(c.values()),*[c.get(code,'')for code in columns],y,ids,label,fid,
                             a['incomplete'].get(fid)!=t,check,' + '.join(map(str,lines)),url,ATLAS.format(y)])
    print('Poland',len(groups),'common areas',len(same),'unchanged individual districts',len(a['incomplete']),'incomplete in 1921')
    print('Partial cases',[(k,members[k][1921])for k in a['incomplete']if any(maps[1921][q][2]for q in members[k][1921])])
    return a



def tn_table(t):
    s=(BASE/f'it{IT[t]}').read_text(encoding='utf-16' if t==2001 else 'utf-8')
    sections={'Ladini':'lad','Mòcheni':'moch','Mocheni':'moch','Cimbri':'cimb'}
    records=[]
    for i,elem in enumerate(re.split('<tr[^>]*>',s,flags=re.I)):
        row=[' '.join(html.unescape(x).split())for x in cells(elem)]
        if len(row)!=5:continue
        label=row[0]
        if label in ('Comune','Comuni'):
            group=sections[row[1]]
            totals=[0]*3
            continue
        x,y,n=[int(v.replace('.',''))for v in row[1:4]]
        assert n==x+y and abs(100*x/n-float(row[4].split()[0].replace(',','.')))<.051
        if label.startswith('Totale'):
            assert totals==[x,y,n]
        elif label.startswith('Resto'):
            rest=[x,y,n]
        elif label=='Provincia':
            assert [a+b for a,b in zip(totals,rest)]==[x,y,n]
        else:
            totals=[a+b for a,b in zip(totals,[x,y,n])]
            records.append((i,label,group,x,y,n))
    assert len(records)==(10 if t==2021 else 11)
    return records


def tn_study():
    a=fresh()
    names={'lad':'Ladin','moch':'Mòcheno','cimb':'Cimbrian'}
    a['extraLabels'].update(names)
    a['extraLabels']['rest']='Remaining residents'
    code={}
    def unit(y,k):return 'TN'+str(y)+'_'+k
    cells_2011=set('022036 022039 022085 022090 022109 022113 022118 022133 022145 022176 022217'.split())
    split={'022145','022217'}
    for t,file in [(2011,'v11/raw/lau2011.zip'),(2021,'v9/lau21.zip')]:
        inventory={}
        required=cells_2011 if t==2011 else (cells_2011-split)|{'022250'}
        with shapefile.Reader(file)as f:
            for i,r in enumerate(f.iterRecords()):
                k=r['LAU_ID']
                if r['CNTR_CODE']!='IT' or k not in required:continue
                key=unit(t,k)
                name=r['LAU_NAME']
                g=merge([shape(f.shape(i).__geo_interface__)])
                inventory[key]=(name,g,k)
                code[t,name.split('-')[0]]=k
                owner=unit(2021,'022250' if k in split else k)
                if t==2011:a['fixed']['owners'][key]=owner
                else:a['fixed']['units'][key]=[key]
        assert len(inventory)==len(required)
        insert(a,t,'IT',3035,inventory)
    with open('Trentino-2001-2021.csv','w',encoding='utf-8-sig',newline='')as f:
        wr=csv.writer(f)
        wr.writerow(['year','municipality','minority','in_named_group','remaining_residents','residents','outline_year','municipal_id','fixed_2021_id','table','source_url'])
        for t in IT:
            y=max(t,2011)
            src='tn'+str(t)
            a['ext'][src]=['ISTAT / ISPAT','Trentino','Municipality',TN[t],'minority','Table I.5. The table counts declarations for one local language group. Other residents include everyone without a recorded declaration for that group.']
            for row,label,group,x,rest,n in tn_table(t):
                nlabel=label.split('-')[0]
                k=code[y,'Soraga' if y==2011 and nlabel=='Soraga di Fassa' else nlabel]
                target='022250' if k in split else k
                add(a,'CT'+k,unit(y,k),label.split('-')[0],t,'L',src,{group:x,'rest':rest},row,label)
                wr.writerow([t,label,names[group],x,rest,n,y,'IT_'+k,'IT_'+target,'I.5',TN[t]])
    return a


def polish_labels(data):
    # Preserve the table's spelling in each record. Disambiguate paired
    # cities and counties in search, on the map and in the comparison chart.
    tiles=data['official']['tiles']
    def city(n):
        return n.removeprefix('m. st. ').removeprefix('m. ')
    names={city(tile[0]) for tile in tiles.values() if tile[0].startswith('m. ')}
    def display(n):
        if n.startswith('m. '):return city(n)
        if n in names:return n+' county'
        return n
    for p in data['census']:p[0]=display(p[0])
    for k,tile in tiles.items():
        n=tile[0]
        if k.startswith('DHF_'):
            units=data['fixed']['units'][k]
            if len(units)==1:n=tiles[units[0]][0]
            else:n=n.replace('m. st. ','').replace('m. ','')
        else:n=display(n)
        tile[0]=n


def publish(d):
    polish_labels(d['districts'])
    for k,data in d.items():
        a=data['official']
        assert all(r[2]in a['links'][p[6]]for p in data['census']for r in p[5])
        delta_encode(a['tiles'])
        for t in sorted({r[0]for p in data['census']for r in p[5]}):
            rr=[r for p in data['census']for r in p[5]if r[0]==t]
            print(k,t,len(rr),sum(r[3]for r in rr))
    Path('built/chapters.json').write_text(json.dumps(d,ensure_ascii=False,separators=(',',':')))


if __name__=='__main__':
    publish({'districts':pl_study(),'trentino':tn_study()})
