"""Refresh the atlas's daily Astra task totals from local timing metadata.

Only the release editor runs this collector. Builds consume the checked-in
aggregate, without access to the editor's session database or transcripts.
"""
import argparse
from collections import Counter
from datetime import datetime, time, timedelta, timezone
import json
import os
from pathlib import Path
import sqlite3

from updates import RUNTIME, STAMP, ZONE

MODEL = ('gpt-6.3-astra', 'max')
# The initial atlas and the continuation workspace before the Dec 28 move.
FORMER = ('2026-12-27/le', '2026-12-28/goal-let-s-continue-working-on')


def session_files(home, root):
    """Select user threads only, including archived atlas workspaces."""
    state = home / 'state_5.sqlite'
    if not state.is_file():
        return []
    previous = [str(Path.home() / 'Documents' / 'Codex' / name) for name in FORMER]
    db = sqlite3.connect(state.resolve().as_uri() + '?mode=ro', uri=True)
    try:
        rows = db.execute("""SELECT rollout_path FROM threads
            WHERE thread_source='user' AND (cwd IN (?,?,?) OR instr(cwd,?)=1)""",
                          (str(root), *previous, str(root) + os.sep))
        return [Path(path) for path, in rows]
    finally:
        db.close()


def intervals(files):
    """A recorded duration supersedes the last observed progress of a task."""
    starts, ends, progress, models = {}, {}, Counter(), {}
    for path in files:
        with path.open('rb') as stream:
            for line in stream:
                # The last line can still be in the process of being written.
                if not line.endswith(b'\n'):
                    continue
                header = line[:160]
                if b'"turn_context"' not in header and b'"event_msg"' not in header:
                    continue
                event = json.loads(line)
                payload = event['payload']
                key = payload.get('turn_id')
                if not key:
                    continue
                if event['type'] == 'turn_context':
                    models[key] = payload.get('model'), payload.get('effort')
                elif event['type'] == 'event_msg':
                    kind = payload['type']
                    if kind == 'task_started':
                        starts[key] = round(datetime.fromisoformat(event['timestamp'].replace('Z', '+00:00')).timestamp() * 1000)
                    elif kind in ('task_complete', 'turn_aborted') and payload.get('duration_ms') is not None:
                        ends[key] = payload['duration_ms']
                    elif kind == 'item_completed':
                        progress[key] = max(progress[key], payload.get('completed_at_ms') or 0)
    for key, start in starts.items():
        if models.get(key) != MODEL:
            continue
        end = start + ends[key] if key in ends else progress[key]
        if end > start:
            yield start, end


def aggregate(spans):
    """Count independent parallel tasks separately. Use the digest's local days."""
    days = Counter()
    latest = 0
    for start, end in spans:
        latest = max(latest, end)
        while start < end:
            day = datetime.fromtimestamp(start / 1000, ZONE).date()
            midnight = datetime.combine(day + timedelta(days=1), time.min, tzinfo=ZONE)
            stop = min(end, int(midnight.timestamp()) * 1000)
            days[day.isoformat()] += stop - start
            start = stop
    if latest:
        return {'through': datetime.fromtimestamp(latest / 1000, timezone.utc).strftime(STAMP),
                'daily_ms': dict(sorted(days.items()))}


def refresh(root=None):
    if root is None:
        root = Path(__file__).resolve().parents[3]
    root = root.resolve()
    if root.name != 'Peoples of Europe':
        return False
    home = Path(os.environ.get('CODEX_HOME', Path.home() / '.codex'))
    files = session_files(home, root)
    if not files or any(not p.is_file() for p in files):
        return False
    result = aggregate(intervals(files))
    if not result:
        return False
    if RUNTIME.exists():
        previous = json.loads(RUNTIME.read_text())
        if any(result['daily_ms'].get(day, 0) < ms for day, ms in previous['daily_ms'].items()):
            raise ValueError('Incomplete timing history. Keeping the last published runtime.')
        if result == previous:
            return True
    RUNTIME.write_text(json.dumps(result, indent=2) + '\n')
    print(f"Recorded Astra 6.3 Max task time through {result['through']} is {sum(result['daily_ms'].values()) / 3600000:.1f}h")
    return True


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project-root', type=Path, help='Original atlas workspace for an isolated release checkout')
    if not refresh(parser.parse_args().project_root):
        parser.error('No complete local atlas timing history found. Retaining the published snapshot.')
