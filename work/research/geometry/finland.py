"""The earlier province rosters and the post-war register geography.

Pass the RIstat district GeoPackage and the archived sorvi source zip.
"""
from collections import defaultdict
import json
import re
import sys
import unicodedata
import zipfile
import numpy as np
from boundaries import ROOT, geo, mercator, project, decode, records, save, tile, coverage
from empire import districts

PROVINCES = {'Uusimaa':'Uudenmaan lääni', 'Abo-Björneborg':'Turun ja Porin lääni',
             'Häme':'Hämeen lääni','Vyborg':'Viipurin lääni','Mikkeli':'Mikkelin lääni',
             'Kuopio':'Kuopion lääni','Vaasa':'Vaasan lääni','Oulu':'Oulun lääni',
             'Ahvenanmaa':'Ahvenanmaan maakunta','Lappi':'Lapin lääni'}
ALAND = '035 043 060 062 065 076 170 295 318 417 438 478 736 766 771 941'.split()


def province(value):
    name = value.replace('W','V').replace('Hämeenlinnan','Hämeen').replace('-Porin',' ja Porin')
    code, = [k for k,v in PROVINCES.items() if v == name]
    return code


def earlier(source, archive, existing):
    # The 1897 data omits Åland. Its published parent changes in this
    # series in 1920. Petsamo first appears in the 1930 table.
    grouped = defaultdict(list)
    for i,_,_,parent,g in districts(source):
        co = parent.split()[0]
        if co in PROVINCES:
            grouped['Lappi' if i in (1,2) else co].append(mercator(g))
    grouped['Ahvenanmaa'] = [decode(existing['UFI21_'+code][-1]) for code in ALAND]
    assert grouped.keys() == PROVINCES.keys()
    with zipfile.ZipFile(archive) as z:
        ttl = z.read(next(n for n in z.namelist() if n.endswith('polygons-1927.ttl'))).decode()
        ring, = re.findall(r'onto/sapo/Petsamo[^>]*>\s+sapo:hasPolygon "([^"]+)"',ttl)
        petsamo = geo.Polygon(np.array([list(map(float,x.split(','))) for x in ring.split()]))
        grouped['Petsamo'] = [mercator(petsamo.buffer(0))]
    shapes = coverage({co:geo.union_all(g, grid_size=.0001) for co,g in grouped.items()},.002)
    parts = {k:[k] for k in PROVINCES}
    parts['Lappi'].append('Petsamo')
    parts['Turku1880'] = ['Abo-Björneborg','Ahvenanmaa']
    parts['Oulu1880'] = ['Oulu','Lappi']
    parts['Oulu1930'] = ['Oulu','Lappi','Petsamo']
    tiles = {}
    for co,ids in parts.items():
        name = PROVINCES[{'Turku1880':'Abo-Björneborg','Oulu1880':'Oulu','Oulu1930':'Oulu'}.get(co,co)]
        g = geo.union_all([shapes[k] for k in ids], grid_size=.0001)
        tiles['DFI_'+co] = tile(name, 1897, 'FI', name.split()[0], g)
    return tiles


def normalize(s):
    name = s.split(' —')[0].split(' (')[0].replace('maalaiskunta','mlk')
    return re.sub('[^a-z]', '', unicodedata.normalize('NFKD',name.lower()))


def successor(p, names, index, units):
    name = normalize(p[0])
    # Successors of former or homonymous municipalities. In particular
    # the Aspö return is from the Gulf of Finland, not inland Haapasaari.
    if name == 'koski':
        return 'UFI21_284' if p[3]<24 else 'UFI21_098'
    changes = {'keminmlk':'241','haapasaari':'285','naantalinmlk':'529'}
    if name in changes:
        return 'UFI21_'+changes[name]
    if name in names:
        return names[name]
    pt = geo.Point(project(*p[3:5]))
    i = index.nearest(pt)
    assert index.geometries[i].distance(pt) < .3, p
    return units[i]


def build(source, archive):
    existing = {k:v for k,v in json.loads((ROOT.parents[1]/'built/new_tables.json').read_text())['tiles'].items()
                if k.startswith('UFI21_')}
    tiles = earlier(source, archive, existing)
    names = {normalize(v[0]):k for k,v in existing.items()}
    units = list(existing)
    index = geo.STRtree([decode(v[-1]) for v in existing.values()])
    links, notes = {}, {}
    for key,rows in records().items():
        if not key.startswith('xFI'):
            continue
        year = int(key[3:7])
        links[key] = {}
        for _,p,_,row,*_ in rows:
            if year >= 1950:
                uid = successor(p,names,index,units)
            else:
                district = province(p[2])
                if district == 'Abo-Björneborg' and year < 1920:
                    district = 'Turku1880'
                if district == 'Oulu' and year < 1940:
                    district = 'Oulu1930' if year == 1930 else 'Oulu1880'
                uid = 'DFI_'+district
            links[key][row] = uid
        if year >= 1950:
            assert set(links[key].values()) == existing.keys()
            notes[key] = 'Whole municipal returns use the register comparison grid. Names, municipal successors and seat locations approximate later boundaries.'
        else:
            notes[key] = ('Municipalities are combined by the province printed in the census. Approximate province boundaries use the 1897 districts, with Åland, Petsamo and Lapland following the census roster.')
    save('finland', tiles, links, {}, {'DFI':'RIstat, GISCO and FinnONTO · provinces'}, notes, existing)


if __name__ == '__main__':
    build(*sys.argv[1:])
