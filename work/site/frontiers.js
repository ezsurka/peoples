// Border intersections are calculated in the data build. Decode a changed
// outline once, on demand, and share it across renderer, hit tests and charts.
const datedShapes=new WeakMap();
function borderPaths(version,id){
  if(!version.paths){
    version.paths=version[1].map(rings=>polygon(rings.map(deltas=>{
      const points=new Float64Array(deltas.length);
      let x=0,y=0;
      for(let i=0;i<points.length;i+=2){
        x+=deltas[i];y+=deltas[i+1];points[i]=x/10;points[i+1]=y/10
      }
      return points
    }),id));
    version[1]=null
  }
  return version.paths
}
// A settlement cut by a frontier may have returns on *both* banks.
// Keep separate, dated identities for the independently reported portions.
// Do not give the new portion the seat or history of the original tile.
const dividedByPlace=new Map();
function indexDivisions(){
  for(const [id,[old,co,seat,places,version]] of Object.entries(db.frontiers.divided||{})){
    const base=outlines.get(old).get(1910);
    const g={...base,co,seat,divided:true,trimmed:true,paths:borderPaths(version,id)};
    outlines.set(id,new Map([[base.year,g]]));
    const dates=new Set(version[0]);
    for(const pid of places){
      if(!dividedByPlace.has(pid))dividedByPlace.set(pid,[]);
      dividedByPlace.get(pid).push({old,id,dates})
    }
  }
}
function datedOwner(pid,year,old){
  return dividedByPlace.get(pid)?.find(x=>x.old===old&&x.dates.has(year))?.id||old
}
function datedShape(id,g,t){
  if(!g)return g;
  const key=id;
  const version=db.frontiers.edits[key]?.find(v=>v[0].includes(t));
  if(!version)return g;
  let cache=datedShapes.get(g);
  if(!cache)datedShapes.set(g,cache=new Map());
  if(!cache.has(version)){
    cache.set(version,{...g,paths:borderPaths(version,id),trimmed:true})
  }
  return cache.get(version)
}
// Some historical gazetteer points fall on the far side of the frontier.
// Reposition only the tile label, keeping census and pie coordinates intact.
function labelPoint(a){
  const g=a.outline,p=g?.labelPlace||a.p;
  if(mapStyle!=='area'||!(g?.trimmed||g?.labelPlace))return p;
  if(g.labelFor===p)return g.labelPoint;
  g.labelFor=p;
  if(g.paths.some(f=>queryPath.isPointInPath(f.p,p.x,p.y,'evenodd')))return g.labelPoint=p;
  // Find an interior span on a horizontal line through each polygon. The
  // even-odd pairs exclude holes, just as in the fill and hit test.
  let best=Infinity,point=p;
  for(const f of g.paths){
    const y=(f.b+f.d)*5000,xs=[];
    for(const ring of f.rings){
      for(let i=2;i<ring.length;i+=2){
        const x0=ring[i-2],y0=ring[i-1],x1=ring[i],y1=ring[i+1];
        if((y0>y)!==(y1>y))xs.push(x0+(y-y0)*(x1-x0)/(y1-y0))
      }
    }
    xs.sort((l,r)=>l-r);
    for(let i=1;i<xs.length;i+=2){
      const x=(xs[i]+xs[i-1])/2e4,d=(x-p.x)**2+(y/1e4-p.y)**2;
      if(d<best&&xs[i]>xs[i-1]&&queryPath.isPointInPath(f.p,x,y/1e4,'evenodd')){
        point={x,y:y/1e4};best=d
      }
    }
  }
  return g.labelPoint=point
}
