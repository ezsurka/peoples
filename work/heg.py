"""Pack the period rasters supplied with hegdata, 1a692c7. 
No interpolation. Pixel values are shares of mapped evidence, not people.
"""
import csv, io, zipfile, json, rasterio, numpy as np
from collections import defaultdict
z=zipfile.ZipFile("heg.zip")
root=z.namelist()[0].split("/")[0]+"/inst/extdata/"
rows=list(csv.DictReader(io.StringIO(z.read(root+"meta/country_group_periods.csv").decode())))
names=sorted({r['heg_main_match'] for r in rows})
files=defaultdict(list)
for r in rows:
    a,b=max(1886,int(r['start'])),min(2020,int(r['end']))
    if a<=b:files[a,b,r['gwcode'],r['fid']].append(r)
N=564*1121
state=np.zeros((135,N),dtype=np.int32)
mix=[[]]
index={}
nerr=0
for j,((a,b,c,f),rs) in enumerate(files.items()):
    x,y=int(rs[0]['colmin'])-1,int(rs[0]['rowmin'])-1
    w,h=int(rs[0]['colmax'])-x,int(rs[0]['rowmax'])-y
    cube=np.zeros((w*h,len(rs)),dtype=np.uint16)
    for k,r in enumerate(rs):
        assert int(r['rowmin'])-1==y and int(r['colmin'])-1==x
        with rasterio.MemoryFile(z.read(root+'raster/'+r['filename'])) as m,m.open() as ds:
            v=ds.read(1)
            assert v.shape==(h,w)
            cube[:,k]=np.rint(np.clip(np.nan_to_num(v),0,1)*1000).ravel()
    valid=np.flatnonzero(cube.any(axis=1))
    loc=(y+valid//w)*1121+x+valid%w
    vals=cube[valid]
    groups=np.array([names.index(r['heg_main_match']) for r in rs])
    unpack=vals.view('V'+str(2*len(rs))).ravel()
    _,ids,inverse=np.unique(unpack,return_index=True,return_inverse=True)
    pack=[]
    for i in ids:
        row=vals[i]
        key=tuple(sorted(((int(groups[g]),int(row[g])) for g in np.flatnonzero(row)),key=lambda t:(-t[1],t[0])))
        if key not in index:
            index[key]=len(mix)
            mix.append([item for pair in key for item in pair])
        pack.append(index[key])
    nerr+=np.count_nonzero(state[a-1886:b-1885,loc])
    state[a-1886:b-1885,loc]=np.array(pack)[inverse.reshape(-1)]
    if not j%30:print(j,c,len(mix),nerr,flush=True)
with open("built/heg.bin","wb") as file:
    last=np.zeros(N,dtype=np.int32)
    for step in state:
        pos=np.flatnonzero(step!=last)
        diff=np.diff(pos,prepend=0) if len(pos) else []
        file.write(np.array([len(pos)],'<u4').tobytes())
        file.write(np.column_stack((diff,step[pos])).astype('<u4').tobytes())
        last=step
with open('built/heg.json','w') as file:json.dump([names,mix],file,separators=(',',':'))
print('cells',np.min(np.sum(state>0,axis=1)),np.max(np.sum(state>0,axis=1)),'overlap',nerr)
for lon,lat in [(19.04,47.5),(23.6,46.77),(2.3,48.86),(17,51)]:
    for t in (1910,1992):
        p=mix[state[t-1886,int((77-lat)*12)*1121+int((lon+24.5)*12)]]
        print(lon,lat,t,[(names[k],v) for k,v in zip(p[::2],p[1::2])])
