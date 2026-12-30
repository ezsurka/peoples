"""Build the online inventory. The standalone atlas keeps its embedded data."""
from collections import defaultdict
import gzip
import hashlib
import json
import os
from itertools import accumulate
import re
import struct
from pathlib import Path
import subprocess

from place_names import norm


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode()


def languages(root, translations):
    dest = root/'assets/languages'
    dest.mkdir(parents=True, exist_ok=True)
    names = {}
    for language, messages in translations.items():
        data = gzip.compress(encode(messages), compresslevel=7, mtime=0)
        digest = hashlib.sha256(data).hexdigest()
        (dest/(digest+'.bin')).write_bytes(data)
        names[language] = digest
    return names


def decoder(root):
    # The decoder stays on the application origin even when a data mirror is used.
    dest = root/'assets'
    source = Path('vendor/brotli')
    module = (source/'brotli_dec_wasm.js').read_bytes()
    wasm = gzip.compress((source/'brotli_dec_wasm_bg.wasm').read_bytes(), mtime=0)
    files = []
    for blob, ext in [(module,'.js'), (wasm,'.bin')]:
        name = hashlib.sha256(blob).hexdigest()+ext
        (dest/name).write_bytes(blob)
        files.append('/assets/'+name)
    (root/'brotli-LICENSE.txt').write_bytes((source/'LICENSE-MIT.txt').read_bytes())
    return files


def compress(data):
    # Both the static host and the browser-equivalence tests already use Node.
    program = """const z=require('node:zlib');
        const b=z.brotliCompressSync(require('node:fs').readFileSync(0),
            {params:{[z.constants.BROTLI_PARAM_QUALITY]:9}});
        process.stdout.write(b)"""
    return subprocess.run(['node','-e',program],input=data,stdout=subprocess.PIPE,check=True).stdout


class Assets:
    def __init__(self, root):
        self.directory = root / 'assets'
        self.directory.mkdir(exist_ok=True, parents=True)
        self.files = {}

    def add(self, data):
        # Split within one compressed section. Changing one census can never
        # shift the offsets or change the names of unrelated map files.
        stream = compress(data)
        blocks = []
        size = 2 * 1024 * 1024
        for offset in range(0, len(stream), size):
            block = stream[offset:offset+size]
            digest = hashlib.sha256(block).hexdigest()
            if digest not in self.files:
                (self.directory / (digest + '.bin')).write_bytes(block)
                self.files[digest] = len(block)
            blocks.append(digest)
        return blocks


def manifest(root, html, data, modern):
    files = Assets(root)
    origin = os.environ.get('ATLAS_ASSET_ORIGIN', '').rstrip('/')
    if origin and not re.fullmatch(r'https://[a-zA-Z0-9.-]+', origin):
        raise ValueError('ATLAS_ASSET_ORIGIN must be an HTTPS origin without a path')
    packets, details = geography(data, files)
    series = breakdowns(data, files)
    fields = {}
    small = {}
    for key, value in data.items():
        raw = encode(value)
        if len(raw) >= 100000 or key in ('ext', 'extraLabels', 'countryReturns', 'countrySurveys', 'countryRates', 'countryPartitions', 'regions', 'regionGroups', 'regionShapes', 'mapAreas', 'mapMenu'):
            fields[key] = files.add(raw)
        else:
            small[key] = value
    fields['$shared'] = files.add(encode(small))
    fields['$modern'] = files.add(modern)
    towns = files.add(encode(context_names(data)))
    inventory = dict(decoder=decoder(root),fields=fields, packets=packets, details=details, series=series,
                     towns=towns, sizes=files.files, origin=origin)
    print('Web assets', len(files.files), sum(files.files.values()), 'bytes', len(packets), 'polygon groups')
    return html.replace('/*DATA*/', encode(inventory).decode().replace('<', '\\u003c')).replace(
        'id="bundle"', 'id="bundle" data-sections')


def context_names(data):
    """Keep translated background labels available without the settlement atlas.

    Send just the possible matches. The browser applies the ordinary gazetteer
    identity, distance and language rules in both editions.
    """
    names = {norm(city[0]) for city in data['cities']}
    places = data['placeNames']['places']
    official = data['official']
    candidates = {}
    for p in data['census']:
        code = p[6]
        if code not in places or not places[code][4] or norm(p[0]) not in names:
            continue
        owner = data['fixed']['owners'].get(code, code)
        union = data['partition']['unions'].get(owner, {})
        units = [union.get('anchor', owner)]
        units.extend(link[0] for link in official['links'].get(code, {}).values())
        country = next((official['tiles'][key][4] for key in units if key in official['tiles']), None)
        if union.get('swiss') or any(row[2].startswith('wCH') for row in p[5]):
            country = 'CH'
        candidates[code] = [p[0], p[3], p[4], country]
    return dict(candidates=candidates, places={k: v for k, v in places.items() if k in candidates})


def breakdowns(data, files):
    """Keep the chronology searchable. Fetch complete histories together.

    All dates of an active place are needed for the chart and the stable
    ordering of groups in its pie. Nearby places with similar censuses share
    a file. The date index comes from actual observations, including gaps.
    """
    groups = defaultdict(list)
    dates = defaultdict(set)
    for place in data['census']:
        records = place[5]
        if not records:
            continue
        key = (records[0][0]//20, records[-1][0]//20, int(place[3]//10))
        groups[key].append(place)
    # Combine the small inventories to limit the number of HTTP requests.
    buckets = defaultdict(list)
    for key, places in groups.items():
        number = len(places)
        group = key if number >= 1000 else (key[0],) if number >= 100 else ()
        buckets[group].extend(places)
    index = []
    raw = [[] for _ in buckets]
    ids = {}
    for number, group in enumerate(buckets.values()):
        for place in group:
            ids[place[6]] = number
    for place in data['census']:
        for record in place[5]:
            number = ids[place[6]]
            dates[number].add(record[0])
            raw[number].append(record[4])
            record[4] = number
    for number, values in enumerate(raw):
        index.append([sorted(dates[number]), files.add(encode(values))])
    return index


def pack_rings(rows):
    """Same signed base-128 deltas as modern.bin, with explicit ring lengths.

    Clipped coordinates can be fractional. Store those rings directly as
    doubles so intersections remain identical to the standalone edition.
    """
    out = bytearray()

    def put(value):
        n = (value << 1) ^ (value >> 31)
        while n >= 128:
            out.append((n & 127) | 128)
            n >>= 7
        out.append(n)

    for _, rings, delta in rows:
        put(len(rings))
        for line in rings:
            if not all(type(v) is int for v in line):
                if delta:
                    line = line.copy()
                    for j in range(2, len(line)):
                        line[j] += line[j-2]
                put(-len(line))
                out.extend(struct.pack(f'<{len(line)}d', *line))
            else:
                put(len(line))
                for j, v in enumerate(line):
                    put(v if delta or j < 2 else v-line[j-2])
    return out


def geography(data, files):
    # Keep labels, editions and the spatial index available for all dates.
    # Area calculations always have access to the complete, original rings.
    groups = defaultdict(list)
    edges = {}
    precision = data['modernInfo']['precision']
    for a, b, c, d, *moves in data['surveyLines']:
        x = list(accumulate(moves[::2], initial=a*precision/10000))
        y = list(accumulate(moves[1::2], initial=b*precision/10000))
        edges[a*2000000+b, c*2000000+d] = [v*10000/precision for v in (min(x), min(y), max(x), max(y))]

    def packet(parts, layer, delta=False, scale=1):
        for i, rings in enumerate(parts):
            line = rings[0]
            x = line[::2]
            y = line[1::2]
            if delta:
                x, y = list(accumulate(x)), list(accumulate(y))
            # Frontier edits use tenths of the usual coordinate unit.
            # Keep their original deltas in the packet and scale only its bounds.
            bounds = [v/scale for v in (min(x), min(y), max(x), max(y))] if scale!=1 else [min(x),min(y),max(x),max(y)]
            # Use the same intermediate survey vertices as surveyRing().
            # A bend may be visible even when both its endpoints are off screen.
            previous = None
            for a, b in (zip(x,y) if scale==1 else ()):
                point = a*2000000+b if int(a) == a and int(b) == b else None
                if previous is not None and point is not None:
                    edge = edges.get((previous, point) if previous < point else (point, previous))
                    if edge:
                        bounds = [min(bounds[0], edge[0]), min(bounds[1], edge[1]),
                                  max(bounds[2], edge[2]), max(bounds[3], edge[3])]
                previous = point
            # Neighbouring cells on one survey tend to be needed together.
            key = (layer, (bounds[0]+bounds[2])//50000, (bounds[1]+bounds[3])//50000)
            parts[i] = [None, None, *bounds]
            groups[key].append((parts[i], rings, delta))

    for unit, row in data['official']['tiles'].items():
        packet(row[-1], ('official', row[3]), True)
        for date, code, parts in data['official'].get('vintages', {}).get(unit, []):
            packet(parts, ('official', date), True)
    for layer, units in data['localAreas'].items():
        for parts in units.values():
            packet(parts, layer)
    for entries in data['refinements']['areas'].values():
        for dates, source, vintage, cells, parts, *_ in entries:
            if parts:
                packet(parts, ('detailed', vintage))
    for entries in data['refinements']['local'].values():
        for dates, parts, *_ in entries:
            packet(parts, 'adjusted')
    for parts in data['fixed']['edits'].values():
        packet(parts,'reference')
    for parts in data['frontiers']['edits'].values():
        packet(parts,'frontier',True,10)
    for row in data['swiss'].values():
        packet(row[3], 'swiss')
    buckets = defaultdict(list)
    for key, group in groups.items():
        # Avoid a separate request per tiny survey fragment.
        layer = key[0]
        kind = layer[0] if isinstance(layer, tuple) else layer
        if sum(len(ring) for _, rings, _ in group for ring in rings) < 34000:
            key = (kind,)
        buckets[key].extend(group)
    packets, details = [], []
    for (layer, *_), group in buckets.items():
        if (layer[0] if isinstance(layer, tuple) else layer) == 'detailed':
            details.append(len(packets))
        for index, (ref, _, _) in enumerate(group):
            ref[:2] = len(packets), index
        packets.append(files.add(pack_rings(group)))
    return packets, details
