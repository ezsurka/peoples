"""Preserve entire republic and oblast tables. Do not mix nested units."""
import csv
import gzip
from hashlib import sha256
from io import StringIO
from pathlib import Path
import sys

from .read_tables import html_table

FOLDER = Path(__file__).parent/'extent/candidates'
# Table rows including repeated headings, columns, USSR, Ukrainian SSR, Moldavian SSR.
CONTROLS = {
    1959: (623,129,208826650,41869046,2884477),
    1970: (599,125,241720134,47126517,3568873),
    1979: (594,127,262084654,49609333,3949756),
    1989: (581,132,285742511,51452034,4335360),
}
# In the later editions only these urban or rural rows differ from their denominators.
DIFFERENCES = {1970:{271:-9},1979:{},1989:{41:1,42:-1,44:-1,45:1}}
# These editions also publish national rows with non-additive subcolumns.
# Retain the complete tables separately from the later reporting grids.
EARLY = {
    1926:(740,180,147027915,(5,445,490,638,652,659,676,722)),
    1939:(490,103,170557093,(5,250,303,323,338,345,362,409,429,449,469)),
}
SOURCES = {
    1926:'1714f90c7de5b60a83bdb83116876a8b3d3a5d41ccd6f7cafa547e66df30e0d2',
    1939:'cd217206b55656485ae198d97def99ad358a8bb717dde46c227661e40b4c7d30',
    1959:'593c8148b58b2127272d04a7f5a9596d23c13928d73f3c6db8d861eb40d21f56',
    1970:'14691e26a3f9a6eeb9f48fe5df950c9b37d8a1693513b74d6c6a222f1aa66342',
    1979:'93ca95b786704b1230fdedac2102f713510e05e2e49babf8d7443cc7e05ce4ff',
    1989:'bfec0e791ae99531519212bdeee0259bef2997fe7a4e7a084a60d34ea68024f1',
}


def filename(year):
    return FOLDER/f'ussr{year}.csv.gz'


def width(year):
    return (EARLY if year in EARLY else CONTROLS)[year][1]


def check(year, rows):
    if year in EARLY:
        height,ncols,union,parts = EARLY[year]
        assert len(rows)==height and rows[1][2][:2]==['СССР',str(union)]
        assert all(i==j and len(r)==ncols for j,(i,_,r) in enumerate(rows,1))
        cols = [i for i,h in enumerate(rows[0][2]) if i>=1 and not h.startswith('в т.ч.')]
        def vector(i):
            fields = rows[i-1][2]
            assert all(fields[j].isdecimal() or fields[j] in ('-','…','') for j in cols)
            counts = [int(fields[j]) if fields[j].isdecimal() else 0 for j in cols]
            assert counts[0]==sum(counts[1:])
            return counts
        assert list(map(sum,zip(*(vector(i)for i in parts))))==vector(2)
        return
    height,width,union,ukraine,moldova = CONTROLS[year]
    assert len(rows)==height
    republics = {}
    ukrainian = []
    missing = 0
    differences = {}
    for expected,(i,kind,fields) in enumerate(rows,1):
        assert i==expected and len(fields)==width
        if kind=='h':
            assert fields[1:]==rows[0][2][1:]
            continue
        name = fields[0]
        assert all(cell.isdecimal() or cell in ('-','…') for cell in fields[1:])
        missing += fields.count('…')
        if kind=='hap':
            assert name not in republics and (year==1959 or '…' not in fields)
            republic = name
            republics[name] = fields
        if kind=='hp' and republic=='Украинская ССР':
            ukrainian.append(fields)
        if year!=1959:
            delta = sum(int(x) for x in fields[2:] if x.isdecimal()) - int(fields[1])
            if delta:
                assert kind=='d' and name in ('г','с')
                differences[i] = delta
    assert len(republics)==16 and int(republics['СССР'][1])==union
    assert int(republics['Украинская ССР'][1])==ukraine
    assert int(republics['Молдавская ССР'][1])==moldova

    def reconcile(control, parts, limit):
        for j in range(1,limit):
            assert all(row[j]!='…' for row in parts)
            assert sum(int(row[j]) for row in parts if row[j]!='-') == (
                0 if control[j]=='-' else int(control[j])), (year,control[0],j)

    reconcile(republics['СССР'],[r for name,r in republics.items() if name!='СССР'],2 if year==1959 else width)
    assert len(ukrainian)==len({r[0] for r in ukrainian})==26
    # The 1959 tables have suppressed cells and overlapping group columns.
    reconcile(republics['Украинская ССР'],ukrainian,2 if year==1959 else width)
    if year==1959:
        assert missing==55342
    else:
        assert missing==0 and differences==DIFFERENCES[year]


def collect(folder):
    for year,digest in SOURCES.items():
        path = folder/f'ussr-ethnic{year}.htm'
        if not path.exists():
            path = path.with_suffix('.html')
        assert sha256(path.read_bytes()).hexdigest()==digest
        rows = list(html_table(path))
        check(year,rows)
        output = StringIO()
        writer = csv.writer(output,lineterminator='\n')
        writer.writerow(['row','source_class',*(f'c{i}' for i in range(1,width(year)+1))])
        writer.writerows([i,kind,*fields] for i,kind,fields in rows)
        filename(year).write_bytes(gzip.compress(output.getvalue().encode('utf-8-sig'),mtime=0))


def records(year):
    with gzip.open(filename(year),'rt',encoding='utf-8-sig',newline='') as source:
        data = csv.reader(source)
        assert next(data)==['row','source_class',*(f'c{i}' for i in range(1,width(year)+1))]
        rows = [(int(i),kind,fields) for i,kind,*fields in data]
    check(year,rows)
    return rows


def verify():
    for year in SOURCES:
        records(year)
    print('Six full Soviet tables. Four editions with 26 Ukrainian territories each.')


if __name__=='__main__':
    if len(sys.argv)>1:
        collect(Path(sys.argv[1]))
    verify()
