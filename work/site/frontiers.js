// All dates share one modern land cut per source outline. Decode once
// for the renderer, historic unions, hit testing and coverage queries.
const borderShapes=new WeakMap();
function borderPaths(encoded,id){
  if(encoded.paths)return encoded.paths;
  encoded.paths=encoded.map(rings=>typeof rings[0]==='number'?indexedPolygon(rings,id,10):polygon(rings.map(deltas=>{
    const points=new Float64Array(deltas.length);
    let x=0,y=0;
    for(let i=0;i<points.length;i+=2){
      x+=deltas[i];y+=deltas[i+1];points[i]=x/10;points[i+1]=y/10
    }
    return points
  }),id));
  encoded.length=0;
  return encoded.paths
}
// A settlement cut by a frontier may have returns on both banks.
// Only independently reported places get a separate tile.
const dividedByPlace=new Map();
function indexDivisions(){
  for(const [id,[old,co,seat,places,encoded]] of Object.entries(db.frontiers.divided||{})){
    const base=outlines.get(old).get(1910);
    const g={...base,co,seat,divided:true,trimmed:true,paths:borderPaths(encoded,id)};
    outlines.set(id,new Map([[base.year,g]]));
    for(const pid of places)dividedByPlace.set(pid,{old,id})
  }
}
function borderOwner(pid,old){
  const piece=dividedByPlace.get(pid);
  return piece&&piece.old===old?piece.id:old
}
function borderShape(id,g){
  const encoded=db.frontiers.edits[id];
  if(!g||!encoded)return g;
  if(!borderShapes.has(g))borderShapes.set(g,{...g,paths:borderPaths(encoded,id),trimmed:true});
  return borderShapes.get(g)
}
// Some historical gazetteer points fall on the far side of the frontier.
// Reposition only the tile label, keeping census and pie coordinates intact.
function labelPoint(a){
  const g=a.outline,p=g?.labelPlace||a.p;
  if(mapStyle!=='area'||!(g?.trimmed||g?.labelPlace))return p;
  if(g.labelFor===p)return g.labelPoint;
  if(g.paths.some(f=>f.packet!=null&&!packetData.has(f.packet)))return p;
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
