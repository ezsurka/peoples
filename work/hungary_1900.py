"""Import the 1900 mother-tongue columns on the GISta settlement crosswalk."""
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

FIELDS = ('hu', 'de', 'sk', 'ro', 'rt', 'hr', 'sr', 'ot')
# MSK new series 1, right-hand pages. These are independent printed county
# checks. Fejér and Hajdú exclude the separate municipal cities in the book.
COUNTIES = {
    # code: (page, population, Hungarian, German, Slovak, Romanian, Ruthenian, Croatian, Serbian, other)
    'M02': (99, 203935, 172211, 25034, 4123, 99, 8, 49, 839, 1572),
    'M06': (119, 345586, 310320, 20193, 291, 381, 8, 11641, 28, 2724),
    'M08': (133, 253182, 172967, 77293, 735, 1, 0, 369, 1011, 806),
    'M10': (159, 222024, 187160, 32522, 1758, 121, 2, 35, 4, 422),
    'M25': (191, 255345, 252840, 920, 1171, 43, 12, 27, 33, 299),
    'M26': (193, 350269, 348050, 1138, 616, 108, 10, 22, 14, 311),
    'M36': (279, 278731, 201619, 6191, 64467, 6069, 23, 21, 31, 310),
    'M38': (299, 148606, 148157, 171, 59, 86, 8, 3, 1, 121)
}


def read_rows(check_register=False):
    if check_register:
        with open('MO_NEP_1900.csv', encoding='utf-8') as f:
            raw = csv.reader(f)
            next(raw)
            register = [(code or key, label, n) for n, key, code, label, _ in raw if n and int(n)]
    by_place = defaultdict(list)
    by_row = {}
    seen = set()
    totals = defaultdict(Counter)
    with open('hungary-1900.csv', encoding='utf-8') as f:
        for row in csv.DictReader(f):
            key = row['atlas_id']
            seq = int(row['register_row'])
            ref = row['register_id'], row['register_name'], row['register_total']
            if check_register:
                assert seq >= 1 and register[seq-1] == ref, (seq, ref)
            pg, printed = int(row['pdf_page']), int(row['printed_page'])
            # Sheet 51 repeats sheet 50. Two later blocks are bound out of print order.
            assert printed == 2*(pg-28-(pg>=51)+(50 if 153 <= pg <= 203 else -51 if 204 <= pg <= 253 else 0))+1
            token = pg, row['locality']
            assert token not in seen and row['read'] in ('manual', 'scan'), token
            seen.add(token)
            values = {k:int(row[k]) for k in FIELDS}
            n = int(row['population'])
            assert min(values.values()) >= 0 and n == sum(values.values()) > 0
            info = by_row.setdefault(seq, [ref, key, 0, True])
            assert info[:2] == [ref, key]
            info[2] += n
            info[3] &= row['read'] == 'manual'
            by_place[key].append((seq, row['locality'], pg, printed, values))
            if key not in ('M0200001', 'M3800001'):
                totals[key[:3]].update(values)
    for code, (page, population, *counts) in COUNTIES.items():
        assert sum(totals[code].values()) == population
        assert [totals[code][k] for k in FIELDS] == counts, (page, totals[code])
    assert len(seen) == 3931 and len(by_row) == 3921 and len(by_place) == 3907
    differences = {}
    for seq, (ref, key, n, manual) in by_row.items():
        if n != int(ref[2]):
            assert manual
            differences[seq] = int(ref[2])
    assert len(differences) == 15
    for key, entries in by_place.items():
        counts = Counter()
        names = []
        notes = []
        for seq, name, pg, printed, values in entries:
            counts.update(values)
            names.append(name)
            if seq in differences:
                notes.append(f'The register gives {differences[seq]:,} for {name}. The census gives {sum(values.values()):,}.')
        n = sum(counts.values())
        if len(entries) > 1:
            notes.insert(0, 'Combined on the 1910 outline.')
        pages = sorted({entry[3] for entry in entries})
        values = [x for k, count in counts.most_common() if count for x in (k, count)]
        yield key, [1900, 'L', 'h00', n, values, min(entry[2] for entry in entries),
                    ' · '.join([' + '.join(names), *notes]), ', '.join(map(str, pages))]


if __name__ == '__main__':
    source = Path('built/census.json')
    places = json.loads(source.read_text())
    by_id = {p[6]:p for p in places}
    returns = dict(read_rows(check_register=True))
    for key, row in returns.items():
        rows = by_id[key][5]
        assert all(r[0] != 1900 or r[2] == 'h00' for r in rows), key
        rows[:] = [r for r in rows if r[2] != 'h00'] + [row]
        rows.sort(key=lambda r:(r[0], r[1] == 'L'))
    print('Hungary 1900', len(returns), 'places', sum(r[3] for r in returns.values()), 'people')
    source.write_text(json.dumps(places, ensure_ascii=False, separators=(',', ':')))
