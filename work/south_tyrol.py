"""Link ASTAT table 2 to its separate resident population table and GISCO."""
import csv
import json
from pathlib import Path
import re
import subprocess
import shapefile
from shapely.geometry import shape
from local_areas import pack

built=Path('built')


def read(key):
    return json.loads((built/(key+'.json')).read_text())


def residents(table):
    # Table 3.3, resident population 2001 / 1991 / 1981 / 1971.
    text=subprocess.check_output(['pdftotext','-layout','-f','81','-l','83',table,'-']).decode()
    rows={}
    for no,series in re.findall(r'^(\d{3})\s+.+?\s+((?:[\d.]+\s+){4})',text,re.M):
        rows['021'+no]=dict(zip((2001,1991,1981,1971),[int(v.replace('.','')) for v in series.split()]))
    assert len(rows)==116
    return rows


def import_tables():
    places={p[6]:p for p in read('census')}
    metadata=read('ext')
    titles=read('tableTitles')
    urls=dict(csv.reader(open('inputs.tsv' if Path('inputs.tsv').exists() else 'sources.tsv'),delimiter='\t'))
    labels={}
    for k,p in places.items():
        for r in p[5]:
            if r[2]=='wIT1991':
                label,no,_=r[6].split(' · ')
                code=no.split()[1]
                assert code not in labels
                labels[code]=(k,label)
    totals=residents('v5/tyrol04.pdf')
    assert labels.keys()==totals.keys()
    groups={}
    with shapefile.Reader('v9/lau21.zip') as t:
        for r in t.iterRecords():
            if r['CNTR_CODE']=='IT' and r['LAU_ID'] in labels:
                code=r['LAU_ID']
                assert r['YEAR']==2021 and r['GISCO_ID']=='IT_'+code
                k=labels[code][0]
                assert k not in groups
                groups[k]=[shape(t.shape(r.oid).__geo_interface__)]
    assert len(groups)==116
    geo=read('localAreas')
    geo['tyrol']=pack(groups,3035,places)
    entries=list(csv.DictReader(open('south-tyrol-1971-1981.csv')))
    assert len(entries)==len(labels) and {r['ISTAT'] for r in entries}==labels.keys()
    # Check all six columns separately against the district sums on PDF
    # page 26. Meran and Bozen share page 20 and are city districts.
    checks={
        18:[1036,29651,17,1587,28993,8],
        19:[2444,44614,55,2913,42286,31],
        20:[91429,42285,768,99652,38552,488],
        21:[15736,36239,130,16856,32398,65],
        22:[1180,29415,7694,1781,28255,6572],
        23:[5547,34953,303,7356,32616,192],
        24:[3046,13487,39,3349,12425,24],
        25:[3298,48932,8733,4265,44826,8076]
    }
    for page,expected in checks.items():
        cols=list(entries[0])[2:]
        assert [sum(int(v[c]) for v in entries if int(v['pdf_page'])==page) for c in cols]==expected
    assert list(map(sum,zip(*checks.values())))==[123716,279576,17739,137759,260351,15456]
    for year in (1971,1981):
        key='wIT'+str(year)
        titles[key]=str(year)+' · Municipality · Language group declaration'
        notes=('Italian, German and Ladin shares of valid declarations in ASTAT table 2. '
               'The population used for circle size comes from a separate resident count in Statistical Yearbook 2004, table 3.3. '
               'In 1981 the published proportions also include 56 people who arrived after census day province-wide.')
        metadata[key]=['ASTAT','South Tyrol · Italy','Municipality',urls['v9/astat81.pdf'],'shares',
                       notes,urls['v5/tyrol04.pdf']+'#page=81']
        for entry in entries:
            code=entry['ISTAT']
            k,label=labels[code]
            p=places[k]
            assert next(r[3] for r in p[5] if r[2]=='wIT1991')==totals[code][1991]
            counts={group:int(entry[group+str(year)]) for group in ('it','de','lad')}
            n=sum(counts.values())
            # The historical proportions are calculated from declarations,
            # never from residents. Retain the original counts with the source.
            shares=[v for g,c in sorted(counts.items(),key=lambda x:-x[1]) if c for v in (g,(20000*c+n)//(2*n))]
            assert abs(sum(shares[1::2])-10000)<=1 and min(shares[1::2])>0
            page=int(entry['pdf_page'])
            row=[year,'L',key,totals[code][year],shares,page,
                 f'{label} · ISTAT {code} · {n:,} declarations · Table 2, p. {page}']
            p[5]=[r for r in p[5] if r[2]!=key]+[row]
            p[5].sort(key=lambda r:(r[0],r[1]=='L'))
            if code=='021008':print(k,row)
    for name,obj in [('localAreas',geo),('census',list(places.values())),('ext',metadata),('tableTitles',titles)]:
        (built/(name+'.json')).write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':')))


if __name__=='__main__':
    import_tables()
