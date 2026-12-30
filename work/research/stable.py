"""One comparison registry for all published local census inventories.

A normal build checks input fingerprints with the standard library. Only a
change of geography or coverage needs the geometry compiler. Population
corrections always flow through from the original returns at run time.
"""
import csv
import gzip
import hashlib
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).parent
CACHE = ROOT / 'map' / 'stable.json.gz'
DECISIONS = ROOT / 'stable-areas.csv'
VERSION = 2


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()[:24]


def inventory(data):
    fixed, official, common = data['fixed'], data['official'], data['common']
    tiles = {**official['tiles'], **fixed['extra']}
    years, weights = defaultdict(set), defaultdict(int)
    for p in data['census']:
        links = official['links'].get(p[6])
        if not links:
            continue
        for t, _, source, pop, *_ in p[5]:
            if source not in links:
                continue
            uid = links[source][0]
            key = fixed['owners'].get(uid, uid)
            key = common['parents'].get(key, key)
            years[key].add(t)
            weights[key] = max(weights[key], pop)

    inputs, shapes = {}, {}
    for key in sorted(years.keys() & fixed['units'].keys() & tiles.keys()):
        row = tiles[key]
        # Existing curated unions and the native British and Irish vintages
        # already have an owner. They can identify a conflict but cannot be
        # silently absorbed into a newly discovered district.
        locked = key in common['areas'] or row[4] in ('GB', 'IE')
        delta = False
        rings = fixed['edits'].get(key)
        if not rings:
            rings = data['frontiers']['edits'].get(key)
            delta = bool(rings)
        if not rings:
            rings = row[-1]
        shapes[key] = delta, rings
        inputs[key] = [fingerprint([row[:7], delta, rings]), sorted(years[key]), row[4], locked]
    return inputs, shapes, tiles, weights


def write_review(path, groups, tiles, approved):
    """Update the review list, keeping every approved predecessor ID."""
    tmp = path.with_suffix('.tmp')
    with tmp.open('w', encoding='utf-8', newline='') as file:
        writer = csv.writer(file, lineterminator='\n')
        writer.writerow('district label territory status anchor name district_pct member_pct members'.split())
        for key, group in sorted(groups.items()):
            vote = approved.get(key)
            anchor = vote['anchor'] if vote else group.get('anchor', '')
            status = 'join' if vote else group['status']
            writer.writerow([key, tiles[key][0], '+'.join(group['countries']), status, anchor,
                             tiles[anchor][0] if anchor else '', *group.get('coverage', ['', '']),
                             ' '.join(group['members'])])
    tmp.replace(path)


def attach_stable(data, path=CACHE, decisions=DECISIONS):
    inputs, shapes, tiles, weights = inventory(data)
    cache = json.loads(gzip.decompress(path.read_bytes())) if path.exists() else {}
    if cache.get('version') != VERSION:
        cache = {}
    refresh_needed = cache.get('inputs') != inputs
    if refresh_needed:
        try:
            from research.geometry.stable import refresh
        except ModuleNotFoundError as e:
            raise RuntimeError('Changed census geography. Run build.py with NumPy and Shapely 2.1+ '
                               'and commit the refreshed registry.') from e
        groups, bounds = refresh(cache, inputs, shapes, tiles, weights)
        cache = dict(version=VERSION, inputs=inputs, groups=groups, bounds=bounds)
    groups = cache['groups']
    approved, seen = {}, set()
    if decisions.exists():
        with decisions.open(encoding='utf-8-sig') as file:
            for row in csv.DictReader(file):
                key = row['district']
                if key in seen:
                    raise ValueError(f'Duplicate district {key}')
                seen.add(key)
                if row['status'] == 'join':
                    approved[key] = row
    parents, areas = data['common']['parents'], data['common']['areas']
    matched = data['common']['districts'] = {}
    for district, row in approved.items():
        group = groups.get(district)
        if not group or group['status'] != 'candidate' or row['members'] != ' '.join(group['members']):
            raise ValueError(f'Review changed comparison {district} in {decisions}')
        anchor, members = row['anchor'], group['members']
        if anchor not in members or len(members) < 2:
            raise ValueError(f'Missing comparison seat for {district}')
        for k in [district, *members]:
            if k in areas or k in parents or k not in inputs or inputs[k][3]:
                raise ValueError(f'Conflicting comparison owner for {k}')
            if k != anchor:
                parents[k] = anchor
        areas[anchor] = [members, group['outline'], None]
        matched[anchor] = [district, *group['coverage']]
    pending = [k for k, g in groups.items() if g['status'] == 'candidate' and k not in approved]
    data['common']['unmatched'] = {k: g['status'] for k, g in groups.items() if k not in approved}
    if refresh_needed:
        # A conflicting update must fail before touching the reviewed files.
        write_review(decisions, groups, tiles, approved)
        tmp = path.with_suffix('.tmp')
        content = json.dumps(cache, separators=(',', ':'), sort_keys=True).encode()
        tmp.write_bytes(gzip.compress(content, mtime=0))
        tmp.replace(path)
    print('Stable census districts', len(matched), 'new proposals', pending)
    # The catalogue uses this same mapping for its historic area count.
    if matched:
        ids = defaultdict(set)
        for links in data['official']['links'].values():
            for source, (uid, *_) in links.items():
                if source in data['additions']:
                    key = data['fixed']['owners'].get(uid, uid)
                    ids[source].add(parents.get(key, key))
        for source, units in ids.items():
            data['additions'][source]['historic'] = len(units)
    return groups
