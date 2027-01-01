"""Check the local extracts after running collect.py with --check."""
from pathlib import Path
import csv
import hashlib
import sys
from collections import Counter
from integrate import series


def read(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


root = Path(sys.argv[1])
index = read(root / 'additional-datasets.csv')
mapped = read(Path(__file__).resolve().parents[1] / 'census-coverage.csv')
assert len(index) == len({row['url'] for row in index}) == 59
added = {s['series']: s for s in mapped if s['series'].startswith('x')}
balanced = {series(s): s for s in index if s['check'] == 'Balanced'}
assert added.keys() == balanced.keys()
for code, row in balanced.items():
    published = added[code]
    assert (published['year'], published['observations'], published['source_url']) == (
        row['year'], row['rows'], row['url'])
old = {s['source_url'].split('#')[0] for s in mapped if s['series'] not in added}
assert not {s['url'].split('#')[0] for s in index} & old
assert Counter(s['check'] for s in index) == {
    'Balanced': 44, 'Selected groups': 4, 'Excluded population': 2, 'Check totals': 5, 'Unpublished cells': 4,
}
assert sum(int(s['rows']) for s in index) == 25391
assert sum(int(s['rows']) for s in index if s['region'] in ('Eastern Europe', 'Balkans')) == 9302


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
        assert len(hits) == len(set(hits)) == 711
        assert s['population'] == '125640021'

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

# Compare the full set of county populations with the independently
# tabulated provincial checks. Equal grand totals alone can hide a swap.
here = Path(__file__).parent
provinces = read(here / '1897-provinces.csv')
review = read(here / '1897-register-review.csv')
empire = rows('empire1897-lang-counties-cities.htm')
# The independent Demoscope check covers two of the five sections.
counties = [r for r in empire if int(r['source_row'])<2095]
assert len(empire)==764 and len(counties)==589
assert sum(int(r['population']) for r in counties)==102845117
assert all(r['sum_minus_published']=='0' for r in controls if r['source']==empire[0]['source'])
assert {e['parent'] for e in counties} == {p['province'] for p in provinces}
assert len(provinces) == len({p['url'] for p in provinces}) == 60
for p in provinces:
    units = [e for e in counties if e['parent'] == p['province']]
    counts = sorted(int(e['population']) for e in units)
    assert len(set(counts)) == len(units) == int(p['units']) == int(p['matched_populations'])
    assert hashlib.sha256(','.join(map(str, counts)).encode('ascii')).hexdigest() == p['unit_counts_sha256']
    assert sum(counts) == int(p['population'])
    assert p['units_minus_control'] == p['male_plus_female_minus_total'] == '0'
    assert sum(bool(e['register_row']) for e in units) == int(p['register_matches'])
assert {(r['source_row'], r['province'], r['county']) for r in review} == {
    (e['source_row'], e['parent'], e['place']) for e in counties if not e['register_row']}
assert Counter(r['review'] for r in review) == {
    'Name variant': 22, 'Different population': 7, 'Reassigned totals': 6,
}
assert not {r['candidate_register_row'] for r in review} & {e['register_row'] for e in counties}
assert all(r['control_minus_census'] == '0' for r in review)
for province in {r['province'] for r in review if r['review'] == 'Reassigned totals'}:
    cycle = [r for r in review if r['province'] == province and r['review'] == 'Reassigned totals']
    assert len(cycle) == 3 and sum(int(r['register_minus_census']) for r in cycle) == 0
print('Verified all 60 provinces and all 35 unmatched register entries')
