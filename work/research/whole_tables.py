"""Preserve original tables before the geography, overlap and disclosure filters."""
import argparse
from collections import Counter
import csv
import gzip
from hashlib import sha256
import html
import io
import json
from pathlib import Path
import re

from .integrate import HERE, catalogue, series, unpack
from .read_tables import html_table

FOLDER = HERE/'rosters'
POLAND = ('bialostockie','kieleckie','lodzkie','lubelskie','nowogrodzkie','poleskie',
          'slask-cieszynski','warszawskie','wolynskie','ziemia-wilenska')
FILES = {
    **{f'CZ{year}':f'czechia{year}.html' for year in (2001,2011,2021)},
    '+CZ2021L':'bal/czechia-lang-loc2021.htm',
    **{'wPL'+part.replace('-',''):f'v5/pl-{part}.htm' for part in POLAND},
    'wPL02':'v5/poland-ethnic-comm2002.htm',
    'wUA01':'v5/uapoints.js',
}
SUMMARY = 'https://pop-stat.mashke.org/poland-census-1921-ethnic/total.htm'
EMPIRE = 'https://pop-stat.mashke.org/empire1897-lang-counties-cities.htm'
POINTS = 'https://datatowel.in.ua/wp-content/pages/metro-ranges/lsetls.js'


def parse_table(source):
    # A row address includes its position on the line. In Nowogródzkie
    # the return for Lachowicze follows a different row on line 17.
    for line, text in enumerate(source.splitlines(),1):
        for pos, part in enumerate(re.split(r'<tr\b[^>]*>',text,flags=re.I)[1:],1):
            cells = re.split(r'<t[dh]\b[^>]*>',part,flags=re.I)[1:]
            values = [html.unescape(re.sub(r'<[^>]+>','',s)).strip() for s in cells]
            kind = ('header' if 'class=bt' in part else
                    'detail' if part.startswith('<td') and values[0].startswith('-') else
                    'local' if part.startswith('<td') else
                    'region' if '<a>' in cells[0] else 'parent')
            yield [line,pos,kind,*values]


def table(source):
    raw = list(parse_table(source))
    width = max(map(len,raw))
    assert raw[0][2]=='header' and all(len(r) in (width,width-1) for r in raw)
    # Retain every header, including the Polish and English labels that
    # disagree in 2002. A blank trailing column differs from an ellipsis.
    headings = ['source_line','position','level','place','population']
    yield [*headings,*(f'c{i:02}' for i in range(1,width-len(headings)+1))]
    for row in raw:
        yield row+['']*(width-len(row))


def points(source):
    assert source.startswith('var json = [')
    records = json.loads(source[source.index('['):])
    assert len(records)==len(source.strip().splitlines())-2
    yield ['source_line','latitude','longitude','place','source_value','type','district',
           'region','population','Ukrainian','Russian','Other','check']
    for line,row in enumerate(records,2):
        assert len(row)==11 and all(isinstance(n,int) and n>=0 for n in row[7:])
        flag = 'exceeds population' if sum(row[8:])>row[7] else ''
        yield [line,*row,flag]


def serialize(rows):
    stream = io.StringIO()
    csv.writer(stream,lineterminator='\n').writerows(rows)
    return stream.getvalue().encode('utf-8-sig')


def inspect(code, body):
    rows = list(csv.DictReader(io.StringIO(body.decode('utf-8-sig'))))
    assert len(rows)==len({(r['source_line'],r.get('position')) for r in rows})
    if code=='wUA01':
        local = rows
        assert sum(bool(r['check']) for r in rows)==12
        for r in rows:
            assert bool(r['check'])==(sum(int(r[k]) for k in ('Ukrainian','Russian','Other'))>int(r['population']))
        control = 48240638
    else:
        local = [r for r in rows if r['level']=='local']
        totals = [int(r['population']) for r in rows if r['level']=='region']
        control = sum(totals) if code.startswith('wPL') and code!='wPL02' else totals[0]
        if code=='wPLnowogrodzkie':
            extra, = [r for r in rows if r['position']=='2']
            assert (extra['source_line'],extra['place'],extra['population'])==('17','Lachowicze','2819')
        if code=='wPL02':
            assert sum(r['c01']=='…' for r in local)==1533
        assert all(r['population'].isdecimal() or r['population']=='-' for r in local)
    population = sum(int(r['population']) for r in local if r['population']!='-')
    assert population==control, (code,population,control)
    return len(rows),len(local),population


def controls(folder):
    # The country overview includes six additional provincial totals.
    # The Russian census lists urban and rural detail below its counties.
    # These are both independent products, never extra map contributions.
    index = [['file','source_url','source_sha256','csv_sha256']]
    for name,url in [('poland1921',SUMMARY),('empire1897',EMPIRE)]:
        path = folder/url.rsplit('/',1)[1]
        rows = list(html_table(path))
        fields = ['ordinal','level','place','population']
        cols = [*fields,*(f'c{i:02}' for i in range(1,len(rows[0][2])-1))]
        output = [cols]
        for i,k,r in rows:
            assert len(r)+2==len(cols)
            level = ('header' if k=='h' else 'control' if k=='hap' else 'province'
                     if name=='poland1921' or k=='hp' else 'county' if k=='db' else 'detail')
            output.append([i,level,*r])
        body = serialize(output)
        filename = name+'.csv.gz'
        (FOLDER/filename).write_bytes(gzip.compress(body,mtime=0))
        index.append([filename,url,sha256(path.read_bytes()).hexdigest(),sha256(body).hexdigest()])
    (FOLDER/'controls.csv').write_bytes(serialize(index))


def check_controls():
    with (FOLDER/'controls.csv').open(encoding='utf-8-sig') as file:
        summaries = list(csv.DictReader(file))
    assert [r['source_url'] for r in summaries]==[SUMMARY,EMPIRE]
    for meta in summaries:
        body = gzip.decompress((FOLDER/meta['file']).read_bytes())
        assert sha256(body).hexdigest()==meta['csv_sha256']
        rows = list(csv.DictReader(io.StringIO(body.decode('utf-8-sig'))))
        assert list(range(1,len(rows)+1))==[int(r['ordinal']) for r in rows]
        totals = [r for r in rows if r['level']=='control']
        def values(row):
            return [int(v) if v!='-' else 0 for k,v in row.items() if k not in ('ordinal','level','place')]
        def combined(items):
            return list(map(sum,zip(*(values(r) for r in items))))
        if meta['source_url']==SUMMARY:
            regions = [r for r in rows if r['level']=='province']
            assert len(regions)==17 and len(totals)==1
            assert totals[0]['population']=='25384474'
            # Only these columns are disclosed in every region.
            common = [k for k in list(rows[0])[3:] if all(r[k]!='…' for r in regions)]
            assert len(common)==11 and 'population' in common
            for key in common:
                assert sum(int(r[key]) if r[key]!='-' else 0 for r in regions)==int(totals[0][key])
            # Match both the capital and the surrounding voivodeship.
            provincial = []
            for part in POLAND:
                with gzip.open(FOLDER/('wPL'+part.replace('-','')+'.csv.gz'),'rt',encoding='utf-8-sig') as file:
                    provincial.extend(int(r['population']) for r in csv.DictReader(file) if r['level']=='region')
            assert len(provincial)==11 and Counter(provincial)<=Counter(int(r['population']) for r in regions)
        else:
            assert len(totals)==7 and totals[-1]['place']=='Сверх того'
            assert combined(totals[1:-1])==values(totals[0]) and totals[0]['population']=='125640021'
            assert sum(r['level']=='county' for r in rows)==764
            for part,stop in zip(totals[1:-1],totals[2:]):
                entries = rows[int(part['ordinal']):int(stop['ordinal'])-1]
                assert combined(r for r in entries if r['level']=='county')==values(part)


def collect(inputs):
    with (HERE.parent/'census-coverage.csv').open(encoding='utf-8-sig') as file:
        sources = {r['series']:r for r in csv.DictReader(file)}
    manifest = [['series','year','file','source_url','source_sha256','csv_sha256','all_rows',
                 'local_rows','population','mapped_before_extent']]
    for code, path in FILES.items():
        raw = (inputs/path).read_bytes()
        source = raw.decode('utf-8-sig')
        body = serialize((points if code=='wUA01' else table)(source))
        name = code+'.csv.gz'
        meta = sources[code]
        stats = inspect(code,body)
        manifest.append([code,meta['year'],name,POINTS if code=='wUA01' else meta['source_url'],
                         sha256(raw).hexdigest(),sha256(body).hexdigest(),*stats,meta['observations']])
        (FOLDER/name).write_bytes(gzip.compress(body,mtime=0))
        print(code,*stats)
    (FOLDER/'index.csv').write_bytes(serialize(manifest))


def verify():
    check_controls()
    with (FOLDER/'index.csv').open(encoding='utf-8-sig') as file:
        records = list(csv.DictReader(file))
    assert [r['series'] for r in records]==list(FILES)
    with (HERE.parent/'census-coverage.csv').open(encoding='utf-8-sig') as file:
        published = {(r['series'],r['year']):r for r in csv.DictReader(file)}
    totals = Counter()
    for r in records:
        code = r['series']
        source = published[code,r['year']]
        assert r['source_url']==(POINTS if code=='wUA01' else source['source_url'])
        body = gzip.decompress((FOLDER/r['file']).read_bytes())
        assert sha256(body).hexdigest()==r['csv_sha256'],code
        n,count,population = inspect(code,body)
        assert [str(n),str(count),str(population)]==[r[k] for k in ('all_rows','local_rows','population')]
        assert int(source['observations'])<=count and source['observations']==r['mapped_before_extent']
        totals.update(local=count,mapped=int(source['observations']))
    print('Complete source files',len(records),'local rows',totals['local'],'mapped before extent',totals['mapped'])
    packed = unpack('returns')
    assert packed.keys()=={series(s) for s in catalogue()}
    for s in catalogue():
        code = series(s)
        rows = packed[code]
        assert len(rows)==len({r[3] for r in rows})==int(s['rows'])
        assert sum(r[4] for r in rows)==int(s['control'])
        assert all(sum(r[5][1::2])==r[4] for r in rows)
        assert len(rows)==int(published[code,s['year']]['observations'])
    print('Balanced editions',len(packed),'rows',sum(map(len,packed.values())))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--collect',type=Path,help='local cache root containing the original downloads')
    parser.add_argument('--summaries',type=Path,help='directory containing the Polish and Russian overview tables')
    args = parser.parse_args()
    if args.summaries:
        controls(args.summaries)
    if args.collect:
        collect(args.collect)
    verify()
