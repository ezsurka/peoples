"""Reproduce the candidate inventory and write local, source-specific extracts."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys
import unicodedata
from collections import defaultdict
from urllib.request import urlopen

from read_tables import read_table, total

HERE = Path(__file__).resolve().parent
REGISTER = {
    'file': 'adm2.csv',
    'url': 'https://raw.githubusercontent.com/hadjek/ru_emp_adm/master/adm2.csv',
    'sha256': 'd31102737323552aa787cf25325e104bb75820dfd0426c2324193de2a1375c68',
}
COMPARISONS = {
    'hr.xlsx': '+HR2021N',
    'croatia-lang2001.htm': '+HR2001N',
    'bulgaria-lang2021.htm': '+BG2021N',
    'bulgaria-lang2011.htm': 'wBG2011N',
    'montenegro-lang2023sl.htm': 'wME2023L',
}


def get_file(cache, source, download):
    path = cache / source['file']
    if path.parent != cache or not source['url'].startswith('https://'):
        raise ValueError(source['file'])
    if download and not path.exists():
        with urlopen(source['url'], timeout=90) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != source['sha256']:
            raise ValueError(f'New edition of {path.name}. Review it before changing the checksum.')
        path.write_bytes(data)
    if hashlib.sha256(path.read_bytes()).hexdigest() != source['sha256']:
        raise ValueError(f'Checksum failed for {path.name}')
    return path


def normalize(name):
    name = name.casefold().replace('đ', 'dj').replace('ё', 'е').removeprefix('grad ')
    return ''.join(c for c in unicodedata.normalize('NFKD', name) if c.isalnum())


def comparisons(register):
    # Compare against the same undelta-encoded links as the map build.
    work = HERE.parent
    sys.path.insert(0, str(work))
    from collections_atlas import supplements
    atlas = {p.stem: json.loads(p.read_bytes()) for p in (work / 'built').glob('*.json')
             if p.stem not in ('land', 'roCodes', 'chapters', 'borders')}
    supplements(atlas)
    candidates = defaultdict(list)
    for point in atlas['census']:
        for obs in point[5]:
            series = obs[2]
            if series not in COMPARISONS.values():
                continue
            uid = atlas['official']['links'][point[6]][series][0]
            label = atlas['official']['tiles'][uid][0]
            aliases = {normalize(s) for s in (point[0], label, obs[6].split(' · ')[0]) if s}
            candidates[series, obs[3]].append((aliases, uid, point[6]))
    # adm2_id repeats within a province. Keep the published row number.
    counties = defaultdict(list)
    with register.open(encoding='utf-8-sig') as file:
        for i, row in enumerate(csv.DictReader(file), 2):
            name = normalize(row['adm2'] + ' ' + row['adm2_type'])
            counties[name, row['pop_1897_tot']].append((normalize(row['adm1']), i))
    return candidates, counties


def match_entries(source, entries, candidates, counties):
    series = COMPARISONS.get(source['file'])
    seen = set()
    for e in entries:
        uid = point = register_row = ''
        if series:
            names = {normalize(s) for s in (e.place, e.alternate) if s}
            if series == 'wBG2011N' and e.place == 'София (столица)':
                names.add(normalize('Столична'))
            hits = [(u, p) for aliases, u, p in candidates[series, e.values[0]] if names & aliases]
            if len(hits) == 1:
                uid, point = hits[0]
        if source['selection'] == 'empire':
            hits = [i for province, i in counties[normalize(e.place), str(e.values[0])]
                    if province and normalize(e.parent).startswith(province)]
            if len(hits) == 1:
                register_row = hits[0]
        key = uid or register_row
        if key:
            if key in seen:
                raise ValueError(f"Duplicate match in {source['file']} at {e.row}")
            seen.add(key)
        yield uid, point, register_row


def write_csv(path, rows):
    with path.open('w', encoding='utf-8-sig', newline='') as file:
        csv.writer(file, lineterminator='\n').writerows(rows)


def describe(source, table, matches, out, controls):
    filename = source['file']
    entries = table.entries
    base = table.control[0]
    sums = total([e.values for e in entries])
    headings = ['population', *table.headings]
    if len(headings) != len(sums) or len(sums) != len(table.control) or len(set(headings)) != len(headings):
        raise ValueError(f'Unexpected columns in {filename}')
    missing = unbalanced = incomplete = 0
    rows = [['source', 'source_row', 'parent', 'place', 'alternate', 'code', 'part',
             'atlas_series', 'atlas_tile', 'atlas_place', 'register_row', 'missing_cells',
             'population_minus_known', *headings]]
    for e, links in zip(entries, matches, strict=True):
        population = e.values[0]
        blanks = e.values.count(None)
        difference = population - sum(n for n in e.values[1:] if n is not None)
        missing += blanks
        incomplete += int(blanks != 0)
        unbalanced += int(blanks == 0 and difference != 0)
        rows.append([filename, e.row, e.parent, e.place, e.alternate, e.code, e.part,
                     COMPARISONS.get(filename, ''), *links, blanks, difference, *e.values])
    write_csv(out / 'data' / (filename + '.csv'), rows)
    unequal = unknown = 0
    for i, (heading, reported, observed) in enumerate(zip(headings, table.control, sums)):
        delta = None if reported is None or observed is None else observed - reported
        controls.append([filename, i, heading, reported, observed, delta])
        if i:
            unknown += int(delta is None)
            unequal += int(delta is not None and delta != 0)
    if source['selection'] == 'soviet':
        result = 'Selected groups'
    elif source['selection'] in ('estonia', 'latvia'):
        result = 'Excluded population'
    elif missing or unknown:
        result = 'Unpublished cells'
    elif unequal or unbalanced or sums[0] != base:
        result = 'Check totals'
    else:
        result = 'Balanced'
    return dict(rows=len(entries), population=sums[0], control=base, difference=sums[0] - base,
                check=result, groups=len(table.headings), missing_cells=missing,
                rows_with_blanks=incomplete, unequal_complete_rows=unbalanced,
                unequal_columns=unequal, unavailable_columns=unknown, omitted_rows=table.omitted,
                atlas_series=COMPARISONS.get(filename, ''),
                atlas_matches=sum(bool(m[0]) for m in matches) if filename in COMPARISONS else '',
                register_matches=sum(bool(m[2]) for m in matches) if source['selection'] == 'empire' else '',
                locator=table.locator)


def collect(cache, out, download=False):
    if not __debug__:
        raise RuntimeError('Run without -O so workbook and hierarchy checks are enabled')
    cache.mkdir(parents=True, exist_ok=True)
    (out / 'data').mkdir(parents=True, exist_ok=True)
    with (HERE / 'additional-datasets.csv').open(encoding='utf-8-sig') as file:
        reader = csv.DictReader(file)
        # Input fields end at sha256. Recompute all checks from the raw editions.
        keys = reader.fieldnames[:reader.fieldnames.index('sha256') + 1]
        sources = [{k: row[k] for k in keys} for row in reader]
    assert len({s['file'] for s in sources}) == len({s['sha256'] for s in sources}) == len(sources)
    lookups = comparisons(get_file(cache, REGISTER, download))
    controls = [['source', 'ordinal', 'category', 'published', 'sum_if_complete', 'sum_minus_published']]
    results = []
    for source in sources:
        path = get_file(cache, source, download)
        table = read_table(path, source['selection'])
        matches = list(match_entries(source, table.entries, *lookups))
        stats = describe(source, table, matches, out, controls)
        results.append({**source, **stats})
    write_csv(out / 'controls.csv', controls)
    write_csv(out / 'additional-datasets.csv', [list(results[0]), *(r.values() for r in results)])
    print(f"{len(results)} tables, {sum(r['rows'] for r in results):,} place and question records")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', required=True, type=Path, help='Directory of pinned source editions')
    parser.add_argument('--out', required=True, type=Path, help='Separate local output directory')
    parser.add_argument('--download', action='store_true', help='Fetch missing editions after reviewing terms')
    parser.add_argument('--check', action='store_true', help='Check results against the committed index')
    args = parser.parse_args()
    collect(args.cache, args.out, args.download)
    if args.check:
        name = 'additional-datasets.csv'
        if (args.out / name).read_bytes() != (HERE / name).read_bytes():
            raise SystemExit('Inventory changed. Inspect the sources and matches before publishing.')
