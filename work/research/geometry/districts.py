"""Compile traced district outlines against the atlas national masks."""
from collections import defaultdict
from pathlib import Path
import sys
import numpy as np
from scipy.interpolate import RBFInterpolator
import shapefile
from shapely.geometry import shape
from boundaries import ROOT, geo, mercator, project, records, save, tile, coverage
from regions import lau

# Seats on the two plates. Keys index the ordered census rosters (zero based).
SK = {
    0:(84,469),4:(565,310),5:(1055,147),7:(503,63),8:(610,150),9:(196,533),
    10:(228,468),11:(1192,276),12:(306,622),13:(1042,343),15:(428,475),16:(678,198),
    17:(672,456),18:(523,194),19:(1190,337),20:(312,434),21:(320,546),22:(833,217),
    23:(418,166),24:(1042,246),25:(447,287),26:(754,443),27:(877,354),28:(161,294),
    29:(891,259),30:(924,138),31:(1121,146),32:(340,352),33:(1145,379),34:(319,234),
    35:(203,402),36:(597,493),37:(1141,289),38:(494,355),39:(486,137),40:(556,363)
}
BG = {
    0:(878,366),1:(934,366),2:(912,405),4:(987,484),5:(769,499),6:(856,454),7:(828,373),
    8:(736,324),9:(943,536),10:(718,374),11:(738,423),12:(970,235),14:(899,247),
    15:(93,189),16:(108,89),17:(46,122),18:(187,127),19:(166,264),20:(295,214),
    21:(239,271),22:(297,143),23:(179,225),24:(186,506),25:(94,495),26:(138,433),
    27:(512,651),28:(563,662),29:(565,621),30:(563,645),31:(694,646),32:(512,689),
    33:(390,612),34:(450,655),35:(183,558),36:(282,662),37:(190,707),38:(255,580),
    39:(221,657),40:(459,396),41:(384,511),42:(360,438),43:(377,542),44:(421,519),
    46:(473,549),47:(434,270),48:(347,269),49:(445,147),50:(411,210),51:(355,353),
    52:(443,341),53:(701,113),54:(603,197),55:(788,135),56:(732,164),57:(629,103),
    59:(130,386),60:(289,451),61:(269,392),62:(285,345),63:(352,390),64:(245,478),
    65:(201,395),67:(92,373),68:(139,325),69:(584,400),70:(671,431),71:(597,442),
    72:(549,500),73:(544,334),74:(610,264),75:(555,310),76:(638,311),77:(514,157),
    78:(498,300),79:(596,275),80:(540,522),81:(695,583),82:(662,562),83:(589,559),
    85:(744,228),86:(856,199),87:(709,269),88:(683,213),89:(790,257),90:(817,209)
}


def pixel(s):
    if s[0].isalpha():
        v = int(s[1:])
        return dict(W=(-100,v), E=(1700,v), N=(v,-100), S=(v,920))[s[0]]
    return int(s[:-3]), int(s[-3:])


def faces(name):
    lines = (ROOT/(name+'-edges.txt')).read_text().splitlines()
    edges = [geo.LineString([pixel(v) for v in s.split()]) for s in lines]
    edges.append(geo.box(-100,-100,1700,920).boundary)
    segments,*errors = geo.polygonize_full(geo.get_parts(geo.union_all(edges)))
    assert not any(len(item.geoms) for item in errors)
    return list(segments.geoms)


def trace(key, name, seats):
    rows = records()[key]
    points = np.array([rows[i][1][3:5] for i in seats])
    transform = RBFInterpolator(np.array(list(seats.values())), project(*points.T), smoothing=750)
    grouped = defaultdict(list)
    for face in faces(name):
        ids = [i for i,xy in seats.items() if face.contains(geo.Point(xy))]
        labels = {rows[i][1][2] if name=='bulgaria' else i for i in ids}
        label, = labels
        grouped[label].append(geo.transform(geo.segmentize(face, 8), transform).buffer(0))
    return {i:geo.union_all(g, grid_size=.0001) for i,g in grouped.items()}


def slovakia(path):
    key = 'xSK1980N'
    rows = records()[key]
    # The traced districts surrounding Bratislava and Košice have holes
    # for the cities. Use the municipal unions for these two city limits.
    districts = trace(key, 'slovakia', SK)
    districts[6] = districts.pop(0)
    districts[14] = districts.pop(13)
    grouped = defaultdict(list)
    for r,g in lau(path, ['SK']):
        if r.LAU_NAME.startswith('Bratislava - '):
            i = 0
        elif r.LAU_NAME.startswith('Košice - '):
            i = 13
        else:
            bounds = [k for k,zone in districts.items() if geo.intersects(zone, g)]
            i = max(bounds, key=lambda k: g.intersection(districts[k]).area)
        grouped[i].append(g)
    assert len(grouped) == 38
    assert len(grouped[0]) == 17 and len(grouped[13]) == 22
    layer = coverage({i:geo.union_all(g, grid_size=.0001) for i,g in grouped.items()},.001)
    links, tiles = {}, {}
    for i,(_,p,_,row,*_) in enumerate(rows):
        if i in (1,2,3):
            i = 0
        uid = links[row] = 'DSK80_'+str(i)
        name = 'Bratislava' if i == 0 else p[0]
        tiles[uid] = tile(name, 1980, 'SK', rows[i][3], layer[i])
    save('slovakia', tiles, {key:links}, {}, {'DSK':'Žudel and Bačík · district reconstruction'},
         {key:'Districts follow the 1960–90 administrative map, approximated with whole GISCO municipalities. The four Bratislava returns form a single city.'})


def bulgaria(path):
    key = 'xBG1926L'
    districts = trace(key, 'bulgaria', BG)
    source = shapefile.Reader(str(path/'earth/CShapes-2.0.shp'), encoding='latin1')
    r, = [r for r in source.iterRecords() if r.cntry_name == 'Bulgaria' and r.gwsyear <= 1926 <= r.gweyear]
    country = mercator(shape(source.shape(r.oid).__geo_interface__)).buffer(0)
    layer = coverage({n:g.intersection(country) for n,g in districts.items()})
    assert len(layer) == 16
    assert geo.union_all(list(layer.values())).symmetric_difference(country).area < .003
    links, tiles = {}, {}
    for _,p,_,row,*_ in records()[key]:
        name = p[2]
        uid = links[row] = 'DBG26_'+str(sorted(layer).index(name)+1)
        if uid not in tiles:
            tiles[uid] = tile(name, 1926, 'BG', uid[6:], layer[name])
    save('bulgaria', tiles, {key:links}, {}, {'DBG':'Razboynikov · 1926 districts'},
         {key:'Returns are combined by the published district. Approximate outlines follow the 1926 subdivision map and the interwar Bulgarian frontier.'})


if __name__ == '__main__':
    bulgaria(Path(sys.argv[1]))
    slovakia(Path(sys.argv[1]))
