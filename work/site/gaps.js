// The automatic local map has two kinds of additional land. A documented
// merger changes the footprint of one real census return. Historic shading
// elsewhere is context only and must never enter a local count or chart.
let gapTiles=[];
const mergedShapes=new WeakMap(),remainderPaths=new WeakMap();

// Align coincident edges before boolean operations. Projected units are
// 1/10000 degree. Keep submillimetre detail within safe integer range.
const clipScale=1e8;
function clippingPolygon(f){
  return f.rings.map(ring=>{
    const xy=[];
    for(let i=0;i<ring.length;i+=2)xy.push([Math.round(ring[i]*clipScale),Math.round(ring[i+1]*clipScale)]);
    return xy
  })
}
function mapPolygons(id,polygons){
  return polygons.map(poly=>polygon(poly.map(ring=>ring.flat().map(n=>n/clipScale)),id))
}
function reportingOutline(id,r,base,present){
  if(!officialFirst||!incorporations.has(id))return base;
  const cells=incorporatedCells(id,r[0]).filter(k=>present?.get(k)?.first[0]!==r[0]);
  if(!cells.length)return base;
  const shapes=[base,...cells.map(k=>areaShape(k,r))];
  return mergedOutline([id,...cells],shapes)
}
function mergedOutline(joined,shapes){
  const [base]=shapes;
  const signature=shapes.map(g=>surfaceKey(g.paths)).join('/');
  let variants=mergedShapes.get(base);
  if(!variants)mergedShapes.set(base,variants=new Map());
  if(!variants.has(signature)){
    const union=unionLand(shapes);
    variants.set(signature,{...base,joined,trimmed:shapes.some(g=>g.trimmed),paths:mapPolygons(joined[0],union)})
  }
  return variants.get(signature)
}

// The striped background in ordinary Tiles still requires the measured
// land minimum. Only Historic Tiles can assume whole-area namesake coverage.
function contextReturn(id,t,asWindow){
  const rows=[];
  for(const p of historicContributors.get(id)||[]){
    const r=choose(p,t,asWindow,'historic');
    if(!r)continue;
    const outline=boundaryFor(p,r);
    if(historicID(fixedSource(p,r,outline),r)===id)rows.push({p,r,outline})
  }
  if(!rows.length)return;
  rows.sort((a,b)=>b.r[3]-a.r[3]);
  const [tile]=poolHistoric(areaPlan(rows,true),null,{allowNamesake:false,asWindow});
  if(tile?.r[0]===t)return tile
}
function sameReturn(a,tile){
  return a?.r[0]===tile.r[0]&&areaQuestion(a.r)===areaQuestion(tile.r)
}

// Cut out occupied land, including other surveys and dates in a window.
function occupiedLand(tiles){
  const index=new Map();
  function insert(g){
    for(const f of g.paths)cellsIn({l:f.a,r:f.c,t:f.b,b:f.d},cell=>{
      if(!index.has(cell))index.set(cell,[]);
      index.get(cell).push(f)
    })
  }
  for(const a of tiles)insert(a.outline);
  function nearby(g){
    const hits=new Set();
    for(const f of g.paths)cellsIn({l:f.a,r:f.c,t:f.b,b:f.d},cell=>{
      for(const q of index.get(cell)||[]){
        if(q.a<f.c&&q.c>f.a&&q.b<f.d&&q.d>f.b)hits.add(q)
      }
    });
    return [...hits]
  }
  return {insert,nearby}
}
// Independently rounded intersections can leave a triangle smaller than
// one square of the frontier coordinate grid. Do not assign a second
// area and click target to that residue. This applies only to shading.
function visibleBorderRemainder(f){
  const ring=f.rings[0];
  let twice=0;
  for(let i=2;i<ring.length;i+=2){
    twice+=(ring[i-2]-ring[0])*(ring[i+1]-ring[1])-(ring[i]-ring[0])*(ring[i-1]-ring[1])
  }
  return Math.abs(twice)>=2*(1e4/coordinateScale)**2
}
// Nearly coincident edges in different editions can defeat the sweep at
// absolute Mercator coordinates. Change origin first, then (only on a
// second failure) snap the local copy to 1/1000 of a survey unit.
function overlayLand(operation,polygons){
  const failed=e=>/Unable to (find segment|complete output ring)/.test(e.message);
  try{return operation(...polygons)}catch(e){if(!failed(e))throw e}
  const [x,y]=polygons[0][0][0][0];
  function retry(step){
    const shift=ring=>ring.map(([a,b])=>[Math.round((a-x)/step),Math.round((b-y)/step)]);
    const result=operation(...polygons.map(shape=>shape.map(poly=>poly.map(shift))));
    return result.map(poly=>poly.map(ring=>ring.map(([a,b])=>[a*step+x,b*step+y])))
  }
  try{return retry(1)}catch(e){if(!failed(e))throw e}
  return retry(clipScale/1000)
}
function unionLand(shapes){
  return overlayLand(polygonClipping.union,shapes.map(g=>g.paths.map(clippingPolygon)))
}
function subtractCoveredLand(subject,masks){
  return overlayLand(polygonClipping.difference,[subject,...masks.map(poly=>[poly])])
}
function unoccupiedPaths(g,covered){
  let cache=remainderPaths.get(g.paths);
  if(!cache)remainderPaths.set(g.paths,cache=new Map());
  const signature=covered.map(surfaceKey).sort((a,b)=>a-b).join('/');
  if(!cache.has(signature)){
    // Test in the drawing projection. Most bounding-box neighbours only
    // touch along a shared edge, and do not belong in the subtraction.
    const masks=covered.filter(f=>landIntersection(g,[{paths:[f]}],y=>y)>1e-12);
    const result=subtractCoveredLand(g.paths.map(clippingPolygon),masks.map(clippingPolygon));
    const paths=mapPolygons(g.fixedID,result);
    cache.set(signature,g.trimmed?paths.filter(visibleBorderRemainder):paths)
  }
  return cache.get(signature)
}
// Only an enclosed hole has a boundary supplied entirely by this survey.
// The search rectangle is a rejection test. None of its edges may become
// part of an inferred polygon. Exclude ambiguous seats and occupied land.
function enclosedGap(id,seat,box,neighbors,others){
  if(!neighbors.length)return;
  const inside=(f,p)=>p.x>=f.a&&p.x<=f.c&&p.y>=f.b&&p.y<=f.d&&
    queryPath.isPointInPath(f.p,p.x,p.y,'evenodd');
  if(neighbors.some(f=>inside(f,seat)))return;
  const {l,r,t,b}=box,scale=clipScale*1e4;
  const ring=[[l,t],[l,b],[r,b],[r,t],[l,t]].map(pair=>pair.map(n=>Math.round(n*scale)));
  const empty=subtractCoveredLand([[ring]],neighbors.map(clippingPolygon));
  // Compare integer edges before conversion back to map coordinates.
  // One surrounding polygon with an inner ring can enclose a town too.
  for(const poly of empty){
    if(poly[0].some(([x,y])=>x<=ring[0][0]||x>=ring[2][0]||y<=ring[0][1]||y>=ring[2][1]))continue;
    const [f]=mapPolygons(id,[poly]);
    if(!inside(f,seat))continue;
    if(!others.some(p=>inside(f,p)))return f
  }
}
function surveyGap(g,grid){
  const seat=historicLabel(g);
  if(!seat)return;
  const {x,y}=seat,neighbors=[],others=[],seen=new Set();
  // Search the full indexed neighbourhood, including non-reporting cells.
  const box={l:Math.floor(x)-1,r:Math.floor(x)+2,t:Math.floor(y)-1,b:Math.floor(y)+2};
  cellsIn(box,key=>{
    for(const ref of fixedCells.get(key)||[]){
      if(ref===g||seen.has(ref)||ref.co!==g.co||commonID(ref.fixedID)!==ref.fixedID)continue;
      seen.add(ref);
      const v=drawingVersion(ref,grid.stamp);
      if(v?.source!==grid.source||v.vintage!==grid.year||!v.cells.length){
        const p=historicLabel(ref);
        if(p)others.push(p);
        continue
      }
      const shape=surveyEdition(ref,grid.stamp,v);
      if(shape.localCells)neighbors.push(...shape.paths)
    }
  });
  if(!neighbors.length)return;
  // A point beyond an open edge is not a hole. Keep the query local for
  // both the offline and the on-demand atlas.
  const bounds=g.paths.reduce((v,f)=>({l:Math.min(v.l,f.a),r:Math.max(v.r,f.c),
    t:Math.min(v.t,f.b),b:Math.max(v.b,f.d)}),{l:x,r:x,t:y,b:y});
  const dx=bounds.r-bounds.l,dy=bounds.b-bounds.t;
  box.l=Math.max(box.l,bounds.l-dx);box.r=Math.min(box.r,bounds.r+dx);
  box.t=Math.max(box.t,bounds.t-dy);box.b=Math.min(box.b,bounds.b+dy);
  const near=neighbors.filter(f=>f.c>box.l&&f.a<box.r&&f.b<box.b&&f.d>box.t);
  if(near.filter(deferShape).length){repeatPlan=true;return}
  const f=enclosedGap(g.fixedID,seat,box,near,others);
  if(f)return {...g,base:g,source:grid.source,year:grid.year,paths:[f],inferred:true}
}
function planGaps(local){
  if(!officialFirst||regionalView()||mode!=='c'||!db.refinements)return [];
  initFixed();
  const candidates=[],seen=new Set(),occupied=new Map(local);
  for(const a of local.values())for(const k of a.outline.localCells||[])occupied.set(k,a);
  for(const id of incorporations.keys()){
    const a=local.get(id);
    for(const k of a?.outline.joined||[])occupied.set(k,a)
  }
  // Prefer one census per owner. The active local date selects the dated
  // inventory even if a different historic drawing was selected earlier.
  for(const t of shownYears().sort((a,b)=>dateRank(b)-dateRank(a))){
    for(const ref of compoundEditions.get(t)||[]){
      const id=ref.fixedID,cells=ref.editions.get(t).cells;
      // An active municipality already has its own outline. Disagreement
      // with the older perimeter does not justify another fill for it.
      if(occupied.has(id)||seen.has(id)||!cells.some(k=>occupied.get(k)?.r[0]===t))continue;
      seen.add(id);
      const missing=cells.filter(k=>!occupied.has(k));
      if(!missing.length)continue;
      let tile;
      try{tile=contextReturn(id,t,grouped)}catch(error){
        if(!(error instanceof NeededPacket))throw error;
        missingPackets.add(error.packet);repeatPlan=true;continue
      }
      if(!tile||!cells.some(k=>sameReturn(occupied.get(k),tile)))continue;
      candidates.push({tile,missing})
    }
  }
  if(!candidates.length)return [];
  const land=occupiedLand(local.values()),result=[];
  for(const {tile,missing} of candidates){
    if(tile.grid?.name==='local')continue;
    const ref=fixedOutlines.get(tile.comparisonID);
    const g=tile.grid?.name==='early'?gridOutline(ref,tile.grid):surveyEdition(ref,tile.r[0]);
    if(g.pointOnly||!g.paths.length)continue;
    const masks=land.nearby(g);
    if([...g.paths,...masks].filter(deferShape).length){
      repeatPlan=true;continue
    }
    const paths=unoccupiedPaths(g,masks);
    if(!paths.length)continue;
    const outline={...g,paths};
    result.push({...tile,outline,context:missing});
    land.insert(outline)
  }
  return result
}
