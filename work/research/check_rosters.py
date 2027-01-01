"""Compare the map observations with whole source returns, before geographic selection."""
from collections import Counter, defaultdict
import csv
import gzip

from .whole_tables import FILES, FOLDER

CZECH = {
    'CZ2001':'cz mo si sk pl de ua vi rm ot',
    'CZ2011':'cz mo si sk ua pl vi de ru hu rm du na',
    'CZ2021':'cz mo sk ua vi pl ru si de mn bg hu rm by cn ro sr md gr hr jw al rt du na',
    '+CZ2021L':'cz mo si sk ua ru vi pl en de hu cn rm combo na',
}


def verify_observations(places):
    displayed = defaultdict(list)
    for p in places:
        for r in p[5]:
            if r[2] in FILES:
                displayed[r[2]].append(r)
    with (FOLDER/'index.csv').open(encoding='utf-8-sig') as file:
        expected = {r['series']:int(r['mapped_before_extent']) for r in csv.DictReader(file)}
    assert {k:len(rows) for k,rows in displayed.items()}==expected
    for code, observations in displayed.items():
        with gzip.open(FOLDER/(code+'.csv.gz'),'rt',encoding='utf-8-sig') as source:
            rows = list(csv.DictReader(source))
        if code in CZECH:
            # The original ethnicity map predates source-line references.
            # Match the entire published vector, keeping repeated signatures.
            columns = CZECH[code].split()
            raw = Counter(tuple(int(row[k]) if row[k].isdecimal() else 0
                                for k in ['population',*(f'c{i+1:02}' for i in range(len(columns)))])
                          for row in rows if row['level']=='local')
            for r in observations:
                values = dict(zip(r[4][::2],r[4][1::2]))
                key = (r[3],*(values.get(k,0) for k in columns))
                assert raw[key]>0,(code,key)
                raw[key]-=1
            continue
        addresses = {int(row['source_line']):row for row in rows if row.get('position','1')=='1'}
        for r in observations:
            record = addresses.pop(r[5])
            assert int(record['population'])==r[3],(code,r[5])
            if code=='wUA01':
                assert not record['check']
                values = dict(zip(r[4][::2],r[4][1::2]))
                for k,raw in [('ua','Ukrainian'),('ru','Russian'),('ot','Other')]:
                    assert values.get(k,0)==int(record[raw])
            elif code=='wPL02':
                assert record['level']=='local' and record['c01'].isdecimal()
                assert int(record['c01'])==dict(zip(r[4][::2],r[4][1::2])).get('pl',0)
            else:
                assert record['level']=='local' or (code=='wPLwarszawskie' and record['place']=='m. st. Warszawa')
    print('Checked',sum(expected.values()),'mapped observations against',len(expected),'source files')
