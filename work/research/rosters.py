"""Keep full tabulations alongside maps when individual rows cannot be plotted.

Run from work with python3 -m research.rosters PATH_TO_ORIGINAL_INPUTS.
The map downloads none of the archive on startup.
"""
import csv
import html
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

HERE = Path(__file__).parent
ARCHIVE = HERE/'source-rows.zip'
INDEX = HERE/'source-rows.csv'
ISSUES = ('balance','unlocated','ambiguous','conflict','overlap','reserved')


def tables():
    with (HERE/'extent/dataset-audit.csv').open(encoding='utf-8-sig') as file:
        mapped = {r['series'] for r in csv.DictReader(file) if r['layer']=='local' and int(r['selected'])}
    with (HERE.parent/'additional-tables.csv').open(encoding='utf8') as file:
        return [r for r in csv.DictReader(file) if r['id'] in mapped and any(int(r[k]) for k in ISSUES)]


def records(source, body):
    if source=='wUA01':
        yield [1,'headings','latitude','longitude','place','zoom','type','district','region',
               'population','Ukrainian','Russian','other']
        for line,row in enumerate(json.loads(body[body.index(b'['):]),2):
            yield [line,'data',*row]
        return
    # Optional HTML closing tags. Keep the two languages of each header,
    # original line addresses, subtotals and suppressed values independently.
    for line,raw in enumerate(body.decode('utf-8-sig').splitlines(),1):
        # Some physical lines contain the end of one municipality
        # and a second independent row. Preserve both source addresses.
        for position,part in enumerate(re.split(r'<tr\b[^>]*>',raw,flags=re.I)[1:],1):
            fields = re.split(r'<t[dh]\b[^>]*>',part,flags=re.I)[1:]
            cells = [' '.join(html.unescape(re.sub('<[^>]*>','',s)).split()) for s in fields]
            if not cells:
                raise ValueError(f'No columns for {source} line {line}')
            address = line if position==1 else f'{line}#{position}'
            yield [address,'data' if re.match(r'\s*<td',part,re.I) else 'heading or total',*cells]


def encode(rows):
    buf = io.StringIO()
    csv.writer(buf,lineterminator='\n').writerows(rows)
    return buf.getvalue().encode('utf-8-sig')


def generate(root):
    with (HERE.parent/'sources.tsv').open(encoding='utf-8-sig') as file:
        paths = {url:path for path,url in csv.reader(file,delimiter='\t')}
    index = [['series','year','file','table_rows','data_lines','source_sha256','csv_sha256','source_url']]
    with ZipFile(ARCHIVE,'w') as archive:
        for row in tables():
            src,url = row['id'],row['raw_url']
            body = (root/paths[url]).read_bytes()
            rows = list(records(src,body))
            payload = encode(rows)
            filename = src+'.csv'
            n = sum(r[1]=='data' for r in rows)
            assert n>=int(row['kept']), (src,n,row['kept'])
            index.append([src,row['year'],filename,len(rows),n,sha256(body).hexdigest(),
                          sha256(payload).hexdigest(),url])
            archive.writestr(ZipInfo(filename),payload,compress_type=ZIP_DEFLATED,compresslevel=9)
        INDEX.write_bytes(encode(index))
        archive.writestr(ZipInfo(INDEX.name),INDEX.read_bytes(),compress_type=ZIP_DEFLATED)


def verify():
    with INDEX.open(encoding='utf-8-sig') as file:
        index = list(csv.DictReader(file))
    expected = {(r['id'],r['raw_url']) for r in tables()}
    if {(r['series'],r['source_url']) for r in index} != expected:
        raise ValueError('Refresh source rows for all affected editions')
    with ZipFile(ARCHIVE) as archive:
        assert archive.read(INDEX.name)==INDEX.read_bytes()
        for item in index:
            body = archive.read(item['file'])
            assert sha256(body).hexdigest()==item['csv_sha256']
            records = list(csv.reader(io.StringIO(body.decode('utf-8-sig'))))
            assert len(records)==len({r[0] for r in records})==int(item['table_rows'])
            assert sum(r[1]=='data' for r in records)==int(item['data_lines'])
            if item['series']=='wPLnowogrodzkie':
                second, = [r for r in records if r[0]=='17#2']
                assert 'Lachowicze' in second[2] and second[3]=='2819'
    print(len(index),'complete source tables,',sum(int(r['data_lines']) for r in index),'data lines')


if __name__=='__main__':
    if len(sys.argv)>1:
        generate(Path(sys.argv[1]))
    verify()
