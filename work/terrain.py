"""Generate shaded relief from the public-domain NOAA ETOPO1 heights (meters)."""
import rasterio, numpy as np
from scipy.ndimage import map_coordinates,gaussian_filter
from PIL import Image
with rasterio.open("zip://dem.zip") as ds:
    h=ds.read(1,window=((60*14,60*62+1),(60*152,60*249+1))).astype('f')
h=np.maximum(h,0)
dy,dx=np.gradient(h)
s=np.hypot(dx,dy)
val=(dy*0.68+dx*0.84)/(s+100)
b=gaussian_filter(h,2)
by,bx=np.gradient(b)
lit=(by+bx)/(np.hypot(bx,by)+100)
# Compute cartographic relief as a scalar luminance field
shade=247+77*val+34*lit-0.015*h-0.012*b-0.09*s
shade=np.clip(shade,60,255).astype('uint8')
# Resample at 60 projected pixels per degree
l,r,top,bottom=-28,69,-120,-30
ys=np.rad2deg(np.arctan(np.sinh(np.deg2rad(-np.arange(top*60,bottom*60)/60))))
out=np.empty((len(ys),shade.shape[1]-1),'uint8')
for a in range(0,len(ys),150):
    out[a:a+150]=map_coordinates(shade,np.meshgrid((76-ys[a:a+150])*60,np.arange(out.shape[1]),indexing='ij'),order=1,mode='nearest')
Image.fromarray(out).save('built/relief.webp',quality=78,method=5)
