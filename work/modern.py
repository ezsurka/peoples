"""Build the modern atlas layer from the matched 2025 LSIB and shoreline lines.

Coordinates use 100,000 units per projected angular degree. All inland
vertices are retained. The renderer culls and simplifies at screen scale.
"""
from pathlib import Path
import collections, json, math, shutil, sqlite3, struct, tempfile, zipfile
import numpy as np
import shapely as sh
from shapely.geometry import LineString, MultiLineString
from scipy.spatial import cKDTree

extent=(-28.,29.,69.,76.)
scale=100000
archive=Path('gis4/WorldPolygons.zip')
gpkg=Path('earth/modern.gpkg')

def unpack():
    gpkg.parent.mkdir(parents=True,exist_ok=True)
    # Stream both archives to disk. Avoid holding the worldwide files in RAM.
    with tempfile.TemporaryDirectory(dir=gpkg.parent) as temp:
        dest=Path(temp)/'data.zip'
        for source,target,suffix in [(archive,dest,'.zip'),(dest,Path(temp)/'data.gpkg','.gpkg')]:
            with zipfile.ZipFile(source) as z:
                name,=[k for k in z.namelist() if k.endswith(suffix)]
                with z.open(name) as src,target.open('wb') as out:
                    shutil.copyfileobj(src,out,8*1024*1024)
        target.replace(gpkg)

def features(db,table,extra=''):
    # Query the GeoPackage R-tree first. The archive uses little-endian 2D
    # WKB with a GeoPackage header and XY envelope in WGS 84.
    query=f'''SELECT fid,geom {extra} FROM rtree_{table}_geom AS r JOIN {table} AS t
              ON r.id=t.fid WHERE maxx>=? AND maxy>=? AND minx<=? AND miny<=? ORDER BY fid'''
    for fid,blob,*attrs in db.execute(query,extent):
        assert blob[:4]==b'GP\x00\x03' and struct.unpack_from('<I',blob,4)[0]==4326
        g=sh.from_wkb(blob[40:])
        yield fid,attrs,g

def project(v):
    x,y=v.T
    return np.column_stack((x,-np.rad2deg(np.arcsinh(np.tan(np.deg2rad(y))))))

def clipped(g):
    if g.is_empty:return
    x,y,u,v=g.bounds
    if x<extent[0] or y<extent[1] or u>extent[2] or v>extent[3]:
        g=sh.clip_by_rect(g,*extent)
    if g.is_empty:return
    if sh.get_num_geometries(g)>1:
        g=sh.line_merge(sh.transform(g,lambda z:z.round(7)))
    for p in sh.get_parts(g):
        if not p.is_empty and p.geom_type=='LineString':yield p

def shorelines(db):
    # The western, southern and northern edges clip some islands and the
    # continents. Only close these rings along the window frame. Those
    # artificial edges participate in land clipping, never border strokes.
    opened=[]
    for fid,_,geom in features(db,'DoS_WP_Shoreline'):
        for p in clipped(geom):
            a,b,c,d=p.bounds
            if p.is_closed:
                if max(c-a,d-b)>=.0016:yield p
            elif np.max(np.abs(np.subtract(p.coords[0],p.coords[-1])))<1e-6:
                q=sh.get_coordinates(p);q[-1]=q[0]
                yield LineString(q)
            else:
                opened.append(p)
    # Pair crossings in order from the southwest corner (ocean).
    a,b,c,d=extent
    frame=LineString([(a,b),(c,b),(c,d),(a,d),(a,b)])
    ends=[];joins=collections.defaultdict(list);seams=[]
    for p in opened:
        for pt in (p.coords[0],p.coords[-1]):
            point=sh.Point(pt)
            if frame.distance(point)<1e-6:ends.append((frame.project(point),pt))
            else:
                # Short unclosed raster edges in the supplied shoreline
                # occur in pairs on exactly the same meridian or parallel.
                seams.append(pt)
                for axis in (0,1):joins[axis,pt[axis]].append(pt)
    for pt in seams:
        assert sum(len(joins[i,pt[i]])>1 for i in (0,1))==1
    for group in joins.values():
        if len(group)<2:continue
        group.sort()
        assert len(group)%2==0
        for u,v in zip(group[::2],group[1::2]):
            assert math.dist(u,v)<.01,(u,v)
            opened.append(LineString([u,v]))
    ends.sort()
    assert len(ends)%2==0
    corners=[(frame.project(sh.Point(k)),k) for k in frame.coords[1:-1]]
    for (lo,left),(hi,right) in zip(ends[::2],ends[1::2]):
        opened.append(LineString([left]+[k for t,k in corners if lo<t<hi]+[right]))
    for p in sh.get_parts(sh.line_merge(MultiLineString(opened))):
        assert p.is_closed
        yield p

def simplify_shore(raw):
    # Preserve the detailed Adriatic, Mediterranean, Aegean and Black Sea
    # coastline and nearby islands. Keep a compact outline for the rest
    # of Europe. Separate short runs to cap simplification work on Eurasia.
    v=project(raw)
    runs=[]
    for pos in range(0,len(v)-1,4096):
        part=v[pos:pos+4097]
        xs,ys=raw[pos:pos+4097].T
        near=xs.max()>7 and xs.min()<32 and ys.max()>34 and ys.min()<48
        tol=.00038 if near else .00145
        if len(v)<120:
            tol=min(tol,.13*np.ptp(part,axis=0).max())
        path=sh.simplify(LineString(part),tol,preserve_topology=False)
        runs.append(sh.get_coordinates(path)[:-1])
    return np.concatenate([*runs,v[-1:]])

def encode(data):
    # Interleaved XY deltas in zigzag base-128, starting from the origin.
    d=np.empty_like(data,dtype=np.int32)
    d[0]=data[0];d[1:]=data[1:]-data[:-1]
    z=((d<<1)^(d>>31)).ravel()
    if len(z)<110:
        block=bytearray()
        for v in z.tolist():
            while v>=128:block.append((v&127)|128);v>>=7
            block.append(v)
        return block
    n=(z>=128).astype(np.int32)+1
    for bit in (14,21,28):n+=z>=(1<<bit)
    base=np.cumsum(n)-n
    out=np.empty(int(n.sum()),dtype='uint8')
    for j in range(int(n.max())):
        m=n>j
        out[base[m]+j]=((z[m]>>(7*j))&127)|((n[m]>j+1).astype(np.int32)<<7)
    return out.tobytes()

def compile_layer():
    out=Path('built/modern.bin')
    totals=collections.Counter()
    stats=collections.Counter()
    labels=[]
    with sqlite3.connect(gpkg.resolve().as_uri()+'?mode=ro&immutable=1',uri=True) as db,out.open('wb') as f:
        f.write(b'LSIB')
        def write(v,rank):
            coords=np.rint(v*scale).astype(np.int32)
            pos=f.tell()
            f.write(struct.pack('<BI',rank,len(coords)))
            f.write(encode(coords))
            totals[rank]+=len(coords)
            return pos
        for fid,attrs,g in features(db,'DoS_LSIB_11_4',',CC1,CC2,RANK,LABEL'):
            x,y,rank,label=attrs
            for part in clipped(g):
                xy=project(sh.get_coordinates(part))
                pos=write(xy,int(rank))
                stats[x]+=len(xy);stats[y]+=len(xy)
                if label:labels.append([pos,label])
        print('LSIB',totals,'Hungary',stats['HU'],flush=True)
        for shore in shorelines(db):
            v=simplify_shore(sh.get_coordinates(shore))
            if len(v)>=4:write(v,0)
    print('Modern geometry',totals,out.stat().st_size,flush=True)
    Path('built/modernInfo.json').write_text(json.dumps(dict(labels=labels,counts=dict(stats),precision=scale,frame=project(np.array([extent[:2],extent[2:]])).ravel().tolist()),separators=(',',':')))

def paths(blob):
    # Python decoder for the independent source audit and matching pass.
    assert blob[:4]==b'LSIB'
    pos=4
    while pos<len(blob):
        rank,n=struct.unpack_from('<BI',blob,pos);pos+=5
        a=[];num=shift=0
        while len(a)<n*2:
            b=blob[pos];pos+=1
            num|=(b&127)<<shift
            if b<128:
                a.append((num>>1)^-(num&1));num=shift=0
            else:shift+=7
        yield rank,np.cumsum(np.asarray(a).reshape(-1,2),axis=0)
    assert pos==len(blob)

def border_index():
    # Keep a sample every ~0.004 projected degrees, in the historic
    # data's 10,000-unit coordinate system, for the coincidence test.
    samples=[]
    for rank,arr in paths(Path('built/modern.bin').read_bytes()):
        if rank:
            line=sh.simplify(LineString(arr*.1),3,preserve_topology=False)
            samples.append(sh.get_coordinates(sh.segmentize(line,max_segment_length=40)))
    return cKDTree(np.concatenate(samples))

if __name__=='__main__':
    unpack()
    compile_layer()
