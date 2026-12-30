"""Public-domain hydrography and coastlines plus historical boundaries. Fixed-point Mercator degrees."""
import math, json, glob, zipfile
import numpy as np
from shapely.geometry import shape, box, MultiPolygon, Polygon, LineString
from shapely import transform
from shapely import line_merge, intersection, STRtree
from shapely import from_geojson, segmentize, get_coordinates
from modern import border_index,project,scale
import shapefile, pyproj
from collections import defaultdict
W=box(-28,29,69,76)
inv=pyproj.Transformer.from_crs(3857,4326,always_xy=True).transform
def shp(name):
    if name.startswith('sh/'):return shapefile.Reader(name)
    return shapefile.Reader('earth/'+('CShapes-2.0.shp' if name=='cs' else 'ne_10m_'+name),encoding='latin1' if name=='cs' else 'utf8',encodingErrors='replace')
def feature(g):
    if g.is_empty:return
    if isinstance(g,Polygon):yield g.exterior
    elif isinstance(g,LineString):yield g
    elif hasattr(g,'geoms'):
        for part in g.geoms:yield from feature(part)
def ll(arr):
    v=np.asarray(arr)
    return (np.rint(np.column_stack((v[:,0],-np.rad2deg(np.arcsinh(np.tan(np.deg2rad(v[:,1]))))))*10000).astype(int).ravel().tolist())
def write(name,obj):
    data=json.dumps(obj,ensure_ascii=False,separators=(',',':'))
    open('built/'+name+'.json','w').write(data)
    print(name,len(obj),len(data),flush=True)
def get(k):
    for r in shp(k).iterShapeRecords():
        if not hasattr(r.shape,"bbox"):continue
        xmin,ymin,xmax,ymax=r.shape.bbox
        if xmin>69 or xmax<-28 or ymin>76 or ymax<29:continue
        g=shape(r.shape.__geo_interface__)
        if not W.contains(g):g=g.intersection(W) if g.is_valid else g.buffer(0).intersection(W)
        if not g.is_empty:yield g,r.record
def coords(g,tol,minlength=0):
    return [ll(p.simplify(tol,preserve_topology=False).coords) for p in feature(g) if p.length>minlength]
states=[]
edges=defaultdict(list)
full=defaultdict(list)
def add_border(shared,start,end):
    # Keep the coarse audit separate from the unsimplified display lines.
    for part in feature(shared):
        xy=np.rint(project(get_coordinates(part))*scale).astype(int)
        xy=xy[np.r_[True,np.any(xy[1:]!=xy[:-1],axis=1)]]
        if len(xy)>1:full[tuple(xy.ravel().tolist())].append((start,end))
    for arr in coords(shared,.0016,.0005):
        if len(arr)>=4:edges[tuple(arr)].append((start,end))

# The inland kingdom has a single exterior, including the Sava and Danube
# frontier. Use that complete dated line rather than intersecting two
# differently digitised riverbanks or fitting it to the modern hydrography.
serbia=(1886,1912)
replaced=[]
for g,r in get('cs'):
    # CShapes international boundaries at December 31. Join adjacent states
    # before generalizing so shared lines have one stroke and no sea outlines.
    a,b=r.gwsyear,r.gweyear-int((r.gwemonth,r.gweday)<(12,31))
    if a>b:continue
    if r.gwcode==340 and a<=serbia[1] and b>=serbia[0]:
        replaced.append((a,b))
        continue
    states.append((g.boundary,a,b,r.gwcode))
assert replaced==[serbia]
# Dated state layers from the Austrian Academy of Sciences. Use only the
# state series, excluding administrative subdivisions and Lake Constance.
replacement=[]
with zipfile.ZipFile('histogis.zip') as archive:
    for member in sorted(archive.namelist()):
        if not member.endswith('.geojson'):continue
        raw=archive.read(member)
        p=json.loads(raw)['properties']
        if not p['source_name'].startswith(('Europe Stateborders','German States Stateborders','German Empire Stateborders')):continue
        if p['title']=='Bodensee':continue
        if p['id']==10105:
            assert p['title']=='Srbija' and p['start_date']<='1886-12-31' and p['end_date']=='1913-08-10'
            g=from_geojson(raw)
            assert g.is_valid and len(g.geoms)==1 and W.contains(g)
            replacement.append(g.geoms[0].exterior)
        for year in (1850,1880):
            if not p['start_date']<=f'{year}-12-31'<=p['end_date']:continue
            g=from_geojson(raw)
            if not g.is_valid:g=g.buffer(0)
            edge=g.boundary.intersection(W)
            if not edge.is_empty:states.append((edge,year,year,p['id']))
line,=replacement
add_border(line,*serbia)
index=STRtree([g for g,*_ in states])
for i,(g,a,b,code) in enumerate(states):
    for j in sorted(index.query(g)):
        if i>=j:continue
        h,c,d,other=states[j]
        start,end=max(a,c),min(b,d)
        if code==other or start>end:continue
        shared=line_merge(intersection(g,h,grid_size=.000001))
        add_border(shared,start,end)
def series(edges):
    for arr,dates in edges.items():
        intervals=[]
        for a,b in sorted(dates):
            if intervals and a<=intervals[-1][1]+1:
                intervals[-1][1]=max(intervals[-1][1],b)
            else:intervals.append([a,b])
        for a,b in intervals:yield [a,b,arr]

# A coarse unchanged river trace may drift on and off the detailed modern
# line at high zoom. Only treat an edge as unchanged if its exact endpoints
# also occur together in the final CShapes snapshot, and the entire sampled
# segment tracks a modern LSIB boundary. Keep the line in the data along
# with the indices of segments that should be omitted at display time.
def segments(line):
    pts=list(zip(line[::2],line[1::2]))
    return [tuple(sorted(pair)) for pair in zip(pts,pts[1:])]
modern_index=border_index()
def mask_modern(edges,precision):
    borders=list(series(edges))
    lasting={edge for _,end,arr in borders if end==2019 for edge in segments(arr)}
    def coincident(edge):
        # The LSIB proximity index always uses 10,000 units per degree.
        line=LineString(np.asarray(edge)*(10000/precision))
        samples=get_coordinates(segmentize(line,max_segment_length=40))
        return max(modern_index.query(samples)[0])<1000
    unchanged={e for e in lasting if coincident(e)}
    for row in borders:
        skip=[j for j,seg in enumerate(segments(row[2])) if seg in unchanged]
        if skip:row.append(skip)
    return borders
write('borders',mask_modern(edges,10000))
write('historicLines',mask_modern(full,scale))
hydro=[]
for theme in ['rivers_lake_centerlines','rivers_europe','lakes','lakes_europe']:
    for g,r in get(theme):
        rank=r['scalerank']
        if theme.startswith('rivers') and r['featurecla'] not in ('River','River (Intermittent)','Canal'):continue
        for line in coords(g,.0015,.028 if theme.startswith('lakes') else .055):
            if len(line)>=4:hydro.append([int(theme.startswith('lakes')),rank,line])
write('hydro',hydro)
provinces=[]
def polygons(g):
    if isinstance(g,Polygon):yield g
    elif hasattr(g,'geoms'):
        for part in g.geoms:yield from polygons(part)
def rings(poly,tol):
    # Keep interior rings for enclaves when filling a reporting area.
    approx=poly.simplify(tol,preserve_topology=True)
    return [approx.exterior,*approx.interiors]
for title in ['MO_Megye','District','Region','HR_PolKoz']:
    for r in shp('sh/'+title).iterShapeRecords():
        k={'MO_Megye':4,'District':0,'Region':0,'HR_PolKoz':0}[title]
        code=r.record[k]
        if title=='District' and code[0]>'4':continue
        if title=='Region' and code[0]=='5':continue
        g=transform(shape(r.shape.__geo_interface__),inv,interleaved=False)
        provinces.append([code,[[ll(r.coords) for r in rings(p,.00065 if title=='HR_PolKoz' else .0012)]
                               for p in polygons(g) if p.length>.001]])
write('prov',provinces)
# Simplified 1910 settlement extents for close-up inspection
small=[]
for r in shp('sh/MO_Telepules').iterShapeRecords():
    code=r.record['IDTel1910']
    for part in polygons(shape(r.shape.__geo_interface__)):
        outlines=[]
        for v in rings(part,60):
            x,y=np.array(v.coords).T
            outlines.append(np.round(np.column_stack((x,y))*(10000/111319.49079327358)*[1,-1]).astype(int).ravel().tolist())
        small.append([code,outlines])
write('detail',small)
modern=[]
for g,r in get('admin_1_states_provinces_lines'):
    modern.extend(coords(g,.0025,.05))
write('admin',modern)
cities=[]
for r in shp('populated_places_simple').iterShapeRecords():
    x,y=r.shape.points[0]
    if -27<x<67 and 29<y<74:cities.append([r.record['name'],round(x,4),round(y,4),r.record['pop_max'],r.record['adm0cap']])
write('cities',sorted(cities,key=lambda a:-(a[3]+a[4]*1500000)))
