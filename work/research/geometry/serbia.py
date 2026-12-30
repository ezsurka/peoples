"""Reconstruct the reporting geography of the Serbian kingdom before the Balkan wars.

The 1902 plate in the Čačak museum's Zbornik 38, printed page 182, supplies
the internal borders. The Serbian statistical office's 1953 volume G19534002,
p. 16, explicitly assigns these 81 srez to both 1905 and 1910. The earlier
1900 table predates the 1902 separation of Čačak from Rudnik.
"""
import json
from pathlib import Path
import sys
import numpy as np
from scipy.interpolate import RBFInterpolator
import shapely as geo
from boundaries import ROOT, decode, largest, modern_land, parts, project, records, save, tile

# Map pixel column, row and corresponding longitude, latitude. The controls
# include towns, river bends and frontier turns. This is a generalized map.
CONTROLS = np.array([
[66,137,19.225,44.53],[125,18,19.47,44.977],[80,41,19.323,44.92],[151,59,19.694,44.775],[197,87,19.95,44.63],[44,155,19.104,44.369],
[135,263,19.625,44.05],[67,265,19.238,44.016],[183,298,19.842,43.855],[213,297,20.035,43.847],[225,325,20.096,43.754],
[253,362,20.23,43.58],[195,193,19.89,44.27],[219,197,20.07,44.22],[212,137,20.07,44.46],[329,319,20.69,43.72],
[270,274,20.35,43.89],[290,246,20.46,44.02],[273,59,20.455,44.812],[345,83,20.792,44.658],[412,86,21.18,44.62],
[366,84,20.93,44.66],[310,176,20.68,44.25],[374,246,20.92,44.01],[466,56,21.52,44.76],[557,80,22.03,44.6],
[578,119,22.15,44.47],[638,48,22.472,44.714],[692,90,22.765,44.541],[662,168,22.53,44.22],[620,252,22.27,43.90],
[566,278,21.95,43.83],[456,347,21.33,43.58],[396,348,21,43.62],[465,274,21.41,43.86],[447,251,21.37,43.93],
[521,354,21.71,43.54],[620,351,22.25,43.57],[566,410,21.89,43.32],[646,435,22.32,43.22],[695,431,22.59,43.15],
[763,427,22.94,43.2],[587,492,21.95,43.0],[620,500,22.13,42.96],[510,437,21.59,43.23],[465,462,21.27,43.14],
[587,609,21.9,42.55],[630,566,22.17,42.66],[614,636,21.965,42.404],[540,563,21.4,42.745],[356,447,20.822,43.266]])

# Separate city lines are combined with the surrounding reporting area.
# The eight Belgrade returns together are the separate city administration.
CITIES = {20:21, 28:34, 36:39, 42:46, 50:54, 57:61, 65:69, 73:76, 78:83, 86:91,
          96:99, 101:104, 106:109, 113:116, 118:123, 126:131}


def pixel(s):
    if s[0].isalpha():
        v = int(s[1:])
        return dict(W=(-100,v), E=(910,v), N=(v,-100), S=(v,760))[s[0]]
    return int(s[:3]), int(s[3:])


def reporting_land(country):
    # Vojvodina has its own returns in both surveys. Respect its recorded
    # settlement and commune polygons inside modern Serbia. Small isolated
    # gaps in that grid do not belong to the continuous southern districts.
    built = ROOT.parents[1] / 'built'
    cells = [[r] for _,r in json.loads((built/'detail.json').read_text())]
    cells.extend(r for k,r in json.loads((built/'prov.json').read_text()) if k.startswith('H'))
    geo.prepare(country)
    north = [g for g in map(decode, cells) if country.intersects(g)]
    return largest(geo.difference(country, geo.union_all(north), grid_size=.0001))


def subdivisions(country):
    labels = {int(i):geo.Point(pixel(v)) for i,v in (
        line.split() for line in (ROOT/'serbia-labels.txt').read_text().splitlines())}
    edges = [geo.LineString([pixel(v) for v in line.split()]) for line in
             (ROOT/'serbia-edges.txt').read_text().splitlines() if not line.startswith('#')]
    edges.append(geo.box(-100,-100,910,760).boundary)
    faces, *unclosed = geo.polygonize_full(geo.get_parts(geo.union_all(edges)))
    assert not any(len(item.geoms) for item in unclosed)
    assert len(labels) == len(faces.geoms) == 81
    transform = RBFInterpolator(CONTROLS[:,:2], project(*CONTROLS[:,2:].T), smoothing=105)
    shapes = {}
    detached = []
    for face in faces.geoms:
        i, = [k for k,p in labels.items() if face.contains(p)]
        ring = geo.transform(geo.segmentize(face, 10), transform).buffer(0)
        pieces = sorted(parts(geo.intersection(ring, country, grid_size=.0001)), key=lambda g:-g.area)
        shapes[i] = pieces[0]
        detached.extend(pieces[1:])
    # Cut the generalized map at the atlas frontier. A trace can re-enter
    # at a river bend. Retain the adjoining bank instead of creating islands.
    for p in detached:
        i = max(sorted(shapes), key=lambda k:p.intersection(shapes[k]).length)
        assert shapes[i].intersection(p).length > 0
        shapes[i] = shapes[i].union(p)
    # The city symbol on the plate only supports a joint Belgrade outline.
    # Include the Topčider return south of the old town, on the same bank.
    city = geo.Polygon(transform(np.array([[264,53],[279,46],[282,59],[282,65],
                       [275,67],[272,68],[267,66],[268,61],[264,58]])))
    shapes[5] = geo.intersection(shapes[14], city, grid_size=.0001)
    shapes[14] = geo.difference(shapes[14], city, grid_size=.0001)
    assert country.symmetric_difference(geo.union_all(list(shapes.values()))).area < .00015
    return shapes


def build(path):
    data = records()
    country = modern_land(path, 'RS')
    fine = subdivisions(reporting_land(country))
    earlier = {p[0]:int(row) for _,p,_,row,*_ in data['xRS1900N']}
    earlier['Чачански'] = earlier['Руднички']
    parent = {}
    links = {'xRS1900N':{}, 'xRS1910L':{}}
    tiles = {}
    owners = {}
    def district(i):
        return f'DRS00_{i}'
    for _,p,_,row,*_ in data['xRS1910L']:
        i = int(row)
        k = 5 if i <= 12 else CITIES.get(i,i)
        j = earlier[p[2]]
        assert parent.setdefault(k,j) == j
        uid = district(j) if k == 5 else f'DRS10_{k}'
        links['xRS1910L'][row] = uid
        if k != 5:
            owners[uid] = district(j)
            if k == i:
                tiles[uid] = tile(p[1], 1902, 'RS', 'srez '+p[1], fine[k])
    assert len(parent) == 82
    for _,p,_,row,*_ in data['xRS1900N']:
        i = int(row)
        unit = district(i)
        outline = geo.union_all([g for k,g in fine.items() if parent[k] == i])
        tiles[unit] = tile(p[1], 1900, 'RS', p[1], outline)
        links['xRS1900N'][row] = unit
    note = ' The drawing extends to modern borders outside the separate Vojvodina grid. Totals cover only the places enumerated at the time.'
    save('serbia', tiles, links, owners, {'DRS':'Serbia · reconstructed districts'}, {
        'xRS1900N':'The generalized boundaries combine the 1902 subdivisions into the 16 districts of 1900 and the separate city of Belgrade.' + note,
        'xRS1910L':'The 1902 district map approximates the 81 subdivisions used in 1910. Each town counts with its surrounding subdivision. Belgrade combines eight returns. Historic Tiles follow the 1900 districts, including Čačak within Rudnik.' + note}, land=country)


if __name__ == '__main__':
    build(Path(sys.argv[1]) if len(sys.argv)>1 else Path('.'))
