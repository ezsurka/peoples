"""Compare every decoded web packet with the standalone edition. Run from work/."""
import base64
import gzip
import json
from pathlib import Path
import struct
import subprocess
import tempfile

from publish_assets import inventory, prepare
from map_extent import inside


def offline():
    html = Path('../index.html').read_bytes()
    start = html.index(b'>', html.index(b'<script id="bundle"'))+1
    stream = gzip.decompress(base64.b64decode(html[start:html.index(b'</script>', start)]))
    length, estimates, modern = struct.unpack_from('<III', stream)
    data = json.loads(stream[12:12+length])
    offset = 12+length
    assert not estimates and 'heg' not in data
    offset += estimates
    data['$modern'] = stream[offset:offset+modern]
    assert len(stream) == offset + modern, 'Unexpected data after the modern borders'
    return data


def check_extent(data):
    # Check both sides of the limit in Italy, Poland, Ukraine and Türkiye.
    for x, y in [(11.12,46.07), (19.94,50.06), (24.03,49.84), (26.55,41.68),
                 (28.835,47.02), (29.64,46.84), (14.51,46.056), (25.13,35.34)]:
        assert inside(x, y), (x, y)
    for x, y in [(12.48,41.9), (21.01,52.23), (30.52,50.45), (29.1,40.97),
                 (8.54,47.38), (33.38,35.17)]:
        assert not inside(x, y), (x, y)
    places = {p[6] for p in data['census']}
    assert {'MD618426', 'M3700001', 'RO686636', 'IT3181913'} <= places
    assert {'UA703448', 'PL7531926', 'UA698740'} <= places
    assert 'PGB21_E02000883' not in places
    # Unreported historic outlines can still use an earlier local grid
    # outside the opening view. The shape must resolve without its census.
    shapes = (places | set(data['official']['tiles']) | set(data['fixed']['extra']) |
              set(data['spatial']['anchors']) | set(data['frontiers']['divided']) |
              {'RO56_'+k for k in data['communes']})
    for key in data['fixed']['units']:
        for entry in data['refinements']['areas'].get(key, []):
            if not entry[4]:
                assert entry[3][0] in shapes, (key, entry[3])
    assert 'UEE11_0251' in shapes and 'wEE2011N' not in data['ext']
    assert set(data['mapMenu']) <= places
    assert 'MD618426' in data['mapMenu'] and 'moldova' in data['mapAreas']
    assert all(inside(p[1], p[2]) for p in data['cities'])
    assert {'MD','MD-MAS','PL','UA','TR','RU'} <= data['countryReturns'].keys()
    assert {'PL-GAL','UA-GAL','UA-BUK'} <= set(data['countryReturns'])
    assert not {'CH','GB'}.intersection(data['countryReturns'])
    assert {'UA','PL','IT','TR'} <= data['countrySurveys'].keys()
    assert len(places) == data['dataIndex']['places']
    assert sum(len(p[5]) for p in data['census']) == data['dataIndex']['records']
    print(len(places), 'places in selected geography,', len(data['dataIndex']['years']), 'dates')


def check():
    root = Path('../public')
    manifest = inventory(root)
    with tempfile.TemporaryDirectory() as folder:
        prepare(root, Path(folder))
    original = offline()
    check_extent(original)

    def inflated(files):
        payload = b''.join((root/'assets'/(k+'.bin')).read_bytes() for k in files)
        script = "process.stdout.write(require('node:zlib').brotliDecompressSync(require('node:fs').readFileSync(0)))"
        return subprocess.check_output(['node', '-e', script], input=payload)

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

    def replace(parts, delta=False, scale=1):
        nonlocal polygons
        for i, (packet, index, *bounds) in enumerate(parts):
            rings = packets[packet][index]
            assert rings and len(bounds) == 4
            x, y = ([v/scale for v in rings[0][i::2]] for i in (0,1))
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
    for parts in web['fixed']['edits'].values():
        replace(parts)
    for parts in web['frontiers']['edits'].values():
        replace(parts, True, 10)
    for row in web['swiss'].values():
        replace(row[3])
    assert not any(any(group) for group in packets)
    for name in original:
        assert original[name] == web[name], name
    print(polygons, 'polygons and all data fields agree with the standalone atlas')


if __name__ == '__main__':
    check()
