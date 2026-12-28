"""Checked settlement transcriptions from the Hungarian census volumes MSK 69 and 83."""
import csv
import json
from collections import Counter
from pathlib import Path

FIELDS = {
    1920: ('hu', 'de', 'sk', 'ro', 'rt', 'hr', 'sr', 'ot'),
    1930: ('hu', 'de', 'sk', 'ro', 'hr', 'sr', 'bss', 'ot'),
}
# Table, PDF page and printed page for cities with municipal rights.
CITIES = {1920: ('7a', 18, '29*'), 1930: ('11', 26, '23*')}
SOURCES = {1920: 'h20', 1930: 'h30'}
CHECKS = {
    ('M1403000', 1920): 'county subtotal',
    ('M1107024', 1920): 'district subtotal',
    ('M3607003', 1920): 'district subtotal',
    ('M0802003', 1930): 'district subtotal',
}


def verify_subtotals(records):
    """Reconcile every column, including faint or conflicting printed cells."""
    def control(year, units, expected):
        counts = Counter()
        for key in units:
            row = records[key, year]
            counts.update(dict(zip(row[4][::2], row[4][1::2])))
        assert [counts[k] for k in FIELDS[year]] == expected, (year, units, counts)

    # MSK 69 p. 75. County less the district, leaving the town alone.
    county = [40175,8483,6846,25,0,28,9,227]
    district = [22712,8206,6708,18,0,16,2,168]
    control(1920, ['M1403000'], [a-b for a,b in zip(county,district)])
    # The Novai district (pp. 65–67) also included Bördőce and Kerkaiklód.
    nova = ['M1105' + k for k in ('007','017')] + [f'M1107{i:03}' for i in range(1,50)]
    control(1920, nova, [27018,20,6,0,0,25,2,41])
    for year, district, size, expected in [
        (1920,'M2403',6,[25809,29,63,29,1,1,4,37]),
        (1920,'M3606',4,[34442,49,11385,20,0,0,10,85]),
        (1920,'M3607',4,[36406,57,68,32,1,0,2,22]),
        (1930,'M3607',4,[39890,59,84,27,1,2,0,20]),
    ]:
        control(year, [f'{district}{i:03}' for i in range(1,size+1)], expected)
    # MSK 83 pp. 111–113. The 1930 list places Madocsa after Kajdacs.
    control(1930, [f'M0802{i:03}' for i in range(1,15) if i!=10],
            [47544,6553,14,8,7,3,4,31])
    # The Sátoraljaújhely subtotal includes the rural fringe on p. 231.
    control(1930, ['M3513000'], [17216+838,161+6,137+2,1,0,1,1,68])


def interwar_rows():
    records = {}
    counts, population = Counter(), Counter()
    with open('hungary-interwar.csv', encoding='utf-8', newline='') as f:
        for x in csv.DictReader(f):
            year, key, page = int(x['year']), x['atlas_id'], int(x['pdf_page'])
            ref = x['printed_page']
            assert key.startswith('M') and (key, year) not in records
            table = x['table']
            if table == CITIES[year][0]:
                assert (table, page, ref) == CITIES[year]
            elif year == 1920:
                # The scan includes a duplicate spread on PDF page 36.
                assert table == '1' and 25 <= page <= 90 and page != 36
                assert int(ref) == 2*(page-24-(page >= 36))+1
            else:
                assert table == '2' and 67 <= page <= 146
                assert int(ref) == 2*(page-31)+1
            n = int(x['population'])
            values = {k:int(x[k]) for k in FIELDS[year]}
            assert not x['rt' if year == 1930 else 'bss']
            assert min(values.values()) >= 0 and n == sum(values.values()) > 0
            if x['read'] == 'scan':
                # Independent population checks. Table 1 of MSK 83 has both years.
                sex = bool(x['male'] and x['female'])
                census = bool(x['retrospective_pdf_page'])
                assert sex or census
                if sex:
                    assert int(x['male']) + int(x['female']) == n
                if census:
                    assert 32 <= int(x['retrospective_pdf_page']) <= 66
                    assert int(x['retrospective_total']) == n
                assert x['check'] == ('both' if sex and census else 'sex totals' if sex else 'retrospective')
            else:
                assert x['read'] == 'manual'
                if x['check']=='city subtotal':
                    # Page 161, Szentes. The Romanian cell is faint. The
                    # two-city subtotal minus Csongrád gives the whole row.
                    assert key=='M2404000' and year==1930 and page==111
                    csongrad=records['M2401002',1930]
                    other=dict(zip(csongrad[4][::2],csongrad[4][1::2]))
                    assert csongrad[3]+n==58907
                    assert [values[k]+other.get(k,0) for k in FIELDS[1930]]==[58683,76,36,6,4,3,0,99]
                elif (key,year) in CHECKS:
                    assert x['check'] == CHECKS[key,year]
                else:
                    assert x['check'] == ('population table' if table == CITIES[year][0] else 'printed total')
                if x['male'] and x['female']:
                    assert int(x['male'])+int(x['female'])==n
            parts = [v for k,c in Counter(values).most_common() if c for v in (k,c)]
            records[key, year] = [year, 'L', SOURCES[year], n, parts, page, x['settlement_1910'], ref, table]
            counts[year] += 1
            population[year] += n
    verify_subtotals(records)
    assert counts == {1920:2999, 1930:2965}
    assert population == {1920:6203664, 1930:6615242}
    return records


if __name__ == '__main__':
    source = Path('built/census.json')
    places = json.loads(source.read_text())
    by_id = {p[6]:p for p in places}
    rows = interwar_rows()
    for place in places:
        place[5][:] = [r for r in place[5] if r[2] not in SOURCES.values()]
    for (key, year), row in rows.items():
        dest = by_id[key][5]
        assert any(r[2] == 'h10' for r in dest), key
        assert all(r[0] != year for r in dest), (key, year)
        dest.append(row)
        dest.sort(key=lambda r:(r[0], r[1] == 'L'))
    print('Hungary 1920 and 1930', len(rows), 'records for', len({k for k,y in rows}), 'settlements')
    source.write_text(json.dumps(places, ensure_ascii=False, separators=(',', ':')))
