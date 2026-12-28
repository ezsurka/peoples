"""Recover missing settlement returns without replacing a verified observation.

Use the 1900 population register and independent GISta 1910 counts in Slovakia.
Match Romanian names within the county and commune in the census table.
"""
from collections import Counter, defaultdict
from pathlib import Path
import csv, re, zipfile

from shapely import Point
from balkan_tables import normal
from city_returns import cells
from local_areas import pack
from official_areas import layers, GEO
from settlement_repairs import CODES, detail, record
from spatial import read, polygon
from tk_rows import norm, tables
from tile_frontiers import project
import numpy as np


def distance(p,tile):
    point=Point(project(np.array([p[3:5]]))[0]*10000)
    return min(polygon(part).distance(point) for part in tile[-1])


def border_seats(data,places,links,tiles):
    # A border may split a large rural estate, leaving the seat in
    # a different country from the largest part of the old polygon.
    prior={v:k for k,sub in read('comparisons').items()for v in sub}
    for k,row in read('communes').items():
        prior.update({v:'RO56_'+k for v in row['villages']})
    seats={}
    for pid,uid in prior.items():
        if not pid.startswith('M') or not uid.startswith(('Z','U')):continue
        targets={r[0]for r in links.get(pid,{}).values()}
        if len(targets)!=1:continue
        dest,=targets
        if not dest.startswith('U') or dest[1:3]==uid[1:3] or dest not in tiles:continue
        tile=tiles[dest]
        d=distance(places[pid],tile)
        if d==0 or (pid==tile[6] and d<=80):
            seats[pid]=dest
    # GISta's present name for Szőgye is Kisbajcs. Ószentiván became
    # Tiszasziget in 1955. Neither old place has a modern census link.
    for pid,old,dest,name in [('M0303037','Szőgye','UHU21_22886','Kisbajcs'),
                             ('M4813016','Ószentiván','UHU21_16966','Tiszasziget')]:
        assert old in places[pid][:2] and tiles[dest][0]==name and distance(places[pid],tiles[dest])<=80
        seats[pid]=dest
    print('Seats divided by later borders',len(seats))
    assert len(seats)==20 and seats['M1702039']=='USK21_515728',seats
    data['referenceSeats']=seats


def slovak_boundaries(data,tiles):
    # These three municipalities were previously present only in the
    # fixed comparison layer. Use that identical GISCO edition in Tiles.
    missing={'506290','512702','510955'}
    shape={}
    seats={}
    for (co,t),code,name,g in layers():
        if co!='SK' or t!=2021 or code not in missing:continue
        uid='USK21_'+code
        x,y=GEO(*g.representative_point().coords[0])
        shape[uid]=[g]
        seats[uid]=[name,'','',x,y]
        assert uid not in tiles
        missing.remove(code)
        if not missing:break
    assert not missing
    for uid,paths in pack(shape,3035,seats).items():
        name,_,_,x,y=seats[uid]
        tiles[uid]=data['tiles'][uid]=[name,round(x,5),round(y,5),2021,'SK',uid[6:],None,paths]


def slovakia(data,places,links,tiles,add):
    slovak_boundaries(data,tiles)
    targets=defaultdict(list)
    for k,r in tiles.items():
        if k.startswith('USK21_'):targets[norm(r[0].split(' (')[0])].append(k)
    with open('MAI_NEV_ES_ORSZAG.csv') as file:
        labels={r[0]:r for r in csv.reader(file)if r[0]in places and r[0].startswith('M')}
    totals=defaultdict(list)
    with open('MO_NEP_1900.csv')as file:
        records=csv.reader(file)
        next(records)
        for n,k1,k2,label,rev in records:
            if n:totals[k2 or k1].append(int(n))
    ids=defaultdict(set)
    checks=defaultdict(set)
    for pid,label in labels.items():
        if len(totals[pid])!=1:continue
        row=next((x for x in places[pid][5]if x[2]=='h10'),None)
        if not row:continue
        ids[totals[pid][0],norm(label[1])].add(pid)
        groups=dict(zip(row[4][::2],row[4][1::2]))
        checks[totals[pid][0],row[3],*(groups.get(k,0)for k in ('hu','sk','de'))].add(pid)
    used={(r[2],r[5]):k for k,p in places.items()for r in p[5] if r[2].startswith('tksk')}
    ref=next(tables('sk4'))
    output=defaultdict(list)
    for i in range(3,11):
        src='tksk'+str(i)
        rows=tables(src[2:])
        header=next(rows)
        order=[header.index(key)for key in ref]
        blocks=defaultdict(list)
        for r in rows:
            if len(r)!=len(header):continue
            r=[r[j]for j in order]
            if not r[16].isdigit() or r[15] or not int(r[16]):continue
            if not all(not v or v.isdigit()for v in r[17:28])or sum(int(v or 0)for v in r[17:28])!=int(r[16]):continue
            blocks[r[1],r[4],r[9]].append(r)
        for (city,historic,district),group in blocks.items():
            first=[r for r in group if r[10:12]==['1900','A']]
            later=[r for r in group if r[10:12]==['1910','A']]
            if len(first)>1:
                first=[r for r in first if any(ids[int(r[16]),norm(w)] for w in r[4:7] if w)]
                later=[]
            if len(first)!=1:continue
            base=first[0]
            pop=int(base[16])
            named={k for w in base[4:7] if w for k in ids[pop,norm(w)]}
            # To extend a series beyond 1900 also require a unique match
            # to all four independent 1910 columns and the original county.
            confirmed=set()
            if len(later)==1:
                confirmed=checks[pop,*(int(v or 0)for v in later[0][16:20])]
            matched=confirmed if len(confirmed)==1 else named
            if len(matched)!=1:continue
            pid,=matched
            county=norm(labels[pid][5]).replace('eskishont','kishont')
            if not norm(base[12]).startswith(county):continue
            stable=len(confirmed)==1 and all(used.get((src,r[0]),pid)==pid for r in group if r[10]<='1941')
            near=[u for u in targets[norm(city)]if distance(places[pid],tiles[u])<=150]
            if len(near)!=1:continue
            unit,=near
            for r in group:
                if r[10]not in ('1900','1921','1930','1941') or r[11]not in ('A','N'):continue
                if r!=base and not stable or (src,r[0])in used:continue
                if not stable and named!={pid}:continue
                t=int(r[10])
                typ='L'if r[11]=='A'else'N'
                if any(v[0]==t and (v[1]==typ or v[3]!=int(r[16]))for v in places[pid][5]):continue
                keys='hu sk de rt rm jw cz ns stateless ot na'.split()
                if t in (1921,1930) and typ=='N':keys[1]='cslo'
                counts={k:int(n)for k,n in zip(keys,r[17:28],strict=True) if n and int(n)}
                desc=' · '.join(dict.fromkeys(n for n in (city,historic)if n))
                output[pid,t,typ].append((unit,record(t,typ,src,counts,r[0],desc)))
    totals=Counter()
    for (pid,t,m),options in sorted(output.items()):
        if len(options)!=1:continue
        (unit,row),=options
        src=row[2]
        prev=links.get(pid,{}).get(src)
        if prev and prev[0]!=unit:
            assert prev[1]=='inside' and pid in ('M1201026','M1603032'),(pid,prev,unit)
            if pid not in data['referenceSeats']:
                data['relink'].append([pid,src,prev[0],unit])
        data['referenceSeats'][pid]=unit
        add(pid,unit,row)
        totals[t,m]+=1
    print('New TK observations',sum(totals.values()),totals)


def ro_names(label,year):
    # Before the 1993 spelling reform â also appeared as î. Only fold
    # actual â in the modern spelling. Do not equate every a and i.
    return {normal(label),normal(label.lower().replace('â','î'))}if year==1992 else {normal(label)}


def ro_tables(filename):
    county=''
    block=None
    for i,line in enumerate(Path(filename).read_text().splitlines(),1):
        if line.startswith('<tr><th>'):
            if block:yield block
            block=None
            title,*values=cells(line)
            if '<a>' in line.split('<th class=n>')[0]:
                county=title.removeprefix('JUDETUL ')
            elif county and values and values[0].isdigit():
                title=re.sub('^(MUNICIPIUL|ORAS|COMUNA) ','',title)
                block=county,title,values,[]
        elif line.startswith('<tr><td>')and block:
            block[-1].append((i,*cells(line)))
    if block:yield block


def breakdown(src,values):
    if len(values)!=len(CODES[src].split())+1 or not values[0].isdigit() or int(values[0])<1:return
    if not all(v.isdigit() or v in ('-','*')for v in values[1:]):return
    diff=int(values[0])-sum(int(n)for n in values[1:]if n.isdigit())
    if diff<0 or diff and '*' not in values:return
    groups=detail(CODES[src],values)
    if set(groups)!={'su'}:return groups


def romania(data,places,links,tiles,add):
    # Start with a GeoNames village already located under the same SIRUTA
    # municipality in an independent census. Never re-use a parent subtotal.
    county={}
    nodes={}
    with zipfile.ZipFile('ro.zip')as f:
        for line in f.open('RO.txt'):
            code,name,_,_,_,_,kind,level,co,_,region,parent,*_=line.decode().split('\t')
            if level=='ADM1':county[region]=name
            pid='RO'+code
            unit='URO21_'+parent
            if kind!='P'or pid not in places or unit not in tiles:continue
            if not any(r[0]==unit for s,r in links.get(pid,{}).items()if s.startswith(('RO','wRO'))):continue
            nodes[pid]=(name,region,unit)
    for src,filename in [('RO1992','romania1992.html'),('RO2002','romania2002.html'),
                        ('RO2002L','roLang.html'),('RO2011','ro2011.html')]:
        year=int(src[2:6])
        m='L'if src.endswith('L')else'N'
        source2=f'wRO{year}{m}'
        variants=defaultdict(set)
        members=defaultdict(set)
        for pid,(name,region,unit)in nodes.items():
            parent=re.sub(r'^(municipiul|ora[şș](ul)?|comuna) ','',tiles[unit][0].lower())
            titles=ro_names(parent,year)
            names=ro_names(name,year)
            if unit=='URO21_13301' and year==1992:titles.add('colibasi')
            if unit=='URO21_62360' and year in (1992,2002):
                titles.add('basarabi')
                if name=='Murfatlar':names.add('basarabi')
            for region_name in ro_names(county[region],year):
                for title in titles:
                    for alt in names:variants[region_name,title,alt].add(pid)
        used={}
        exact=defaultdict(set)
        for pid,p in places.items():
            for r in p[5]:
                if r[:2]!=[year,m]:continue
                if r[2]in (src,source2)and len(r)>5:used[r[5]]=pid
                if r[2].startswith(('RO','wRO','v')):
                    for name in ro_names(p[0],year):exact[name,r[3]].add(pid)
                    unit=links.get(pid,{}).get(r[2],[None])[0]
                    if unit:members[unit].add(pid)
        accepted=[]
        for county_name,title,header,rows in ro_tables(filename):
            if not rows or not all(len(v)>=3 and v[2].isdigit()for v in rows):continue
            if sum(int(v[2])for v in rows)!=int(header[0]):continue
            if any(len(v)!=len(header)+2 for v in rows):continue
            # A suppressed village cell cannot be recovered from a parent.
            if any(col.isdigit()and all(v[i+2]=='-' or v[i+2].isdigit()for v in rows)
                   and int(col)!=sum(int(v[i+2])for v in rows if v[i+2]!='-')
                   for i,col in enumerate(header[1:],1)):continue
            candidates=[]
            seen=set()
            target=None
            for line,name,*values in rows:
                matching=variants[normal(county_name),normal(title),normal(name)]
                if len(matching)!=1:break
                pid,=matching
                unit=nodes[pid][2]
                if pid in seen or target and target!=unit:break
                target=unit
                seen.add(pid)
                n=int(values[0])
                if used.get(line,pid)!=pid:break
                existing=[v for v in places[pid][5]if v[0]==year]
                if any(v[3]!=n for v in existing):break
                if any(v[1]==m for v in existing):continue
                if exact[normal(name),n]-{pid}:break
                counts=breakdown(src,values)
                if not counts:break
                candidates.append((pid,unit,record(year,m,src,counts,line,f'{name} · {title} · {county_name}')))
            else:
                if candidates and members[target]<=seen:
                    accepted.extend(candidates)
        assert len({pid for pid,uid,r in accepted})==len(accepted)
        for pid,uid,r in accepted:add(pid,uid,r)
        print(src,len(accepted),'settlement returns',len({u for p,u,r in accepted}),'complete groups',sum(r[3]for p,u,r in accepted),'people')


def generate(data):
    census={p[6]:p for p in read('census')}
    main=read('official')
    tiles=main['tiles']
    links=main['links']
    for extra in (read('regional'),data):
        tiles.update(extra['tiles'])
        for pid,sources in extra['links'].items():links.setdefault(pid,{}).update(sources)
    for pid,rows in data['amendments'].items():
        census[pid][5].extend(rows)

    def add(pid,unit,row):
        assert not any(r[:2]==row[:2]for r in census[pid][5]),(pid,row)
        src=row[2]
        if src not in links.get(pid,{}):
            data['links'].setdefault(pid,{})[src]=[unit,'parent']
            links.setdefault(pid,{})[src]=[unit,'parent']
        census[pid][5].append(row)
        data['amendments'].setdefault(pid,[]).append(row)

    border_seats(data,census,links,tiles)
    slovakia(data,census,links,tiles,add)
    romania(data,census,links,tiles,add)
