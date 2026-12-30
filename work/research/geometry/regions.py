"""Crosswalks to published parent areas. Pass the atlas data folder."""
from collections import defaultdict
import json
from pathlib import Path
import sys
import pyproj
import shapefile
from shapely.geometry import shape
from boundaries import coverage, geo, mercator, records, save, tile


def lau(path, countries):
    source = shapefile.Reader(str(path / 'v9/lau21.zip'))
    to_geo = pyproj.Transformer.from_crs(3035, 4326, always_xy=True)
    for r in source.iterRecords():
        if r.CNTR_CODE in countries:
            g = shape(source.shape(r.oid).__geo_interface__)
            yield r, mercator(geo.transform(g, to_geo.transform, interleaved=False)).buffer(0)


def regions(groups, tolerance=.002):
    polygons = {k:geo.union_all(g, grid_size=.0001) for k,g in groups.items()}
    return coverage(polygons, tolerance)


DISTRICTS = ['Nicosia', 'Kyrenia', 'Famagusta', 'Larnaca', 'Limassol', 'Paphos']
ALIASES = {'Kerynia':'Kyrenia', 'Larnaka':'Larnaca', 'Papho':'Paphos',
           'Αμμοχώστου':'Famagusta', 'Λάρνακας':'Larnaca', 'Λεμεσού':'Limassol',
           'Λευκωσίας':'Nicosia', 'Πάφου':'Paphos'}


def cyprus(path):
    groups = defaultdict(list)
    for r,g in lau(path, ['CY']):
        district = DISTRICTS[int(r.LAU_ID[0])-1]
        groups[district,False].append(g)
        # Null (not enumerated) differs from an enumerated community with zero residents.
        if r.POP_2021 is not None:
            groups[district,True].append(g)
    tiles, links, notes = {}, {}, {}
    data = records()
    for modern in (False, True):
        layer = regions({name:g for (name,m),g in groups.items() if m == modern}, .0007)
        assert len(layer) == (5 if modern else 6)
        ids = {}
        for name,g in layer.items():
            code = str(DISTRICTS.index(name)+1)
            uid = ids[name] = ('DCY21_' if modern else 'DCY81_') + code
            tiles[uid] = tile(name, 2021, 'CY', code, g)
        for key,rows in data.items():
            if not key.startswith('xCY') or (int(key[3:7]) > 1974) != modern:
                continue
            links[key] = {}
            for _,p,_,row,*_ in rows:
                name = p[0] if modern else p[2]
                links[key][row] = ids[ALIASES.get(name,name)]
            notes[key] = ('District totals on the approximate census footprint. GISCO communities without a population return are excluded.' if modern else
                          'Town and subdistrict returns are combined by their published district. The six GISCO district outlines approximate the earlier island districts.')
    save('cyprus', tiles, links, {}, {'DCY':'GISCO · district unions'}, notes)


# The 1948 and 1953 inventories predate the inclusion of Zone B in the census.
ZONE_B = {'SI':{'Ankaran','Izola','Koper','Piran'},
          'HR':{'Buje','Brtonigla','Grožnjan','Novigrad','Umag'}}
REPUBLICS = {'BA':'Bosna i Hercegovina','ME':'Crna Gora','HR':'Hrvatska',
             'MK':'Makedonija','SI':'Slovenija','RS':'Uža Srbija','XK':'Kosovo','VO':'Vojvodina'}


def republic(name):
    s = name.upper()
    if 'KOSOV' in s or 'AKM' in s:
        return 'XK'
    if 'VOJVODINA' in s:
        return 'VO'
    if 'SRBIJA' in s:
        return 'RS'
    return next(k for k,n in REPUBLICS.items() if n.upper() in s)


def yugoslavia(path):
    groups = defaultdict(list)
    for r,g in lau(path, ['SI','HR','RS','MK']):
        co = r.CNTR_CODE
        if co == 'RS' and r.LAU_ID.startswith('8'):
            co = 'VO'
        if co in ZONE_B and (r.LAU_NAME.split('/')[0].split(' - ')[0] in ZONE_B[co]
                            and r.LAU_ID != '05371'):
            co += '_zone'
        groups[co].append(g)
    assert len(groups['VO']) == 46 and len(groups['HR_zone']) == 5 and len(groups['SI_zone']) == 4
    for co,src in (('BA','BIH3'),('XK','XKX2'),('ME','MNE1')):
        features = json.loads((path/'v23/raw'/(src+'.geojson')).read_text())['features']
        groups[co] = [mercator(shape(f['geometry'])).buffer(0) for f in features]
    layer = regions(groups)
    tiles, links, notes = {}, {}, {}
    for co,name in REPUBLICS.items():
        g = layer[co]
        if co in ZONE_B:
            tiles['DYU48_'+co] = tile(name, 2021, co, co, g)
            g = geo.union(g,layer[co+'_zone'],grid_size=.0001)
        tiles['DYU61_'+co] = tile(name, 2021, 'RS' if co=='VO' else co, co, g)
    for key,rows in records().items():
        if key.startswith('xYU'):
            early = int(key[3:7]) < 1954
            links[key] = {}
            for _,p,_,row,*_ in rows:
                co = republic(p[2])
                links[key][row] = ('DYU48_' if early and co in ZONE_B else 'DYU61_')+co
            assert len(set(links[key].values())) == 8
            notes[key] = ('Grouped by census headings into republics, with separate totals for central Serbia, Kosovo and Vojvodina. Modern municipal unions approximate these boundaries.'+
                          (' The former Zone B of Trieste is excluded approximately.' if early else ''))
    save('yugoslavia', tiles, links, {}, {'DYU':'GISCO and geoBoundaries · federal areas'}, notes)


if __name__ == '__main__':
    cyprus(Path(sys.argv[1]))
    yugoslavia(Path(sys.argv[1]))
