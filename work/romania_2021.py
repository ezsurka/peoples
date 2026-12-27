"""Reconcile both 2021 Romanian census tables with ISPMN municipality codes."""
import json
from collections import defaultdict, Counter
from pathlib import Path
from shapely.geometry import shape, Point
from augment import tablerows, readcounts, romanian

built=Path('built')
ro_data='v11/raw/ispmn-ro.json'
tag='https://ispmn.gov.ro/maps_2022/index.html'


def load_tables():
    # Keep the original table's suppressed balance. Some cells displayed in the
    # online map are rounded, so use the map for identity and geography only.
    units={}
    entries=defaultdict(dict)
    rows=json.load(open(ro_data))['features']
    for feature in rows:
        rec=feature['properties']
        code=str(rec['sirsup'])
        assert code not in units
        units[code]=(rec,shape(feature['geometry']))
    assert len(units)==3181 and sum(p['poprez'] for p,g in units.values())==19053815
    for m,file,keys in [('N','ro2021.html','ro hu rm ua de tr rl ta sr sk bg hr it jw pl gr cz am mk rt al ot na'),
                        ('L','v5/romania-lang-comm2021.htm','ro hu rm ua tr de ru ta sr sk hr bg it pl cz gr yi rt am al mk ot na')]:
        table={};county=''
        for j,k,r in tablerows(file):
            name=romanian(r[0])
            if k=='title':continue
            if k in ('region','parent'):county=name
            if k!='data' or name.startswith('sectorul') or r[0].startswith('-'):continue
            n,d=readcounts(r[1:],keys)
            assert (name,county,n) not in table and sum(d.values())==n
            table[name,county,n]=(j,d)
        assert len(table)==3181
        for code,(rec,g) in units.items():
            n=rec['poprez']
            # Name of seat vs commune, and î/â spelling. Both still have to
            # match the county and resident population in both census tables.
            name={'15493':'ciofrangeni','27169':'abramut'}.get(code,romanian(rec['uat_ro']))
            j,d=table.pop((name,romanian(rec['megye']),n))
            entries[code][m]=(j,d)
        assert not table
    return units,entries


def complete():
    units,entries=load_tables()
    ps=json.load(open(built/'census.json'))
    codes=defaultdict(list)
    for k,(data,g) in units.items():codes[data['poprez']].append(k)
    linked={};miss=Counter();new=Counter()
    # These are other villages within the same county. The 2021 municipal
    # observation belongs to a different unit, more than 10 km away.
    separated={'RO673167':'17334','RO682416':'15313','RO673397':'38063'}
    for p in ps:
        rr=[r for r in p[5] if r[2] in ('RO2021','wRO2021N','wRO2021L') and r[0]==2021]
        if not rr:continue
        point=Point(*p[3:5])
        dist,k=min((units[k][1].distance(point),k) for k in codes[rr[0][3]])
        data=units[k][0]
        if dist>.02:
            assert romanian(data['uat_ro'])==romanian(p[0]) and romanian(data['megye'])==romanian(p[2]),(p,k)
        if p[6] in separated:
            assert k==separated[p[6]] and dist>.18 and len(rr)==1
            p[5]=[r for r in p[5] if r not in rr]
            assert p[5]
            continue
        assert dist<.075 and k not in linked,(p[0],k)
        linked[k]=p
        for r in rr:
            d=dict(zip(r[4][::2],r[4][1::2]))
            if d!={key:v for key,v in entries[k][r[1]][1].items() if v}:miss[r[2]]+=1
    print('Existing 2021 units',len(linked),'different groupings',miss,flush=True)
    assert len(linked)==3106
    for k,(row,g) in units.items():
        p=linked.get(k)
        label={'15493':'Ciofrângeni','27169':'Abrămuț'}.get(k,row['uat_ro'])
        if p is None:
            pt=g.representative_point()
            p=[label,row['uat_hu'] or '',row['megye'],round(pt.x,5),round(pt.y,5),[],'ROU'+k,'']
            ps.append(p);linked[k]=p
        for m in 'NL':
            j,values=entries[k][m]
            pair=next((r for r in p[5] if r[:2]==[2021,m]),None)
            if pair:continue
            v=[a for key,val in sorted(values.items(),key=lambda z:-z[1]) if val for a in (key,val)]
            p[5].append([2021,m,'wRO2021'+m,row['poprez'],v,j,f"{label} · {row['megye']} · SIRUTA {k}"])
            new[m]+=1
        p[5].sort(key=lambda r:(r[0],r[1]=='L'))
    assert new=={'N':75,'L':87}
    print('Completed observations',new,'including 3 relocations')
    print('Crosswalk',len(linked),'municipalities')
    assert len({p[6] for p in linked.values()})==3181
    out={p[6]:k for k,p in linked.items()}
    for key,v in [('census',ps),('roCodes',out)]:
        (built/(key+'.json')).write_text(json.dumps(v,ensure_ascii=False,separators=(',',':')))


if __name__=='__main__':complete()
