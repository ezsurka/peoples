"""Reconcile the published Croatian tables with GISCO municipal geography.

Rows use one-based HTML line numbers. The 2001 and 2021 enumerations
identify municipalities. The 2011 files additionally list settlements.
Use their municipal headings instead of summing an incomplete set of
geocoded villages. Validate the county subtotals before placing any rows.
"""
from collections import Counter, defaultdict
from pathlib import Path
import shapefile
from shapely.geometry import shape
from balkan_tables import normal, composite
from city_returns import cells
from regional import outline
from spatial import read

TABLES = {
    (2001,'N'): ('bal/croatia-ethnic2001.htm','hr sr bs it hu al sl cz rm me sk mk de rt ua ru jw pl ro bg tr at vl ot ra ud na'),
    (2011,'N'): ('croatia2011.html','hr sr bs it al rm hu sl cz sk me mk de rt ua ru pl jw ro tr bg at vl ot ra fa nc ud na'),
    (2011,'L'): ('bal/croatia-lang-loc2011.htm','hr sr it al bn rm hu sl scr cz sk mk hrs de ru rt ua ro me pl tr bg heb vl ot na'),
    (2021,'N'): ('bal/croatia-ethnic2021.htm','hr sr bs rm al it hu cz sl sk mk me de ua ru rt pl jw tr at ro bg vl ot ra fa nc ud na')
}
# Counties disambiguate e.g. Istria's Novigrad and Zadar's Novigrad.
COUNTY = {
    ('istarska','novigrad'):'02917', ('zadarska','novigrad'):'05371',
    ('istarska','svetanedelja'):'04324', ('zagrebacka','svetanedelja'):'04367',
    ('splitskodalmatinska','otok'):'03140', ('vukovarskosrijemska','otok'):'05355',
    ('splitskodalmatinska','starigrad'):'04138', ('zadarska','starigrad'):'04162',
    ('vukovarskosrijemska','privlaka'):'05835', ('zadarska','privlaka'):'05746'
}
SPELLING = {'barilovici':'barilovic','donjimartijanec':'martijanec','otokvinkovci':'otok',
            'skabrnje':'skabrnja','svetanedjelja':'svetanedelja','murterkornati':'murter'}
# Ten subdivisions between the 2001 and 2011 enumerations. See the register
# of territorial changes at https://hrcak.srce.hr/en/file/199891#page=35.
SPLITS = {'00604':'06203', '04448':'06211', '03166':'06220', '05304':'06238',
          '03638':'06246', '02828':'06254', '05002':'06262', '05347':'06289',
          '05169':'06297', '03484':'06319'}


def rows(year,measure,names):
    path,cols=TABLES[year,measure]
    totals=Counter()
    counties={}
    reported=defaultdict(Counter)
    units={}
    for i,line in enumerate(Path(path).read_text().splitlines(),1):
        if not line.startswith(('<tr><th>','<tr><td>')):continue
        if year==2011 and line.startswith('<tr><td>'):continue
        name,pop,*values=cells(line)
        if not pop.isdecimal():continue
        counts=Counter({k:int(n)for k,n in zip(cols.split(),values,strict=True) if n not in ('-','0')})
        assert sum(counts.values())==int(pop),(i,name,pop,sum(counts.values()))
        if i==14:
            national=counts
            continue
        if line.startswith('<tr><th>') and (year!=2011 or '<a>' in line):
            county=name.removesuffix(' županija')
            assert county not in counties
            counties[county]=counts
            if county!='Grad Zagreb' or year==2011:continue
        elif county=='Grad Zagreb' and year!=2011:
            # The 17 wards below the Zagreb city total are not cities.
            continue
        key=normal(name.removeprefix('Grad ').split(' - ')[0])
        key=normal(name.removeprefix('Grad ')) if normal(name.removeprefix('Grad ')) in names else SPELLING.get(key,key)
        choices=names.get(key,[])
        code=choices[0] if len(choices)==1 else COUNTY.get((normal(county),key))
        assert code in choices and code not in units,(year,i,county,name,code,choices)
        units[code]=(i,name,county,counts)
        totals.update(counts)
        reported[county].update(counts)
    assert len(counties)==21
    for k,v in counties.items():
        assert reported[k]==v,(k,reported[k]-v,v-reported[k])
    assert totals==national,(year,totals-national,national-totals)
    assert sum(totals.values())=={2001:4437460,2011:4284889,2021:3871833}[year]
    print(year,measure,len(units),'municipalities',sum(totals.values()),'residents')
    return units


def generate(data):
    official=read('official')
    tiles=official['tiles']
    names=defaultdict(list)
    with shapefile.Reader('v9/lau21.zip')as src:
        for record in src.iterRecords():
            if record['CNTR_CODE']!='HR':continue
            code,name=record['LAU_ID'],record['LAU_NAME']
            key=normal(name.removeprefix('Grad ').split(' - ')[0])
            names[key].append(code)
            if 'UHR21_'+code not in tiles:
                geom=shape(src.shape(record.oid).__geo_interface__)
                new=outline('HR',2021,{code:(name,geom)},{})
                data['tiles'].update(new)
                tiles.update(new)
    codes={code for entry in names.values() for code in entry}
    assert len(codes)==556
    pairs={}
    for parent,part in SPLITS.items():
        a,b='UHR21_'+parent,'UHR21_'+part
        uid,tile=composite(tiles,'HR',tiles[a][0],'h'+parent,[a,b])
        data['tiles'][uid]=tile
        pairs[parent]=uid
        data['owners'].update({a:uid,b:uid})
    # The 1910 reference for Ribnik includes Žakanje. One component is a
    # 2001 pair. Keep the whole union in the fixed comparison inventory.
    data['largerUnions']={pairs['05304']:'ZHR21_05568'}

    places={p[6]:p for p in read('census')}
    old={}
    for pid,p in places.items():
        for r in p[5]:
            if r[2]in ('+HR2001N','+HR2021N'):
                old[r[2],r[5]]=pid,r
    # The base pipeline uses names and coordinates. Keep existing place
    # identities wherever they agree with the confirmed municipality.
    amendments=data['amendments']
    additions={}
    old_ids=set()
    for (year,measure),(path,_) in TABLES.items():
        municipal=year==2011
        src=('w' if municipal else '+')+'HR'+str(year)+measure
        if municipal:
            url='https://pop-stat.mashke.org/'+('croatia-ethnic-loc2011.htm' if measure=='N' else 'croatia-lang-loc2011.htm')
            data['ext'][src]=['Population Statistics','Croatia','Municipality',url,'municipal',
                 'The published municipal total covers all its settlements. Pie charts show available settlement returns.']
        units=rows(year,measure,names)
        assert set(units)==codes-(set(SPLITS.values())if year==2001 else set())
        for code,(i,name,county,counts) in sorted(units.items()):
            base='UHR21_'+code
            unit=pairs.get(code,base) if year==2001 else base
            tile=tiles[base]
            values=[v for pair in sorted(counts.items(),key=lambda z:(-z[1],z[0]))for v in pair]
            r=[year,measure,src,sum(counts.values()),values,i,name+' · '+county]
            if municipal:
                pid='TOT'+base
                data['municipal'][base]=pid
            elif (src,i)in old:
                old_ids.add((src,i))
                pid,orig=old[src,i]
                assert dict(zip(orig[4][::2],orig[4][1::2]))==dict(counts)
                ref=official['links'].get(pid,{}).get(src)
                if ref and ref[0]!=base:
                    assert code in ('03824','03999'),(code,pid,ref)
                    data['withdraw'].append([pid,src,i])
                    pid='HRD'+code
                else:
                    if not ref or ref[0]!=unit:
                        data['relink'].append([pid,src,ref[0]if ref else None,unit])
                    continue
            else:
                pid='H7200001' if code=='01333' else 'HRD'+code
            if pid in places:
                assert not any(q[:2]==r[:2]for q in places[pid][5])
                amendments.setdefault(pid,[]).append(r)
            else:
                p=additions.setdefault(pid,[tile[0].removeprefix('Grad '),'','Croatia',*tile[1:3],[],pid,''])
                p[5].append(r)
            data['links'].setdefault(pid,{})[src]=[unit,'municipality']
    assert old_ids==old.keys()
    data['census'].extend(additions.values())
