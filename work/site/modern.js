// LSIB v11.4 land lines and the matching World Polygons shoreline.
const modernBorderYear=2025;
// Decode once, in blocks with independent bounds. Keep a single display
// tolerance per visible block so a pan need not simplify unchanged lines.
const coastRings=[],shoreLines=[],modernPaths=[],borderLabels=[];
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
      if(rank===4)shoreLines.push(block);
      else if(rank)modernPaths.push(block);
      else blocks.push(block);
      a=Math.min(a,block.a);b=Math.min(b,block.b);c=Math.max(c,block.c);d=Math.max(d,block.d)
    }
    if(!rank)coastRings.push({blocks,a,b,c,d});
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
  const mask=new Path2D(),ink=new Path2D();
  const [l,b,r,t]=dataFrame;
  for(const ring of coastRings){
    if(!visible(ring)||Math.max(ring.c-ring.a,ring.d-ring.b)*coordinateScale<tolerance*2)continue;
    const start=ring.blocks[0].points;
    mask.moveTo(start[0]/coordinateScale,start[1]/coordinateScale);
    for(const f of ring.blocks){
      if(!visible(f)){
        mask.lineTo(f.points[f.to]/coordinateScale,f.points[f.to+1]/coordinateScale);
        continue
      }
      const p=visibleVertices(f,tolerance);
      ink.moveTo(p[0]/coordinateScale,p[1]/coordinateScale);
      for(let i=2;i<p.length;i+=2){
        const x=p[i],y=p[i+1],u=x/coordinateScale,v=y/coordinateScale;
        mask.lineTo(u,v);
        if((x===p[i-2]&&(x===l||x===r))||(y===p[i-1]&&(y===t||y===b)))ink.moveTo(u,v);
        else ink.lineTo(u,v)
      }
    }
    mask.closePath()
  }
  if(db.modernInfo.scoped){
    // The limit is a display mask, never an invented state border.
    const shore=new Path2D();
    for(const f of shoreLines)if(visible(f))appendBoundary(shore,f,tolerance);
    return {mask,ink:shore}
  }
  return {mask,ink}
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
