"""RIstat historical districts 1897. Pass the original districts GeoPackage."""
import re
import sqlite3
import sys
from pathlib import Path
from boundaries import geo, mercator, records, save, tile, coverage

# Printed row -> Distr_ID. Alternative spellings and the Don Host districts.
ALTERNATES = {
    5:77, 51:846, 168:137, 215:111, 233:320, 309:189, 324:194, 368:296,
    381:549, 385:545, 388:551, 391:544, 394:547, 398:552, 401:546, 404:543,
    407:542, 443:658, 494:417, 500:423, 579:124, 784:396, 880:650, 1275:832,
    1369:670, 1372:676, 1407:403, 1447:497, 1451:493, 1678:380, 1749:95,
    1824:240, 1880:264,
    # Caucasus, Siberia and Central Asia. The administrative register
    # documents the later names Lbishchensk (705) and Skobelev (829).
    2133:603, 2174:574, 2177:575, 2180:573, 2183:572, 2188:554, 2191:558,
    2194:548, 2198:555, 2201:557, 2204:556, 2207:553, 2243:566, 2358:762,
    2381:776, 2385:769, 2400:763, 2450:758, 2453:759, 2676:705, 2684:829
}
# The census reports the three nomadic territories of Stavropol together,
# and one Turukhansk total for all three subdivisions in northern Yeniseysk.
COMBINED = {2261:(550,628,636), 2378:(741,742,743)}


def norm(s):
    return re.sub('[^а-я]', '', s.lower().replace("ё","е").split(' уезд')[0]
                  .split(' округ')[0].split(' губерн')[0])


def districts(path):
    with sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro', uri=True) as db:
        for i, unit, parent, province, data in db.execute(
                'SELECT Distr_ID, Name_RU, prov_RU, prov_ENG, geom FROM districts_1897'):
            assert data[:2] == b'GP' and (data[3] >> 1) & 7 == 1
            yield i, unit, parent, province, geo.from_wkb(data[40:]).buffer(0)


def match(path, rows):
    shapes = {i:(norm(unit), norm(parent), g) for i,unit,parent,_,g in districts(path)}
    linked, names, matches = {}, {}, {}
    used = set()
    for _, p, _, row, *_ in rows:
        i = ALTERNATES.get(int(row))
        group = COMBINED.get(int(row))
        if group:
            i = group[0]
        elif i is None:
            i, = [k for k,(u,s,_) in shapes.items() if u == norm(p[0]) and s == norm(p[2])]
        units = group or (i,)
        assert not used.intersection(units)
        used.update(units)
        uid = 'DRU97_'+str(i)
        assert uid not in matches
        linked[row] = uid
        names[uid] = p[0]
        matches[uid] = mercator(geo.union_all([shapes[k][2] for k in units]))
    assert len(linked)==764 and len(used)==768
    return linked, names, matches


def build(path):
    linked, names, matches = match(path, records()['xRU1897L'])
    tiles = {k:tile(names[k],1897,'RU',k[6:],g) for k,g in coverage(matches).items()}
    save('empire', tiles, {'xRU1897L':linked}, {}, {'DRU':'RIstat · 1897 districts'},
         {'xRU1897L':'The 1897 table follows RIstat districts matched by province and district name. The census groups the Stavropol nomadic territories and the Turukhansk subdivisions into one return each. Points without a verified seat use an interior point of the district.'})


if __name__ == '__main__':
    build(sys.argv[1])
