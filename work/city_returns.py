"""City returns and council geography for former Yugoslavia."""
from collections import Counter,defaultdict
from pathlib import Path
import re
import shapefile
from shapely.geometry import shape
from spatial import read
from balkan_tables import normal,composite
from regional import outline

COLUMNS={
    (1948,'*'):'sr hr sl mk um al hu me vl tr sk it rm ro bg de cz rua ru ou',
    (1953,'RS'):'sr hr sl mk me yud bg al vl tr osl onsl',
    (1953,'HR'):'sr hr sl mk me yud skcz it hu de osl onsl',
    (1961,'*'):'sr hr mu sl mk me al hu rm yu ot',
    (1981,'*'):'sr hr mu sl mk me al hu rm yu ot',
    (2021,'*'):'mk al tr rm vl sr bs ot ud na admin'
}


def cells(line):
    return [re.sub('<[^>]+>','',s).strip()for s in re.split(r'<t[dh]\b[^>]*>',line)[1:]]


def counts(values,year,co):
    keys=COLUMNS[year,co if year==1953 else '*'].split()
    n=int(values[0])
    result=Counter()
    for k,v in zip(keys,values[1:],strict=True):
        if v not in ('-','0'):result[k]=int(v)
    assert n==sum(result.values()),(year,co,n,result)
    return result


def census_row(t,src,totals,line,note):
    pairs=[v for pair in sorted(totals.items(),key=lambda z:(-z[1],z[0]))for v in pair]
    return [t,'N',src,sum(totals.values()),pairs,line,note]


def cities(data,official):
    # The city headings cover the districts below them. The 1961 and
    # 1981 city parts are disjoint settlement rows, excluding subtotals.
    sources=read('ext')
    data['replaced']=[]
    for pid,co,year,name,idx,stop,expected in [
        ('SI3196359','SI',1948,'Grad Ljubljana',[586],593,115095),
        ('H7200001','HR',1948,'Grad Zagreb',[3821],3828,279623),
        ('RS792680','RS',1948,'Grad Beograd',[5246],5255,367816),
        ('RS792680','RS',1953,'GRAD BEOGRAD',[83],108,470172),
        ('RS787657','RS',1953,'GRAD NIŠ',[940],944,60704),
        ('H7200001','HR',1953,'GRAD ZAGREB',[824],834,350829),
        ('SI3195506','SI',1961,'MARIBOR (DEL)',[19653,19736,19765],0,82530),
        ('M2300003','RS',1981,'NOVI SAD /DEO/',[28412,28416,28420,28427,28429],0,170020),
        ('HR3190586','HR',1981,'SLAVON. BROD',[12791],0,47583)
    ]:
        key=f'+{co}{year}N'
        rows=(Path('bal')/sources[key][3].split('/')[-1]).read_text().splitlines()
        total=Counter()
        for i in idx:
            row=cells(rows[i-1])
            assert row[0]==name,row[:2]
            total.update(counts(row[2 if year==1981 else 1:],year,co))
        assert sum(total.values())==expected,(name,total)
        note=name
        if stop:
            components=Counter()
            for i in range(idx[0]+1,stop+1):
                components.update(counts(cells(rows[i-1])[1:],year,co))
            assert components==total,(name,total-components,components-total)
            data['replaced'].append([key,idx[0]+1,stop])
            note+=' · city total including lines '+str(idx[0]+1)+'–'+str(stop)
        elif len(idx)>1:
            note+=' · city parts on lines '+', '.join(map(str,idx))
        data['amendments'].setdefault(pid,[]).append(census_row(year,key,total,idx[0],note))
        units={v[0]for v in official['links'][pid].values()}
        assert len(units)==1
        data['links'].setdefault(pid,{})[key]=[units.pop(),'city']
        print(name,year,expected)
    tiles=official['tiles']
    for label,code,pid,size in [('Belgrade','belgrade','RS792680',17),('Niš','nis','RS787657',5)]:
        members=sorted(k for k,t in tiles.items() if k.startswith('URS21_') and t[0].startswith(label+' - '))
        assert len(members)==size
        unit,tile=composite(tiles,'RS',label,code,members)
        tile[6]=pid
        data['tiles'][unit]=tile
        data['owners'].update(dict.fromkeys(members,unit))


def macedonia(data,official):
    # A 2011 village code ends in a two-digit locality. Its prefix gives
    # one of 84 municipalities. Kičevo later absorbed four neighbours.
    # Skopje is published as a single urban settlement across ten units.
    tiles=official['tiles']
    village_shapes={}
    with shapefile.Reader('v11/raw/lau2011.zip')as src:
        for record in src.iterRecords():
            if record['CNTR_CODE']=='MK':
                code=record['LAU_ID']
                village_shapes[code]=(record['LAU_NAME'],shape(src.shape(record.oid).__geo_interface__))
    missing=outline('MK',2011,{k:v for k,v in village_shapes.items() if 'UMK11_'+k not in tiles},{})
    tiles.update(missing)
    data['tiles'].update(missing)
    urban=sorted(k for k,v in tiles.items() if k.startswith('UMK11_') and v[0].startswith('Skopje - '))
    assert len(urban)==10
    city,city_tile=composite(tiles,'MK','Skopje','urban',urban)
    city_tile[6]='MK785842'
    data['tiles'][city]=city_tile
    data['skopje']={k:city for k in urban}
    urban_codes={k[:-2]for k in urban}
    cross=defaultdict(Counter)
    for p in read('census'):
        ref=official['links'].get(p[6],{}).get('+MK2021N')
        if not ref:continue
        row=next(r for r in p[5] if r[2]=='+MK2021N')
        cross[ref[0][:-2]][row[6].split(' · ')[-1]]+=1
    groups=defaultdict(list)
    for v in sorted(village_shapes):
        k='UMK11_'+v
        prefix=k[:-2]
        if prefix in urban_codes:name='Skopje'
        else:
            top=cross[prefix].most_common()
            name,num=top[0]
            assert num>sum(cross[prefix].values())/2,(prefix,top)
        groups[name].append(k)
    assert len(groups)==71 and sum(map(len,groups.values()))==1775
    totals=defaultdict(Counter)
    lines={}
    path=Path('bal/macedonia-ethnic-loc2021.htm')
    names={normal(k):k for k in groups}
    n=0
    for i,line in enumerate(path.open(),1):
        if not line.startswith('<tr><th>'):continue
        r=cells(line)
        if i==14:
            national=counts(r[2:],2021,'MK')
            continue
        name='Skopje' if n<10 else names[normal(r[1])]
        n+=1
        totals[name].update(counts(r[2:],2021,'MK'))
        lines.setdefault(name,i)
    assert n==80 and groups.keys()==totals.keys()
    assert sum(totals.values(),Counter())==national and sum(national.values())==1836713
    src='wMK2021D'
    data['ext'][src]=['Population Statistics','North Macedonia','Municipality','https://pop-stat.mashke.org/'+path.name,
        'municipal','2021 census municipality total. The ten municipalities of Skopje form one comparison area.']
    for name,members in sorted(groups.items()):
        code='skopje' if name=='Skopje' else members[0][6:-2]
        unit,tile=composite(tiles,'MK',name,code,members)
        data['tiles'][unit]=tile
        data['owners'].update(dict.fromkeys(members,unit))
        if name=='Skopje':data['owners'][city]=unit
        pid='TOT'+unit
        row=census_row(2021,src,totals[name],lines[name],name)
        data['census'].append([name,'','MK',tile[1],tile[2],[row],pid,''])
        data['links'][pid]={src:[unit,'municipality']}
        data['municipal'][unit]=pid
    print('North Macedonia',len(groups),'areas',sum(national.values()))


def slovakia(data,official):
    # The countrywide Slovak returns supply one city total. The GISCO
    # inventory instead contains 17 and 22 boroughs, including boroughs
    # that have no separate census point. Dissolve the entire inventory.
    tiles=official['tiles']
    for name,pid,size in [('Bratislava','M1900001',17),('Košice','M2800001',22)]:
        areas={}
        with shapefile.Reader('v9/lau21.zip')as src:
            for a in src.iterRecords():
                if a['CNTR_CODE']=='SK' and a['LAU_NAME'].startswith(name+' - '):
                    areas[a['LAU_ID']]=(a['LAU_NAME'],shape(src.shape(a.oid).__geo_interface__))
        assert len(areas)==size
        missing=outline('SK',2021,{k:v for k,v in areas.items()if 'USK21_'+k not in tiles},{})
        tiles.update(missing)
        data['tiles'].update(missing)
        members=sorted('USK21_'+k for k in areas)
        unit,tile=composite(tiles,'SK',name,normal(name),members)
        tile[6]=pid
        data['tiles'][unit]=tile
        data['owners'].update(dict.fromkeys(members,unit))
        print(name,len(members),'boroughs',len(missing),'additional outlines')



def generate(data):
    official=read('official')
    cities(data,official)
    macedonia(data,official)
    slovakia(data,official)
