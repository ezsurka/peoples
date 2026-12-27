"""Transcribed city tables from Magyar statisztikai évkönyv 1942, pp. 18–19 and 22–23."""
from collections import Counter
import csv
import json
from pathlib import Path


# Population and category totals on the municipal-city subtotal line of each table.
SUBTOTAL = {
    'L': [2537287,2334807,61363,15111,20680,6726,3795,39845,34530,369,1855,6870,11336],
    'N': [2537287,2368830,37018,9194,19714,5085,2892,33473,33323,292,2364,14039,11063],
}
PAGES = {'L':(18,'18–19'), 'N':(20,'22–23')}


def city_rows():
    records = {}
    totals = {m:Counter() for m in SUBTOTAL}
    with open('hungary-cities-1941.csv', encoding='utf-8', newline='') as f:
        for x in csv.DictReader(f):
            m, uid = x['measure'], x['atlas_id']
            assert (uid,m) not in records
            page,ref = PAGES[m]
            skip = 'jw' if m == 'L' else 'yh'
            assert not x[skip]
            fields = ('hu de sk ro rt hr bss sr sl rm '+('yh' if m == 'L' else 'jw')+' ot').split()
            values = {k:int(x[k]) for k in fields}
            n = int(x['population'])
            assert min(values.values()) >= 0 and n == sum(values.values()) > 0
            totals[m].update(population=n,**values)
            parts = [v for k,c in Counter(values).most_common() if c for v in (k,c)]
            records[uid,m] = [1941, m, 'h41', n, parts, page, x['name_1941'], ref]
    assert len(records) == 42
    for m,t in totals.items():
        assert list(t.values()) == SUBTOTAL[m], (m,t)
    for k,m in records:
        assert records[k,'N'][3] == records[k,'L'][3]
    return records


def additions(places):
    rows = {}
    for (uid,m),row in city_rows().items():
        existing = [r for r in places[uid][5] if r[0:2] == [1941,m] and r[2] != 'h41']
        if existing:
            assert len(existing) == 1 and existing[0][3] == row[3], uid
            continue
        assert any(r[2] == 'h10' for r in places[uid][5]), uid
        rows[uid,m] = row
    assert len(rows) == 23 and len({k for k,m in rows}) == 12
    return rows


if __name__ == '__main__':
    source = Path('built/census.json')
    places = json.loads(source.read_text())
    by_id = {p[6]:p for p in places}
    rows = additions(by_id)
    for (uid,m),row in rows.items():
        dest = by_id[uid][5]
        dest[:] = [r for r in dest if r[:2] != [1941,m]]
        dest.append(row)
        dest.sort(key=lambda r:(r[0],r[1]=='L'))
    print('Hungary 1941', len(rows), 'additional city returns and 19 population cross-checks')
    source.write_text(json.dumps(places,ensure_ascii=False,separators=(',',':')))
