"""Recover the former settlements listed under Oradea in Varga, Bihor pp. 1–3.

These unnumbered sections have independent returns before incorporation.
Run after the general village importer and matching passes. Validate against
both GISta in 1910 and Varga's wider municipality totals before writing.
"""
from pathlib import Path
from collections import Counter
import csv
import json
import re

CITY='M3700001'
SUBURBS={'Episcopia Bihorului - Biharpüspöki':'M3709005',
         'Seleuş - Váradszőllős':'M3709043'}
DATES=['1900a','1920n','1930a','1930n','1941a','1941n']
ROOT=Path('built')


def table():
    rows={}
    section=None
    for page,block in enumerate(Path('pdf/bh.txt').read_text().split('\f')[:3],1):
        for line in block.splitlines():
            text=' '.join(line.split())
            if text.startswith('Municipiul Oradea - '):
                section='all'
            elif re.match(r'^\d+[.] ',text) or text.startswith('Podgoria - '):
                section=None
            elif text in SUBURBS:
                section=SUBURBS[text]
            elif section and text.split(' ')[0] in [*DATES,'1910a']:
                date,*columns=re.sub(r'\([a-z]\)','',text).split()
                assert len(columns)==10,(date,columns)
                cells=[0 if s in ('.','-') else int(s) for s in columns]
                total,ro,hu,de,other,*minor=cells
                language=date[-1]=='a'
                assert total==ro+hu+de+other and other>=sum(minor)
                counts=Counter(ro=ro,hu=hu,de=de,ot=other-sum(minor))
                counts.update(dict(zip(['yi' if language else 'jw','rm','ua','sr','sk'],minor)))
                assert (section,date) not in rows
                rows[section,date]=[int(date[:4]),'L' if language else 'N','vbh',total,
                    [v for k,n in counts.most_common() if n for v in (k,n)],page]
    return rows


def values(r):
    return Counter(dict(zip(r[4][::2],r[4][1::2])))


def main():
    data=json.loads((ROOT/'census.json').read_text())
    places={p[6]:p for p in data}
    rows=table()
    comparison=Path('Transylvania-1910-1920.csv')
    with comparison.open(encoding='utf-8-sig',newline='') as stream:
        header,*report=csv.reader(stream)
    report=[r for r in report if r[2] not in SUBURBS.values()]
    # A previous full refresh may already include the Vulcan supplement.
    assert sum(r[2]!='M5507012' for r in report)==3940
    for title,k in SUBURBS.items():
        p=places[k]
        earlier=rows[k,'1910a']
        original,=[r for r in p[5] if r[2]=='h10']
        assert original[3]==earlier[3] and all(values(original)[g]==values(earlier)[g] for g in ('ro','hu','de'))
        for date in DATES:
            record=rows[k,date]+[p[0]]
            prior=[r for r in p[5] if r[:2]==record[:2]]
            if prior:
                assert prior==[record]
            else:
                p[5].append(record)
            if date=='1920n':
                report.append([p[0],title.split(' - ')[1],k,p[3],p[4],original[3],earlier[3],record[3],'',
                    '1910 total and Romanian, Hungarian, German columns agree',
                    'https://www.kia.hu/kiakonyvtar/konyvtar/erdely/erd2002/bhetn02.pdf#page='+str(record[5])])
        p[5].sort(key=lambda r:(r[0],r[1]=='L'))
    for date in DATES:
        ref=rows['all',date]
        records=[next(r for r in places[k][5] if r[:2]==ref[:2]) for k in (CITY,*SUBURBS.values())]
        combined=sum(map(values,records),Counter())
        assert sum(r[3] for r in records)==ref[3] and combined==values(ref),(date,combined,values(ref))
        print('Oradea and both former settlements',date,ref[3])
    (ROOT/'census.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))
    with comparison.open('w',encoding='utf-8-sig',newline='') as out:
        writer=csv.writer(out)
        writer.writerow(header)
        writer.writerows(sorted(report))


if __name__=='__main__':
    main()
