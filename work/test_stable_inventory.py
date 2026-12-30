"""Integration test for incremental reconciliation. Requires NumPy and Shapely."""
import csv
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from research.stable import attach_stable


def sample(moved=False, matching_year=False, frontier=False, extra=False):
    data = dict(fixed=dict(units={}, owners={}, extra={}, edits={}),
                official=dict(tiles={}, links={}), census=[], frontiers=dict(edits={}),
                common=dict(areas={}, parents={}), additions={})
    for prefix, start in [('a', 0), ('b', 10)]:
        def add(key, x, width, year, country='PL'):
            uid = prefix+key
            x0, x1 = (x+start)*10000, (x+start+width)*10000
            ring = [x0, 0, x1, 0, x1, 10000, x0, 10000, x0, 0]
            data['official']['tiles'][uid] = [uid, x+start+.5, -.5, year, country, uid, uid, [[ring]]]
            data['official']['links'][uid] = {'s': [uid, 'code']}
            data['fixed']['units'][uid] = [uid]
            data['census'].append([uid, '', '', 0, 0, [[year, 'L', 's', 100, ['pl', 100]]], uid])
        add('parent', 0, 2, 1897, 'RU')
        add('west', 0, 1, 1897 if prefix=='a' and matching_year else 2021)
        add('east', 3 if moved and prefix=='a' else 1, 1, 2021, 'UA' if prefix=='a' and frontier else 'PL')
        if extra and prefix=='b':
            add('far', 3, 1, 2020)
    return data


with TemporaryDirectory() as tmp:
    path, review = Path(tmp)/'test.gz', Path(tmp)/'review.csv'
    def run(data):
        return attach_stable(data, path, review)
    initial = sample()
    candidates = run(initial)
    assert len(candidates)==2 and not initial['common']['parents']
    assert all(g['status']=='candidate' for g in candidates.values())
    assert run(sample(frontier=True))['aparent']['status']=='border'
    assert 'aparent' not in run(sample(matching_year=True))
    assert run(sample()) == candidates
    with review.open() as file:
        rows = list(csv.DictReader(file))
    rows[0]['status'] = 'join'
    with review.open('w') as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    approved = sample()
    with patch('research.geometry.stable.refresh', side_effect=AssertionError('unexpected geometry rebuild')):
        run(approved)
    assert approved['common']['parents']=={'aparent':'awest', 'aeast':'awest'}
    previous = json.loads(gzip.decompress(path.read_bytes()))
    assert run(sample(extra=True))['aparent']==previous['groups']['aparent']
    before = path.read_bytes(), review.read_bytes()
    try:
        run(sample(moved=True))
    except ValueError as exc:
        assert 'Review changed comparison aparent' in str(exc)
    else:
        raise AssertionError('Changed owner was silently accepted')
    assert before==(path.read_bytes(), review.read_bytes())
    print('Proposals, approvals, frontier ambiguity, dated conflicts and cache invalidation passed')
