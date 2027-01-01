"""Reconcile imported records with the actual browser map. Run from work/."""
import argparse
import csv
from collections import Counter, defaultdict
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from .countries import WINDOWS
from .czechia import verify_districts
from .integrate import catalogue, series
from . import ukraine

HERE = Path(__file__).resolve().parent
WORK = HERE.parent
REPORTS = ('import-audit.csv', 'map-coverage.csv', 'table-coverage.csv')
STAMP = HERE / 'map-audit.json'
PUBLIC = HERE / 'extent'
SELECTION = 'extent/dataset-audit.csv'
VIEWS = ('pie', 'area', 'historic')
FILTERS = ('auto', 'lang', 'eth', 'district', 'table')


def inputs():
    # The host builds without a browser. Bind the measured output to the
    # actual imports and the code that chooses, loads and groups records.
    patterns = [
        'map_extent.py', 'survey_seams.py', 'tile_frontiers.py', 'pack_refinements.py', 'extent/*', 'built/*.json', 'regional-groups.json', 'boundary-fit.csv', 'census-coverage.csv',
        'build.py', 'study_pages.py', 'collections_atlas.py', 'web_assets.py', 'research/map/*', 'research/additional-datasets.csv',
        'research/whole_tables.py', 'research/check_rosters.py', 'research/rosters/*.csv*',
        'research/austria-a1.csv', 'research/countries/*.csv', 'research/map_audit.js',
        'research/map_audit.py', 'research/austria.py', 'research/bulgaria.py', 'research/thrace.py', 'research/turkey.py', 'research/bessarabia.py', 'research/czechia.py', 'research/commune_returns.py',
        'research/soviet.py', 'research/soviet_tables.py', 'research/geometry/soviet-regions.csv',
        'research/extent/candidates/ussr*.csv.gz', 'research/integrate.py', 'research/stable.py', 'research/ukraine.py',
    ]
    patterns.extend('research/countries/' + name + '.py' for name in
                    ('__init__', 'rates', 'estimates', 'surveys', 'national', 'publish'))
    patterns.extend('site/' + name + '.js' for name in (
        'atlas', 'map', 'railways', 'motion', 'modern', 'tables', 'regions', 'names', 'fixed', 'refinements', 'linked', 'tiling',
        'territory', 'areas', 'comparisons', 'frontiers', 'gaps', 'communes', 'coverage', 'assets', 'start', 'updates', 'data'))
    digest = sha256()
    for path in sorted({p for pattern in patterns for p in WORK.glob(pattern) if p.is_file()}):
        digest.update(path.relative_to(WORK).as_posix().encode())
        digest.update(sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def verify():
    expected = json.loads(STAMP.read_text()) if STAMP.exists() else {}
    if expected.get('inputs') != inputs() or any(
            not (HERE / name).exists() or expected.get(name) != sha256((HERE / name).read_bytes()).hexdigest()
            for name in (SELECTION,*REPORTS, *('extent/'+n for n in REPORTS))):
        raise ValueError('Stale map coverage. Run python3 -m research.map_audit --refresh '
                         'from work/ and review the coverage changes before building.')


def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def map_index(scoped=True):
    """The small coverage index loads before census geometry."""
    folder = PUBLIC if scoped else HERE
    local, editions = defaultdict(list), defaultdict(list)
    for row in read_csv(folder / 'map-coverage.csv'):
        counts = [int(row[k]) for k in VIEWS]
        if any(counts):
            local[row['code']].append([int(row['width']), int(row['start']), *counts])
    for row in read_csv(folder / 'table-coverage.csv'):
        editions[row['code']].append([int(row['year']), row['series'], row['table'], row['question'],
                                      *(int(row[k]) for k in VIEWS)])
    return dict(local=local, editions=editions)


def measure(url):
    from playwright.sync_api import sync_playwright
    from atlas_browser import atlas_page, wait_for_map

    with sync_playwright() as pw:
        page = atlas_page(pw, url, viewport={'width': 1340, 'height': 902}, reduced_motion='reduce')
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.set_default_timeout(180000)
        # A normal visit now fetches just a subset of this inventory.
        page.goto(url + '#austria-1971-areas')
        wait_for_map(page, "ready && $('loading').hidden && !drawId && !dirty && !motion")
        page.evaluate('''async()=>{
            if(!assetIndex)return;
            await Promise.all([allSeries(),...assetIndex.packets.map((_,i)=>getPacket(i))]);
            Object.assign(db,await readSections('regional'));
            await initRegions();
            recentLayouts.clear();recentCoverage.clear();coverageKey='';
        }''')
        audit = page.evaluate_handle((HERE / 'map_audit.js').read_text())
        for width, measure in [(1, 'auto'), (10, 'auto'), (20, 'auto'), (1, 'lang'), (1, 'eth')]:
            print('Mapping', measure, width, flush=True)
            audit.evaluate('(a,args)=>a.period(...args)', [width, measure])
        audit.evaluate('a=>a.districts()')
        audit.evaluate('a=>Object.keys(db.additions).forEach(id=>a.isolated(id))')
        result = audit.evaluate('a=>a.report()')
        result['links'] = audit.evaluate('a=>a.routes()')
        result['index'] = page.evaluate('db.dataIndex')
        result['metadata'] = page.evaluate('db.additions')
        page.context.close()
        if errors:
            raise ValueError(errors)
        return result


def source_rows(result, scoped=False):
    fields = [m+'_'+v for m in FILTERS for v in VIEWS]
    yield ['year', 'series', 'unit', 'observations', 'reachable', 'access', *fields, 'caption', 'source_url']
    observed = result['sources'].copy()
    for row in read_csv(WORK / 'census-coverage.csv'):
        key = row['series']+'|'+row['year']
        if scoped and key not in observed:
            continue
        stats = observed.pop(key)
        if stats['observations'] != int(row['observations']) or (not scoped and any(
                stats.get('auto_'+v, 0) != int(row[v]) for v in VIEWS)):
            raise ValueError(f'Contributor counts differ from census-coverage.csv for {key}: {stats}')
        # Slovenia's older 1991 ethnic subset is superseded by the complete
        # municipal table. Its 167 language records must remain selectable.
        excluded = 166 if key == 'tksi|1991' else 0
        if not stats['reachable'] or stats['observations']-stats['reachable'] != excluded:
            raise ValueError(f'Unexpected inaccessible returns for {key}: {stats}')
        access = next(m for m in FILTERS if any(stats.get(m+'_'+v) for v in VIEWS))
        yield [row['year'], row['series'], row['unit'], stats['observations'], stats['reachable'],
               access, *(stats.get(k, 0) for k in fields), row['caption'], row['source_url']]
    if observed:
        raise ValueError('Uncatalogued imports: '+str(list(observed)))


def table_rows(result, scoped=False):
    yield ['code', 'year', 'series', 'table', 'question', *VIEWS, 'map']
    expected = {series(row): row for row in catalogue()}
    expected[ukraine.SERIES] = ukraine.CONTROL
    for table in sorted(result['tables'], key=lambda t: (t['year'], t['id'])):
        key, views = table['id'], table['views']
        row = expected.pop(key)
        meta = result['metadata'][key]
        rows,control = int(row['rows']),int(row['control'])
        if (meta['rows'],meta['population']) != (rows,control):
            raise ValueError(f'Changed source controls for {key}')
        for field, view in zip(('rows', 'tiles', 'historic'), views, strict=True):
            if (view['rows'] != rows or view['population'] != control
                    or view['units'] != meta[field] or table['year'] != int(row['year'])):
                raise ValueError(f'Unbalanced {field} in {key}: {view}')
        for code in sorted(set().union(*(v['countries'] for v in views))):
            yield [code, table['year'], key, row['place'], row['question'],
                   *(v['countries'].get(code, 0) for v in views), f'#table-{key}-{code}']
    if scoped and set(result['metadata']) != {t['id'] for t in result['tables']}:
        raise ValueError('Missing scoped census table')
    if not scoped and expected:
        raise ValueError('Missing balanced tables: '+str(list(expected)))


def coverage_rows(result, scoped=False):
    yield ['code', 'territory', 'start', 'width', 'end_exclusive', *VIEWS,
           'regional_links', 'reviewed_nationwide_links', 'separate_tables']
    names = result['index']['names']
    periods = {(width, t, code): counts for width, t, code, *counts in result['local']}
    links, reviewed, tables = Counter(), Counter(), Counter()
    for width in (1, 10, 20):
        if width > 1:
            for t in range(WINDOWS[0], WINDOWS[-1]+1, width):
                for code in names:
                    periods.setdefault((width, t, code), [0, 0, 0])
        for _, code, t, qualifies in result['links']:
            key = width, t-t % width, code
            periods.setdefault(key, [0, 0, 0])
            links[key] += 1
            reviewed[key] += qualifies
        for table in result['tables']:
            t = table['year']
            for code in table['views'][0]['countries']:
                key = width, t-t % width, code
                periods.setdefault(key, [0, 0, 0])
                tables[key] += 1
    for key in sorted(periods):
        width, t, code = key
        if code not in names and code not in ('Galicia', 'Cisleithania'):
            raise ValueError('Invalid territory '+code)
        yield [code, names.get(code, code), t, width, t+width, *periods[key], links[key], reviewed[key], tables[key]]


def check_selection(result, path):
    rows = read_csv(path)
    if any(int(r['selected']) not in (0,int(r['imported'])) for r in rows):
        raise ValueError('Partial dataset in selection report')
    expected = {r['series']+'|'+r['year']:int(r['selected']) for r in rows
                if r['layer'] in ('local','commune') and int(r['selected'])}
    actual = {k:v['observations'] for k,v in result['sources'].items()}
    if expected != actual:
        raise ValueError(f'Browser roster differs from selected editions: {set(expected.items())^set(actual.items())}')
    regional = sum(int(r['selected']) for r in rows if r['layer'].startswith('country'))
    if len(result['links']) != regional:
        raise ValueError(f'Expected {regional} regional links')


def reports(result, scoped=False):
    verify_districts(result['districtRows'], scoped)
    for name, rows in zip(REPORTS, (source_rows, coverage_rows, table_rows), strict=True):
        stream = io.StringIO()
        csv.writer(stream, lineterminator='\n').writerows(rows(result,scoped))
        yield name, stream.getvalue().encode('utf-8-sig')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--refresh', action='store_true', help='Build and measure a fresh standalone atlas')
    action.add_argument('--check', metavar='URL_OR_HTML', help='Verify an existing build without updating files')
    args = parser.parse_args()
    if args.refresh:
        from survey_seams import refresh
        refresh()
    digest = inputs()
    if args.refresh:
        files = {}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'atlas.html'
            # The research inventory retains every imported source. The public
            # index counts only the rows actually present on the smaller map.
            for flag, prefix in [('--audit-input',''),('--scope-input','extent/')]:
                subprocess.run([sys.executable, 'build.py', str(path), flag], check=True, cwd=WORK)
                result = measure(path.as_uri())
                if prefix:
                    check_selection(result,path.with_suffix('.csv'))
                    files[SELECTION] = path.with_suffix('.csv').read_bytes()
                files.update({prefix+name: data for name,data in reports(result,bool(prefix))})
                print(flag, len(result['sources']), 'source-years', len(result['tables']), 'tables')
    else:
        verify()
        url = args.check if args.check.startswith('http') else Path(args.check).resolve().as_uri()
        result = measure(url)
        check_selection(result,HERE / SELECTION)
        files = dict(reports(result,True))
    if digest != inputs():
        raise ValueError('Imports changed during measurement')
    if args.refresh:
        PUBLIC.mkdir(exist_ok=True)
        for name, body in files.items():
            (HERE / name).write_bytes(body)
        stamp = {name: sha256(body).hexdigest() for name, body in files.items()}
        STAMP.write_text(json.dumps(dict(inputs=digest, **stamp), indent=2)+'\n')
    else:
        for key, values in map_index().items():
            if result['index'].get(key) != values:
                raise ValueError('Browser coverage index differs from '+key)
        for name, body in files.items():
            if body != (PUBLIC / name).read_bytes():
                raise ValueError('Browser output differs from '+name)
    print(len(result['sources']), 'source-years,', len(result['tables']), 'tables,',
          len(result['links']), 'regional links verified')


if __name__ == '__main__':
    main()
