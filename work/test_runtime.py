"""Synthetic tasks test the runtime ledger without opening any real sessions."""
from datetime import datetime
import json
from pathlib import Path
import sqlite3
import tempfile
from unittest.mock import patch

import atlas_runtime as runtime


def task(key, start, duration, *, effort='max', model='gpt-6.3-astra', end='task_complete'):
    stamp = datetime.fromisoformat(start)
    start_ms = round(stamp.timestamp() * 1000)
    events = [
        ('event_msg', dict(type='task_started')),
        ('turn_context', dict(effort=effort, model=model)),
        ('event_msg', dict(type='item_completed', completed_at_ms=start_ms+10000)),
    ]
    if end:
        events.append(('event_msg', dict(type=end, duration_ms=duration)))
    return ''.join(json.dumps(dict(timestamp=start, type=kind, payload=dict(turn_id=key, **attrs))) + '\n'
                   for kind, attrs in events)


def test_runtime():
    with tempfile.TemporaryDirectory() as temp:
        home = Path(temp)
        project = home / 'Peoples of Europe'
        data = home / 'timing.jsonl'
        snapshot = home / 'runtime.json'
        start = '2026-12-27T23:59:30+01:00'
        # Cross local midnight. Count a second parallel task separately.
        first = task('first', start, 60000)
        data.write_text(first + first + task('parallel', start, 15000, end='turn_aborted')
                        + task('lower', start, 900000, effort='high')
                        + task('different', start, 900000, model='other')
                        + task('open', '2026-12-30T10:00:00+01:00', None, end=None)
                        + '{"unfinished":')
        db = sqlite3.connect(home / 'state_5.sqlite')
        db.execute('create table threads (cwd,thread_source,rollout_path)')
        db.executemany('insert into threads values (?,?,?)', [
            (str(project / 'outputs' / 'peoples'), 'user', str(data)),
            (str(project) + ' copy', 'user', 'wrong project'),
            (str(project), 'guardian_review', 'wrong model'),
        ])
        db.commit()
        db.close()
        with patch.object(runtime, 'RUNTIME', snapshot), patch.dict('os.environ', CODEX_HOME=temp):
            assert runtime.refresh(project)
            original = snapshot.read_text()
            assert json.loads(original) == dict(through='2026-12-30T09:00:10Z',
                daily_ms={'2026-12-27': 45000, '2026-12-28': 30000, '2026-12-30': 10000})
            assert runtime.refresh(project) and snapshot.read_text() == original
            assert not runtime.refresh(home) and snapshot.read_text() == original
            data.write_text(first)
            try:
                runtime.refresh(project)
            except ValueError:
                assert snapshot.read_text() == original
            else:
                raise AssertionError('Incomplete history replaced the published total')


if __name__ == '__main__':
    test_runtime()
    print('Task identity, project, model, date and partial-history checks passed')
