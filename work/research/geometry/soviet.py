"""Reconstruct census reporting areas, keeping shared land borders on one grid."""
from collections import defaultdict
import csv
from functools import lru_cache
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory

import numpy as np
import shapefile
import shapely as geo
from shapely.geometry import shape

from .boundaries import MAP, ROOT, equal_area, largest, lonlat, mercator, pack

CODES = 'RU UA BY KZ KG TJ TM UZ AZ GE AM LV LT MD EE'.split()
STEP = .0001


def project(g):
    # Keep Chukotka together across the date line, on the Asian side of this atlas.
    def east(points):
        points[:,0] = np.where(points[:,0]<0, points[:,0]+360, points[:,0])
        return points
    return mercator(geo.transform(g,east))


def check_inputs(folder,database):
    # District indices are meaningful only within the pinned release.
    with (ROOT/'soviet-sources.csv').open() as source:
        for record in csv.DictReader(source):
            name = record['file']
            path = database if name=='modern.gpkg' else folder/name
            digest = sha256()
            with path.open('rb') as stream:
                for block in iter(lambda:stream.read(1024*1024),b''):
                    digest.update(block)
            assert digest.hexdigest()==record['sha256'],name


def countries(database,folder):
    areas = {}
    query = 'SELECT GENC_2,geom FROM DoS_WP_11_4_G65 WHERE GENC_2 IN ('+','.join('?' for _ in CODES)+') ORDER BY GENC_2'
    with sqlite3.connect(database.resolve().as_uri()+'?mode=ro&immutable=1',uri=True) as db:
        for code,data in db.execute(query,CODES):
            assert data[:2]==b'GP' and code not in areas
            g = project(geo.from_wkb(data[40:]))
            areas[code] = g if g.is_valid else geo.buffer(g,0)
    assert set(areas)==set(CODES)
    shapes = list(areas.values())
    assert geo.coverage_is_valid(shapes)
    simplified = geo.coverage_simplify(shapes,.003)
    assert geo.coverage_is_valid(simplified)
    for code,g in zip(areas,simplified,strict=True):
        assert g.is_valid and abs(equal_area(g)/equal_area(areas[code])-1)<.001
        (folder/f'{code}.wkb').write_bytes(g.wkb)


def combine(items):
    return geo.union_all(list(items),grid_size=STEP)


def snap(g):
    if not g.is_valid:
        g = g.buffer(0)
    return geo.set_precision(g,STEP)


@lru_cache
def base(folder):
    records = {}
    with shapefile.Reader(str(folder/'ne1.zip')) as reader:
        for i,r in enumerate(reader.iterRecords()):
            key = r.iso_3166_2
            if key[:2] not in CODES:
                continue
            if key=='KZ-ALA' and r.name=='Almaty City':
                key = 'KZ-CITY'
            if key in records:
                continue
            records[key] = snap(project(shape(reader.shape(i).__geo_interface__)))
    return records


@lru_cache
def published(folder,name):
    return json.loads((folder/(name+'.geojson')).read_bytes())['features']


def outlines(folder,c):
    def natural(keys):
        return combine(base(folder)[c+'-'+k] for k in keys.split())

    def divisions(name,ids):
        return combine(snap(project(shape(published(folder,name)[i]['geometry']))) for i in ids)

    # Regions that were absorbed by a later neighbour need a separate outline.
    # Higher priority parts cut into that neighbour before any areas are combined.
    out = {}
    if c=='RU':
        out = {k[3:]:v for k,v in base(folder).items() if k.startswith('RU-')}
        out['CE'] = combine((out['CE'],out.pop('IN')))
        out['YAN'] = combine((out['YAN'],out.pop('X01~')))
        # Natural Earth draws the river close enough to misplace part
        # of Abakan in Krasnoyarsk. Restore the complete city footprint.
        out['KK'] = combine((out.pop('KK'),divisions('RUS',[264])))
        for key,ids in {
            'TAI':[2020], 'EVK':[2015],
            'UOB':[218,477,658,2058,2211,2296],
            'KOR':[48,1731,2006,2084,2278],
            'KPM':[138,588,907,1297,1647,1649,1862],
            'ABU':[511,786,877,2137],
        }.items():
            out[key] = divisions('RUS',ids)
    elif c=='UA':
        out = {str(i):divisions('UKR',[i]) for i in range(26)}
        out['18'] = combine((out['18'],divisions('UKR',[26])))
    elif c=='BY':
        out = {k[3:]:v for k,v in base(folder).items() if k.startswith('BY-')}
    elif c=='BY59':
        # The 1960 decree distributed the raions among three oblasts.
        out = {k[3:]:v for k,v in base(folder).items() if k.startswith('BY-')}
        out['MOL'] = divisions('BLR',[7,8,9,78,80,83,86,88,91,97,98,99,100])
    elif c=='KZ':
        out = {k[3:]:v for k,v in base(folder).items() if k.startswith('KZ-')}
        out['AKM'] = combine((out['AKM'],out.pop('AST')))
        for key,ids in {
            'TAL':[0,1,7,8,9,10,12,13],
            'KOK':[23,29,31,77,78,85,87,88],
            'SEM':[55,56,57,58,61,64,68,70],
            'JEZ':[103,108,109,110],
            'TORW':[112,113,116], 'TORE':[25,32,33],
        }.items():
            out[key] = divisions('KAZ',ids)
    elif c=='KG':
        out = {'REST':natural('C T'),'GB':natural('GB'),'O':natural('O B J'),'N':natural('N'),'Y':natural('Y')}
    elif c=='TJ':
        out = {'REST':natural('X01~'),'DU':natural('DU'),'GB':natural('GB'),'SU':natural('SU'),'KT':natural('KT'),
               'KUL':divisions('TJK',[22,31,34,35,36,39,46,47,49,50])}
    elif c=='TM':
        out = {k[3:]:v for k,v in base(folder).items() if k.startswith('TM-')}
        out['CITY'] = divisions('TKM',[2])
    elif c=='UZ':
        out = {k[3:]:v for k,v in base(folder).items() if k.startswith('UZ-')}
        out['NWBU'] = out.pop('NW')
        out['NWSA'] = divisions('UZB',[1,43])
    elif c=='GE':
        with shapefile.Reader(str(folder/'disputed.zip')) as reader:
            ossetia = snap(project(shape(reader.shape(17).__geo_interface__)))
        assert ossetia.contains(mercator(geo.Point(43.97,42.23)))
        out = {'REST':None,'AB':natural('AB'),'AJ':natural('AJ'),'TB':natural('TB'),'SO':ossetia}
    elif c=='AZ':
        parts = [snap(project(shape(f['geometry']))) for f in published(folder,'nk')
                 if f['properties']['id'] in range(6,13)]
        assert len(parts)==7
        out = {'REST':None,'BA':natural('BA'),'NX':natural('BAB CUL KAN NX ORD SAD SAH SAR'),'NK':combine(parts)}
    else:
        city = {'AM':lambda:natural('ER'), 'LV':lambda:natural('RIX'),
                'MD':lambda:natural('CU'), 'LT':lambda:divisions('LTU-2',[2]),
                'EE':lambda:divisions('EST-2',[61])}[c]()
        out = {'REST':None,'CITY':city}
    return out


def partition(land,shapes):
    """Node all edges together. Unassigned coastal slivers follow the adjacent region."""
    ids = list(shapes)
    fallback = 'REST' if shapes.get('REST','') is None else None
    keys = [k for k in ids if k!=fallback]
    geoms = [shapes[k] for k in keys]
    tree = geo.STRtree(geoms)
    edges = geo.union_all([land.boundary,*geo.boundary(geoms)],grid_size=STEP)
    faces = geo.get_parts(geo.polygonize(geo.get_parts(edges)))
    geo.prepare(land)
    pts = geo.point_on_surface(faces)
    keep = geo.contains(land,pts)
    faces,pts = faces[keep],pts[keep]
    hits = np.full(len(pts),-1)
    f,r = tree.query(pts,predicate='within')
    np.maximum.at(hits,f,r)
    remaining = np.where(hits<0)[0]
    if fallback is None:
        hits[remaining] = tree.nearest(pts[remaining])
    result = {}
    for i,k in enumerate([*keys,fallback]):
        if k is None:
            continue
        selected = faces[hits==(-1 if k==fallback else i)]
        assert len(selected),k
        g = geo.coverage_union_all(selected)
        assert not g.is_empty and g.is_valid,k
        result[k] = g
    assert geo.coverage_is_valid(list(result.values()))
    return result


def composite(code,year,k):
    if year==1959:
        if code=='RU':
            return {'AL':'ALT', 'AD':'KDA', 'TAI':'KYA', 'EVK':'KYA', 'KK':'KYA',
                    'KC':'STA','YEV':'KHA','NEN':'ARK','UOB':'IRK','KOR':'KAM',
                    'CHU':'MAG','KPM':'PER','KHM':'TYU','YAN':'TYU','ABU':'ZAB'}.get(k,k)
        if code=='KZ':
            return {'JEZ':'KAR','TAL':'ALA','TORE':'AKM','TORW':'KUS','MAN':'ATY'}.get(k,k)
        if code=='UZ' and k in ('JI','SI'):
            return 'SA' if k=='JI' else 'TO'
        if code=='KG' and k=='Y':
            return 'REST'
    if code=='KZ':
        if k=='JEZ' and year==1970:
            return 'KAR'
        if k in ('TORE','TORW'):
            return ('AKM' if k=='TORE' else 'KUS') if year==1989 else 'TOR'
        if k=='MAN' and year!=1979:
            return 'ATY'
    if code=='KG' and k=='N' and year==1989:
        return 'Y'
    if code=='TJ' and k in ('KT','KUL') and year<=1970:
        return 'REST'
    if code=='TM' and k in ('A','B') and year!=1979:
        return 'REST'
    if code=='UZ':
        if k in ('NWBU','NWSA'):
            return 'NW' if year==1979 else k[-2:]
        if k=='JI' and year!=1979:
            return 'SI'
    return k


def country_grid(folder,code,sources):
    land = snap(geo.from_wkb((folder/(code[:2]+'.wkb')).read_bytes()))
    cells = partition(land,outlines(sources,code))
    # A finer district coastline can stop a few metres short of the
    # reference perimeter, leaving strips with an obsolete owner.
    # Join only detached strips adjacent to a reconstructed unit.
    if code in ('KZ','BY59','UZ','RU','TJ'):
        repairs = {
            'KZ':{'VOS':['SEM'],'ALA':['TAL'],'AKM':['KOK','TORE'],'SEV':['KOK'],
                  'KUS':['TORW'],'KAR':['JEZ']},
            'BY59':{'HR':['MOL'],'MI':['MOL'],'VI':['MOL']},
            'UZ':{'NWBU':['NWSA']},'RU':{'KYA':['TAI','EVK'],'KAM':['KOR']},
            'TJ':{'KT':['KUL']},
        }
        for owner,candidates in repairs[code].items():
            parts = sorted(geo.get_parts(cells[owner]),key=lambda p:-p.area)
            moved = defaultdict(list)
            keep = [parts[0]]
            for k in candidates:
                geo.prepare(cells[k])
            for p in parts[1:]:
                # Norilsk is reported outside Taymyr. Keep its enclaves.
                if code=='RU' and owner=='KYA' and p.bounds[1]<-99:
                    dest = 'TAI'
                elif p.area>.06 or code=='RU' and p.bounds[1]>-70:
                    keep.append(p)
                    continue
                else:
                    touched = [k for k in candidates if cells[k].intersects(p)]
                    if not touched:
                        keep.append(p)
                        continue
                    dest = (touched[0] if len(touched)==1 else
                            max(touched,key=lambda k:cells[k].intersection(p).length))
                moved[dest].append(p)
            for k,extra in moved.items():
                cells[k] = geo.coverage_union_all([cells[k],*extra])
            cells[owner] = geo.coverage_union_all(keep)
    assert geo.coverage_is_valid(list(cells.values()))
    print(code,len(cells),len(geo.get_parts(land)),geo.get_num_coordinates(land),flush=True)
    for k,g in cells.items():
        area = equal_area(g)*6378.137**2/2
        print(code,k,round(area),len(geo.get_parts(g)),flush=True)
    for k,g in cells.items():
        (folder/(code+'-'+k+'.cell')).write_bytes(g.wkb)


def align_edges(folder):
    """Node all republics once so a district line cannot bend only one side of a frontier."""
    keys = [*CODES,'BY59']
    paths = {k:sorted(folder.glob(k+'-*.cell')) for k in keys}
    old = {k:[geo.from_wkb(p.read_bytes()) for p in paths[k]] for k in keys}
    whole = [snap(geo.from_wkb((folder/(k+'.wkb')).read_bytes())) for k in CODES]
    # Include the 1959 Belarus subdivision in the same graph as its successor.
    # This preserves each shared vertex on the other side of a dated frontier.
    edges = [g.boundary for g in whole]
    edges.extend(g.boundary for group in old.values() for g in group)
    graph = geo.union_all(edges,grid_size=STEP)
    faces = geo.get_parts(geo.polygonize(geo.get_parts(graph)))
    centres = geo.point_on_surface(faces)
    territories = np.full(len(centres),-1)
    f,r = geo.STRtree(whole).query(centres,predicate='within')
    territories[f] = r
    repaired = {}
    for key in keys:
        indices = np.flatnonzero(territories==CODES.index(key[:2]))
        points = centres[indices]
        tree = geo.STRtree(old[key])
        owners = np.full(len(indices),-1)
        f,r = tree.query(points,predicate='within')
        owners[f] = r
        missing = np.flatnonzero(owners<0)
        owners[missing] = tree.nearest(points[missing])
        geoms = []
        for i,area in enumerate(old[key]):
            g = geo.coverage_union_all(faces[indices[owners==i]])
            assert g.is_valid and not g.is_empty
            assert abs(area.area/g.area-1)<.001,(key,i)
            geoms.append(g)
        repaired[key] = geoms
    for belarus in ['BY','BY59']:
        shapes = [g for k in CODES for g in repaired[belarus if k=='BY' else k]]
        assert geo.coverage_is_valid(shapes),belarus
    for key in keys:
        for path,g in zip(paths[key],repaired[key],strict=True):
            path.write_bytes(g.wkb)


def compile_grid(folder):
    grids,units,owners = {},{},{}
    with (ROOT/'soviet-regions.csv').open() as f:
        register = list(csv.DictReader(f))
    for code in CODES:
        land = geo.from_wkb((folder/(code+'.wkb')).read_bytes())
        years = sorted({int(row['year'])for row in register if row['republic']==code})
        cells,ids = {},{}
        for year in years:
            key = 'BY59' if code=='BY' and year==1959 else code
            groups = defaultdict(list)
            for path in sorted(folder.glob(key+'-*.cell')):
                cell = path.stem.split('-')[1]
                groups[composite(code,year,cell)].append(path.stem)
                if path.stem not in cells:
                    cells[path.stem] = geo.from_wkb(path.read_bytes())
            labels = {row['unit']:row['label'] for row in register
                      if row['republic']==code and int(row['year'])==year}
            assert groups.keys()==labels.keys(),(key,year,set(groups)^set(labels))
            grid = {}
            shapes = []
            for name,members in groups.items():
                ref = name,tuple(members)
                if ref not in ids:
                    unit = 'DSV'+code+'_'+name+'_'+str(year)
                    area = (cells[members[0]] if len(members)==1 else
                            geo.coverage_union_all([cells[k] for k in members]))
                    assert area.is_valid and not area.is_empty,unit
                    point = largest(area).representative_point()
                    # The 2025 perimeter is common to all reconstructions.
                    # The year in the ID is only the first use of this shape.
                    units[unit] = [labels[name],*lonlat(point),2025,code,name,unit,pack(area)]
                    ids[ref] = unit
                    owners[unit] = area
                uid = ids[ref]
                assert units[uid][0]==labels[name]
                grid[name] = uid
                shapes.append(owners[uid])
            assert geo.coverage_is_valid(shapes),(code,year)
            covered = sum(equal_area(g) for g in shapes)/equal_area(land)
            assert abs(covered-1)<.0001,(code,year,covered)
            print(code,year,len(grid),round(covered,8),flush=True)
            grids[f'w{code}{year}N'] = grid
    for year in {int(row['year']) for row in register}:
        shapes = [owners[u] for k,grid in grids.items() if k.endswith(str(year)+'N') for u in grid.values()]
        assert geo.coverage_is_valid(shapes),year
    payload = json.dumps(dict(units=units,editions=grids),ensure_ascii=False,separators=(',',':')).encode()
    (MAP/'soviet-territories.json.gz').write_bytes(gzip.compress(payload,mtime=0))
    print(len(grids),'inventories,',len(units),'region outlines')


if __name__=='__main__':
    sources,database = map(Path,sys.argv[1:])
    check_inputs(sources,database)
    # Keep prior intermediate files out of the membership list.
    with TemporaryDirectory() as work:
        folder = Path(work)
        countries(database,folder)
        for code in [*CODES,'BY59']:
            country_grid(folder,code,sources)
        align_edges(folder)
        compile_grid(folder)
