// LSIB v11.4 land lines and the matching World Polygons shoreline.
const modernBorderYear=2025;
// Decode once, in blocks with independent bounds. Keep a single display
// tolerance per visible block so a pan need not simplify unchanged lines.
const coastRings=[],modernPaths=[],borderLabels=[];
const maxZoom=10000;
let coordinateScale,dataFrame;
function readModern(bytes,info){
  const view=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength);
  if(view.getUint32(0)!==0x4c534942)throw Error('Missing modern geometry');
  let offset=4;
  coordinateScale=info.precision;
  dataFrame=info.frame.map(v=>Math.round(v*coordinateScale));
  const names=new Map(info.labels);
  function delta(){
    let n=0,s=0,v;
    do{
      v=bytes[offset++];n|=(v&127)<<s;s+=7
    }while(v&128);
    return (n>>>1)^-(n&1)
  }
  while(offset<bytes.length){
    const name=names.get(offset);
    const rank=bytes[offset++],n=view.getUint32(offset,true);offset+=4;
    const points=new Int32Array(2*n);
    let x=0,y=0;
    for(let i=0;i<points.length;i+=2){
      points[i]=x+=delta();points[i+1]=y+=delta()
    }
    const blocks=[];
    let a=180,b=180,c=-180,d=-180;
    for(const block of boundaryBlocks(points)){
      block.rank=rank;
      if(rank>=1&&rank<=3)modernPaths.push(block);
      else blocks.push(block);
      a=Math.min(a,block.a);b=Math.min(b,block.b);c=Math.max(c,block.c);d=Math.max(d,block.d)
    }
    if(!rank||rank>=4)coastRings.push({blocks,a,b,c,d,rank});
    if(name)borderLabels.push({name,points,a,b,c,d})
  }
}
// All national lines use the same projected grid. End neighboring
// blocks on the same vertex so zooming cannot open seams.
function* boundaryBlocks(points,start=0,end=points.length-2){
  for(let from=start;from<end;from+=384){
    const to=Math.min(from+384,end);
    let left=Infinity,top=Infinity,right=-Infinity,bottom=-Infinity;
    for(let j=from;j<=to;j+=2){
      const x=points[j],y=points[j+1];
      if(x<left)left=x;if(x>right)right=x;if(y<top)top=y;if(y>bottom)bottom=y
    }
    yield {points,from,to,a:left/coordinateScale,b:top/coordinateScale,c:right/coordinateScale,d:bottom/coordinateScale}
  }
}
function historicBlocks(lines){
  const blocks=[];
  for(const [lo,hi,arr,shared=[]] of lines){
    const points=Int32Array.from(arr);
    let start=0;
    // Shared sections are already drawn from the more precise modern
    // survey. Split before simplification to avoid bridging a skipped run.
    for(const end of [...shared,points.length/2-1]){
      for(const block of boundaryBlocks(points,start,2*end)){
        block.lo=lo;block.hi=hi;blocks.push(block)
      }
      start=2*end+2
    }
  }
  return blocks
}
// Douglas–Peucker screen-space tolerance, quantized for cache reuse. Use
// every stored point for close inspection. The geometry is never resampled.
function displayTolerance(zoomLevel,ctx){
  const physical=Math.max(zoomLevel,Math.abs(ctx.getTransform().a));
  return zoomLevel>=1800?0:2**Math.floor(Math.log2(.36*coordinateScale/physical))
}
function visibleVertices(block,tolerance){
  const {points:p,from,to}=block;
  if(!tolerance||to===from+2)return p.subarray(from,to+2);
  if(block.tolerance===tolerance)return block.simplified;
  const result=[p[from],p[from+1]];
  function keep(i,j){
    const ax=p[i],ay=p[i+1],dx=p[j]-ax,dy=p[j+1]-ay,len=dx*dx+dy*dy;
    let split=0,best=tolerance*tolerance;
    for(let k=i+2;k<j;k+=2){
      const x=p[k]-ax,y=p[k+1]-ay;
      const t=len?clamp((x*dx+y*dy)/len,0,1):0;
      const dist=(x-t*dx)**2+(y-t*dy)**2;
      if(dist>best){split=k;best=dist}
    }
    if(split){keep(i,split);keep(split,j)}
    else result.push(p[j],p[j+1])
  }
  keep(from,to);
  block.tolerance=tolerance;
  return block.simplified=Int32Array.from(result)
}
function appendBoundary(path,f,tolerance){
  const p=visibleVertices(f,tolerance);
  path.moveTo(p[0]/coordinateScale,p[1]/coordinateScale);
  for(let i=2;i<p.length;i+=2)path.lineTo(p[i]/coordinateScale,p[i+1]/coordinateScale)
}
// Endpoints of wholly offscreen blocks preserve winding inside the viewport.
// Land clipping and the inked shore share exactly the same visible vertices.
function coastPaths(visible,tolerance){
  // A scoped map has an independent census mask (rank 0), continental
  // land (4) and Caspian water with islands (5). Never ink the census cut.
  const mask=new Path2D(),ink=new Path2D(),water=new Path2D();
  const land=db.modernInfo.scoped?new Path2D():mask;
  const [l,b,r,t]=dataFrame;
  for(const ring of coastRings){
    if(!visible(ring)||Math.max(ring.c-ring.a,ring.d-ring.b)*coordinateScale<tolerance*2)continue;
    const outline=ring.rank===5?water:ring.rank===4?land:mask;
    const shore=outline!==mask||land===mask;
    const start=ring.blocks[0].points;
    outline.moveTo(start[0]/coordinateScale,start[1]/coordinateScale);
    for(const f of ring.blocks){
      if(!visible(f)){
        outline.lineTo(f.points[f.to]/coordinateScale,f.points[f.to+1]/coordinateScale);
        continue
      }
      const p=visibleVertices(f,tolerance);
      if(shore)ink.moveTo(p[0]/coordinateScale,p[1]/coordinateScale);
      for(let i=2;i<p.length;i+=2){
        const x=p[i],y=p[i+1],u=x/coordinateScale,v=y/coordinateScale;
        outline.lineTo(u,v);
        if(!shore)continue;
        if((x===p[i-2]&&(x===l||x===r))||(y===p[i-1]&&(y===t||y===b)))ink.moveTo(u,v);
        else ink.lineTo(u,v)
      }
    }
    outline.closePath()
  }
  return {mask,ink,land,water}
}
function nameBoundaries(put){
  if(borderMode==='off'||z<450)return;
  for(const f of borderLabels){
    if(!intersects(f))continue;
    const n=f.points.length;
    for(let j=0;j<n;j+=2){
      const k=(j+2*Math.floor(n/4))%n;
      const [x,y]=screen(f.points[k]/coordinateScale,f.points[k+1]/coordinateScale);
      if(x>65&&x<W-65&&y>65&&y<H-75){
        if(put(x,y-11,f.name,'italic 550 12px "Source Sans",sans-serif',modernInk,5,3))break
      }
    }
  }
}

// The focus tint belongs to the background only. Selected census editions
// may extend beyond it in the map, the motion preview and the PNG.
const seaInk='#cee1e2';
function drawBasemap(c,coast){
  if(db.modernInfo.scoped){
    c.fillStyle='#f0efe4';c.fill(coast.land,'evenodd');
    c.fillStyle='#bad9de';c.fill(coast.water,'evenodd');
    fadeEdges(c)
  }
  c.fillStyle='#f6f3e7';c.fill(coast.mask,'evenodd')
}

// Full colour reaches the Mediterranean islands, southern Türkiye, the
// Caucasus and the full Caspian. Continue up the Ural river and mountains.
// These points set a visual margin, never a statistical boundary.
const atlasContour=[
  [-22,32],[-6,32],[11,32],[25,32],[34,33.6],[36.4,35.6],[39,36.4],
  [42.5,36.5],[44.5,37],[45.5,38.5],[47.6,38.4],[49,36.6],[51,36],
  [54,36.2],[55,38],[55.2,42],[54.8,45],[54,46.6],[52.1,47.5],
  [51.7,49],[52,50.9],[54.8,51.2],[58.7,51.1],[60.1,53.8],
  [61.1,56],[60.5,59],[60.1,61.5],[62,63.4],[64,65.6],[63.2,67.1],
  [58,68.9],[56,70.3],[54,73.6],[46,74],[16,73],[2,71],[-6,64],
  [-8.7,61.5],[-13,58],[-22,44]
].map(([x,lat])=>[x,merc(lat)]);
const contour=new Path2D();
for(let i=0;i<atlasContour.length;i++){
  const [x,y]=atlasContour[i],[nx,ny]=atlasContour[(i+1)%atlasContour.length];
  if(!i){
    const [u,v]=atlasContour.at(-1);
    contour.moveTo((x+u)/2,(y+v)/2)
  }
  contour.quadraticCurveTo(x,y,(x+nx)/2,(y+ny)/2)
}
contour.closePath();
function insideAtlas(x,y){
  return !northAtlantic(x,y)&&!containsPoint(africa,x,y)&&!containsPoint(caspian,x,y)&&
    queryPath.isPointInPath(contour,x,y)
}
const marginBox={x:-29,y:-122,width:100,height:94,scale:12};
let margin;
function mapMargin(){
  if(margin)return margin;
  const canvas=document.createElement('canvas'),{scale,x,y,width,height}=marginBox;
  canvas.width=width*scale;canvas.height=height*scale;
  const c=canvas.getContext('2d');
  c.fillRect(0,0,canvas.width,canvas.height);
  c.scale(scale,scale);c.translate(-x,-y);
  // Feather the outside only, with a smoothstep opacity ramp. Rasterize
  // once at atlas scale, so zooming in cannot allocate a giant blur.
  c.globalCompositeOperation='destination-out';c.lineJoin='round';
  let last=1;
  for(let i=63;i>0;i--){
    const t=i/64,opacity=t*t*(3-2*t);
    c.lineWidth=2*4.8*t;c.globalAlpha=1-opacity/last;
    c.stroke(contour);last=opacity
  }
  c.globalAlpha=1;c.fill(contour);
  // Colour the finished alpha mask once. Repeated blending of an RGB
  // colour leaves a visible band even over uniform open sea.
  c.resetTransform();c.globalCompositeOperation='source-in';
  c.fillStyle=seaInk;c.fillRect(0,0,canvas.width,canvas.height);
  margin=canvas;
  return canvas
}
function nearMapEdge(){
  return db.modernInfo.scoped&&(mapArea.l< -10||mapArea.r>43||mapArea.t<merc(69)||mapArea.b>merc(38))
}
function fadeEdges(c,borders=false){
  if(!nearMapEdge())return;
  c.save();
  if(borders)c.globalCompositeOperation='destination-out';
  const {x,y,width,height}=marginBox;
  c.imageSmoothingEnabled=true;
  c.drawImage(mapMargin(),x,y,width,height);
  c.restore()
}
