"""Check the local extracts after running collect.py with --check."""
from pathlib import Path
import csv
import sys
from collections import Counter


def read(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


root = Path(sys.argv[1])
index = read(root / 'additional-datasets.csv')
mapped = read(Path(__file__).resolve().parents[1] / 'census-coverage.csv')
assert len(index) == len({row['url'] for row in index}) == 59
assert not {s['url'].split('#')[0] for s in index} & {s['source_url'].split('#')[0] for s in mapped}
assert Counter(s['check'] for s in index) == {
    'Balanced': 44, 'Selected groups': 4, 'Excluded population': 2, 'Check totals': 5, 'Unpublished cells': 4,
}
assert sum(int(s['rows']) for s in index) == 25216
assert sum(int(s['rows']) for s in index if s['region'] in ('Eastern Europe', 'Balkans')) == 9127


def rows(filename):
    return read(root / 'data' / (filename + '.csv'))


for s in index:
    selected = rows(s['file'])
    assert len(selected) == int(s['rows']) == len({e['source_row'] for e in selected})
    assert sum(int(e['population']) for e in selected) == int(s['population'])
    assert all(e['place'] and e['source'] == s['file'] for e in selected)
    if s['check'] == 'Balanced':
        assert s['population'] == s['control']
        assert all(e['population_minus_known'] == e['missing_cells'] == '0' for e in selected)
    if s['atlas_matches']:
        links = [e['atlas_tile'] for e in selected if e['atlas_tile']]
        assert len(links) == len(set(links)) == int(s['atlas_matches'])
        if s['file'] == 'montenegro-lang2023sl.htm':
            assert {e['alternate'] for e in selected if not e['atlas_tile']} == {'Zeta', 'Tuzi', 'Podgorica'}
        else:
            assert len(links) == len(selected)
    if s['register_matches']:
        hits = [e['register_row'] for e in selected if e['register_row']]
        assert len(hits) == len(set(hits)) == 554
        assert s['population'] == '102845117'

# The geography repeats across questions. Even when totals agree, never sum them.
for filenames in [
    ('ussr-ethnic1926-ukraine.htm', 'ussr-lang1926-ukraine.htm'),
    ('ussr-ethnic1926-belarus.htm', 'ussr-lang1926-belarus.htm'),
    ('belarus-ethnic2019.htm', 'belarus-lang2019mt.htm', 'belarus-lang2019sl.htm'),
]:
    units = [[(e['parent'], e['place'], e['part'], e['population']) for e in rows(f)] for f in filenames]
    assert all(other == units[0] for other in units[1:])
assert {r['code'] for r in rows('ni01.xlsx')} == {r['code'] for r in rows('ni12.xlsx')}
assert sum(e['place'] == 'Grad Zagreb' for e in rows('hr.xlsx')) == 1
assert sum(e['place'] == 'София (столица)' for e in rows('bulgaria-lang2011.htm')) == 1
assert sum(e['place'] == 'NOVIGRAD' for e in rows('yugoslavia-ethnic1961.htm')) == 2
controls = read(root / 'controls.csv')
assert len(controls) == sum(1 + int(s['groups']) for s in index)
assert {c['category']: c['sum_minus_published'] for c in controls
        if c['source'] == 'yugoslavia-lang-1953.htm' and c['sum_minus_published'] != '0'} == {
    'Srpsko-hrvatski': '2', 'Nemački': '-2',
}
print('Verified', len(index), 'sources and', len(controls), 'controls, including cross-question comparisons')
print('Dates outside current coverage', sorted({s['year'] for s in index} - {s['year'] for s in mapped}))
