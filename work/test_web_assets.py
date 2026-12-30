"""Compare every decoded web packet with the standalone edition. Run from work/."""
import base64
import gzip
import json
from pathlib import Path
import struct
import subprocess
import tempfile

from publish_assets import inventory, prepare


def offline():
    html = Path('../index.html').read_bytes()
    start = html.index(b'>', html.index(b'<script id="bundle"'))+1
    stream = gzip.decompress(base64.b64decode(html[start:html.index(b'</script>', start)]))
    length, estimates, modern = struct.unpack_from('<III', stream)
    data = json.loads(stream[12:12+length])
    offset = 12+length
    data['$estimates'] = stream[offset:offset+estimates]
    offset += estimates
    data['$modern'] = stream[offset:offset+modern]
    assert len(stream) == offset + modern, 'Unexpected data after the modern borders'
    return data


def check():
    root = Path('../public')
    manifest = inventory(root)
    with tempfile.TemporaryDirectory() as folder:
        prepare(root, Path(folder))
    original = offline()

    def inflated(files):
        return gzip.decompress(b''.join((root/'assets'/(k+'.bin')).read_bytes() for k in files))

    web = {}
    for key, files in manifest['fields'].items():
        value = inflated(files)
        if key == '$shared':
            web.update(json.loads(value))
        else:
            web[key] = value if key.startswith('$') else json.loads(value)
    assert web.keys() == original.keys()
    values = [iter(json.loads(inflated(files))) for dates, files in manifest['series']]
    observations = 0
    for place in web['census']:
        for row in place[5]:
            assert row[0] in manifest['series'][row[4]][0]
            row[4] = next(values[row[4]])
            observations += 1
    assert all(not list(it) for it in values)
    print(observations, 'dated distributions restored')

    # Use the actual browser decoder. Only one packet crosses the process
    # boundary at a time, keeping this independent of browser heap limits.
    decoder = Path('site/assets.js').read_text()
    program = decoder[decoder.index('function decodeRings'):decoder.index('function getPacket')] + """
      const raw=require('fs').readFileSync(0);
      const rows=decodeRings(raw.buffer.slice(raw.byteOffset, raw.byteOffset+raw.byteLength));
      process.stdout.write(JSON.stringify(rows));
    """
    packets = []
    for files in manifest['packets']:
        output = subprocess.check_output(['node', '-e', program], input=inflated(files))
        packets.append(json.loads(output))

    polygons = 0

    def replace(parts, delta=False):
        nonlocal polygons
        for i, (packet, index, *bounds) in enumerate(parts):
            rings = packets[packet][index]
            assert rings and len(bounds) == 4
            x, y = rings[0][::2], rings[0][1::2]
            assert bounds[0] <= min(x) and bounds[1] <= min(y)
            assert bounds[2] >= max(x) and bounds[3] >= max(y)
            if delta:
                for line in rings:
                    for j in range(len(line)-1, 1, -1):
                        line[j] -= line[j-2]
            parts[i] = rings
            packets[packet][index] = None
            polygons += 1

    for row in web['official']['tiles'].values():
        replace(row[-1], True)
    for entries in web['official']['vintages'].values():
        for row in entries:
            replace(row[-1], True)
    for units in web['localAreas'].values():
        for parts in units.values():
            replace(parts)
    for entries in web['refinements']['areas'].values():
        for row in entries:
            if row[4]:
                replace(row[4])
    for entries in web['refinements']['local'].values():
        for row in entries:
            replace(row[1])
    for row in web['swiss'].values():
        replace(row[3])
    assert not any(any(group) for group in packets)
    for name in original:
        assert original[name] == web[name], name
    print(polygons, 'polygons and all data fields agree with the standalone atlas')


if __name__ == '__main__':
    check()
