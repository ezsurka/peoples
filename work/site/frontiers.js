// The modern land cut is available at mixed survey margins and to the
// fixed comparison geography. Keep the original survey alongside it.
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
const dividedByPlace=new Map(),dividedParents=new Set();
function indexDivisions(){
  for(const [id,[old,co,seat,places,encoded]] of Object.entries(db.frontiers.divided||{})){
    const base=outlines.get(old).get(1910);
    const g={...base,co,seat,divided:true,trimmed:true,paths:borderPaths(encoded,id)};
    outlines.set(id,new Map([[base.year,g]]));
    dividedParents.add(old);
    for(const pid of places)dividedByPlace.set(pid,{old,id})
  }
}
function borderOwner(pid,old){
  const piece=dividedByPlace.get(pid);
  return piece&&piece.old===old?piece.id:old
}
function surveyCountry(id){
  return fixedOutlines.get(commonID(fixedID(id)))?.co
}
function wholeSurvey(id,g){
  const variant=db.seamless?.[id];
  // The repaired mesh belongs to the base survey. A later census can
  // reuse the same settlement ID with a completely new polygon.
  if(outlines.has(id)&&comparisonOutline(id)!==g)return g;
  return variant>=0?adjustedShape(id,g,db.refinements.local[id][variant],false):g
}
function sameSurvey(a,b){
  const row=tile=>(tile.parts?.[0]||tile).r;
  const x=row(a),y=row(b);
  if(x[0]!==y[0]||a.outline.source!==b.outline.source||a.outline.year!==b.outline.year)return false;
  return x[2]===y[2]||(surveyForRow.get(x)||surveyRegion(x,false))===(surveyForRow.get(y)||surveyRegion(y,false))
}
// Resolve the complete displayed roster once. Zoom, panning and the
// order of packet downloads must never decide where two editions meet.
function resolveFrontiers(tiles){
  const mixed=new Set(),active=new Map(),divisions=new Set();
  if(!db.surveyContacts)return mixed;
  for(const a of tiles){
    if(!a.outline.paths.length)continue;
    for(const id of drawnCells(a)){
      active.set(id,a);
      const parent=db.frontiers.divided?.[id]?.[0];
      if(parent){
        divisions.add(parent);
        mixed.add(parent);
        mixed.add(id)
      }
    }
  }
  function bank(id){
    const a=active.get(id);
    return a?.outline.co||surveyCountry(id)||(a&&mapTerritory(a))
  }
  for(const [id,contacts] of Object.entries(db.surveyContacts)){
    const a=active.get(id),co=bank(id);
    if(!co)continue;
    // A missing tile can still be between two independent surveys.
    const here=a||active.get(contacts.find(i=>active.has(i)&&bank(i)===co));
    if(!here)continue;
    for(const k of contacts){
      const b=active.get(k);
      if(!b||b===a)continue;
      const other=bank(k);
      if(!other||co===other)continue;
      if(!sameSurvey(here,b)){
        mixed.add(id);
        mixed.add(k)
      }
    }
  }
  function resolve(id,g,t){
    if(g.divided||divisions.has(id)||!g.paths.length)return g;
    if(!db.frontiers.edits[id]&&!db.borderFills?.local[id]&&db.seamless?.[id]==null)return g;
    // Keep an independently enumerated piece. A borrowed survey at a
    // mixed margin can use the border repair. A contemporary grid supplies
    // its own extent, including any parts across a later frontier.
    if(mixed.has(id)&&g.year!==t)return g;
    const raw=outlines.get(id)?.get(g.year);
    return raw&&raw.source===g.source?wholeSurvey(id,raw):g
  }
  for(const a of tiles){
    const g=a.outline;
    if(!g.paths.length)continue;
    if(g.joined){
      const parts=g.joined.map(id=>resolve(id,areaShape(id,a.r),a.r[0]));
      if(parts.flatMap(q=>q.paths).filter(deferShape).length){repeatPlan=true;continue}
      a.outline=mergedOutline(g.joined,parts)
    }else if(!g.localCells){
      a.outline=resolve(geometryID(a),g,a.r[0])
    }
  }
  return mixed
}
function borderShape(id,g){
  const encoded=db.frontiers.edits[id];
  if(!g||!encoded)return g;
  if(outlines.get(id)?.size>1&&comparisonOutline(id).year!==g.year)return g;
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
