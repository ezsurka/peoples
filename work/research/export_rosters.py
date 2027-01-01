"""Export the reviewed source rows separately from the interactive map."""
from collections import Counter
import csv
import gzip
from hashlib import sha256
from io import StringIO
from pathlib import Path
import json
import sys
import zipfile

from .bessarabia import counties
from .bulgaria import district_rows as bulgarian_districts
from .czechia import district_rows as czech_districts
from .integrate import MAP
from .map_audit import read_csv, verify as verify_map
from .moldavia1926 import OUTPUT, verify as check_moldavia
from .whole_tables import FOLDER, HERE, verify
from . import soviet_tables
from .thrace import census
from .turkey import index, read_provinces

REPO = 'https://github.com/ezsurka/peoplesofeurope/blob/main/work/research/'


ALBANIA = HERE/'extent/candidates/albania1991.csv'


def check_albania():
    # INSTAT, 1991 yearbook, p. 370. Table 254 uses thousands, table 255 people.
    national = {r['year']:json.loads(r['groups']) for r in read_csv(HERE/'countries/returns.csv')
                if r['code']=='AL' and r['basis']=='N'}
    with gzip.open(MAP/'returns.json.gz') as source:
        districts = json.load(source)['xAL1989N']
    assert len(districts)==len({r[2] for r in districts})==26
    summed = Counter()
    for *_,population,values in districts:
        groups = dict(zip(values[::2],values[1::2]))
        assert sum(groups.values())==population
        summed.update(groups)
    labels = {'al':'Albanian','gr':'Greek','mk':'Macedonian','sme':'Serbian and Montenegrin','ot':'Other'}
    national['1989'] = {labels[k]:v for k,v in summed.items()}
    rows = read_csv(ALBANIA)
    assert [r['date'][:4] for r in rows]==['1960','1979','1989']
    for r in rows:
        year = r['date'][:4]
        values = national[year]
        total = sum(values.values())
        other = total-values['Albanian']
        assert other==int(r['non_albanian'])
        assert values['Greek']==int(r['greek']) and values['Other']==int(r['other_nationalities'])
        if year=='1960':
            assert values['Yugoslav (1960 census grouping)']==int(r['macedonian_or_yugoslav'])
            assert r['serbian_montenegrin']=='-'
        else:
            assert values['Macedonian']==int(r['macedonian_or_yugoslav'])
            assert values['Serbian and Montenegrin']==int(r['serbian_montenegrin'])
        for key,n in [('total',total),('albanian',values['Albanian']),('other',other)]:
            assert round(n/1000,1)==float(r[key+'_thousands'])
            assert round(100*n/total,1)==float(r[key+'_pct'])
    print('Albania 1960 and 1979 national totals and all 26 districts in 1989 verified')


def comparison():
    source = read_csv(HERE/'import-audit.csv')
    visible = {(r['year'],r['series']):r for r in read_csv(HERE/'extent/import-audit.csv')}
    result = StringIO()
    writer = csv.writer(result,lineterminator='\n')
    writer.writerow(['year','series','unit','research_observations','map_observations','difference',
                     'access','auto_pie','auto_tiles','auto_historic','caption','source_url'])
    for row in source:
        shown = visible.pop((row['year'],row['series']),{})
        n, m = int(row['observations']), int(shown.get('observations',0))
        assert m<=n
        writer.writerow([row['year'],row['series'],row['unit'],n,m,n-m,shown.get('access','outside'),
                         *(shown.get('auto_'+key,0) for key in ('pie','area','historic')),
                         row['caption'],row['source_url']])
    assert not visible
    return result.getvalue().encode('utf-8-sig')


POLAND = HERE/'extent/candidates/poland1946.csv'


def check_poland():
    # GUS, 14 February 1946, supplement XVI. The next table (p. 1)
    # confirms the June 28 administrative geography. Notes a/b qualify the counts.
    with POLAND.open() as source:
        reader = csv.reader(source)
        header = next(reader)
        rows = list(reader)
    assert [int(r[0]) for r in rows]==list(range(1,38))
    vectors = {int(i):list(map(int,counts)) for i,_,_,_,*counts in rows}
    local = [int(i) for i,level,*_ in rows if level in ('city','province')]
    assert local==[13,14,15,16,17,18,19,22,23,27,28,29,32,33,36,37]
    unassigned = 304322
    for i,counts in vectors.items():
        assert counts[0]-sum(counts[1:])==(unassigned if i==1 else 0)
    # The former Free City occurs twice, within the previous lands and Gdańsk.
    assert vectors[5]==vectors[25]
    for parent,children in [(1,[2,3]),(1,[4,10]),(1,local),(2,[6,11]),(3,[8,12]),
                            (4,[6,8]),(5,[7,9]),(10,[11,12]),(10,[21,22,26,28,31,32,35]),
                            (19,[20,21]),(23,[24,26]),(29,[30,31]),(33,[34,35])]:
        total = list(map(sum,zip(*(vectors[k] for k in children),strict=True)))
        if parent==1:
            total[0] += unassigned
        assert total==vectors[parent],parent
    nation, = [r for r in read_csv(HERE/'countries/returns.csv')
               if r['code']=='PL' and r['year']=='1946' and r['basis']=='N']
    assert int(nation['total'])==vectors[1][0]
    assert json.loads(nation['groups'])=={**dict(zip(header[5:],vectors[1][1:],strict=True)),
                                           'Outside the nationality breakdown':unassigned}


def export(path):
    verify_map()
    verify()
    check_albania()
    check_poland()
    check_moldavia()
    soviet_tables.verify()
    census()
    counties()
    czech_districts()
    list(bulgarian_districts())
    for year in index():
        read_provinces(year)
    files = [ALBANIA, POLAND, MAP/'turkey.csv', *sorted(MAP.glob('turkey*.csv.gz')), HERE/'geometry/turkish-districts.csv',
             HERE/'extent/dataset-audit.csv', HERE/'source-rows.csv', HERE/'source-rows.zip',
             *sorted(FOLDER.glob('*.csv.gz')), FOLDER/'README.md', FOLDER/'index.csv', FOLDER/'controls.csv',
             HERE/'additional-datasets.csv', HERE.parent/'census-coverage.csv', HERE/'extent/import-audit.csv',
             HERE/'extent/map-coverage.csv', OUTPUT,
             *(soviet_tables.filename(year) for year in soviet_tables.SOURCES),
             MAP/'soviet-columns.csv', HERE/'geometry/soviet-regions.csv', HERE/'geometry/soviet-sources.csv',
             *(MAP/name for name in ('czechia.csv','bulgaria1956.csv','bulgaria1956-cities.csv',
                                     'turkey1927.csv','bessarabia1930.csv'))]
    checks = {}
    with zipfile.ZipFile(path,'w',compression=zipfile.ZIP_DEFLATED) as output:
        def add(name,content):
            assert name not in checks
            checks[name] = sha256(content).hexdigest()
            output.writestr(name,content)
        add('source-review.csv',comparison())
        for file in files:
            content = file.read_bytes()
            if file.suffix=='.gz':
                content = gzip.decompress(content)
            elif file.parent==FOLDER or file.name=='turkey.csv':
                content = content.replace(b'.csv.gz',b'.csv')
                if file.name=='README.md':
                    for key in ('map/returns.json.gz','whole_tables.py'):
                        content = content.replace(('../'+key).encode(),(REPO+key).encode())
                    for prefix in ('../geometry/','../extent/candidates/','../extent/','../map/','../'):
                        content = content.replace(('('+prefix).encode(),b'(')
                    content += b'\nThe file source-review.csv compares map observations before and after the atlas selection. An observation can refer to an alternative question or edition. Counts in map-coverage.csv refer to the displayed units after grouping.\n'
            add(file.name.removesuffix('.gz'),content)
        output.writestr('SHA256SUMS',''.join(f'{digest}  {name}\n' for name,digest in checks.items()))
    with zipfile.ZipFile(path) as output:
        assert not output.testzip()
        assert all(sha256(output.read(name)).hexdigest()==digest for name,digest in checks.items())
    print('Verified',len(checks),'source and reference files')


if __name__=='__main__':
    export(Path(sys.argv[1]))
