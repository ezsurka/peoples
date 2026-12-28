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
  const signature=shapes.map(g=>surfaceKey(g.paths)).join('/');
  let variants=mergedShapes.get(base);
  if(!variants)mergedShapes.set(base,variants=new Map());
  if(!variants.has(signature)){
    const union=polygonClipping.union(...shapes.map(g=>g.paths.map(clippingPolygon)));
    variants.set(signature,{...base,joined:[id,...cells],paths:mapPolygons(id,union)})
  }
  return variants.get(signature)
}

// Recover the Historic Tiles result for this census and question. A fragment
// that fails the land test cannot make itself eligible by filling its gaps.
function contextReturn(id,t,asWindow){
  const rows=[];
  for(const p of historicContributors.get(id)||[]){
    const r=choose(p,t,asWindow,'historic');
    if(!r)continue;
    const outline=boundaryFor(p,r);
    if(fixedID(fixedSource(p,r,outline))===id)rows.push({p,r,outline})
  }
  if(!rows.length)return;
  rows.sort((a,b)=>b.r[3]-a.r[3]);
  const [tile]=poolHistoric(areaPlan(rows,true));
  if(tile?.r[0]===t)return tile
}
function sameReturn(a,tile){
  return a?.r[0]===tile.r[0]&&areaQuestion(a.r)===areaQuestion(tile.r)
}

// Check the actual shapes, not just the statistical crosswalk. E.g. Bodrogu
// Vechi counts toward Pecica but lies in Arad's dissolved GISta outline.
// Also cut out other surveys and dates that coexist in a grouped window.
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
function unoccupiedPaths(g,covered){
  let cache=remainderPaths.get(g.paths);
  if(!cache)remainderPaths.set(g.paths,cache=new Map());
  const signature=covered.map(surfaceKey).sort((a,b)=>a-b).join('/');
  if(!cache.has(signature)){
    // Test in the drawing projection. Most bounding-box neighbours only
    // touch along a shared edge, and do not belong in the subtraction.
    const masks=covered.filter(f=>landIntersection(g,[{paths:[f]}],y=>y)>1e-12);
    const result=polygonClipping.difference(g.paths.map(clippingPolygon),...masks.map(clippingPolygon));
    cache.set(signature,mapPolygons(g.fixedID,result))
  }
  return cache.get(signature)
}
function planGaps(){
  if(!officialFirst||historicTiles||regionalView()||mode!=='c'||!db.refinements)return [];
  initFixed();
  const candidates=[],seen=new Set(),occupied=new Map(tileByID);
  for(const id of incorporations.keys()){
    const a=tileByID.get(id);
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
      const tile=contextReturn(id,t,grouped);
      if(!tile||!cells.some(k=>sameReturn(occupied.get(k),tile)))continue;
      candidates.push({tile,missing})
    }
  }
  if(!candidates.length)return [];
  const land=occupiedLand(tileByID.values()),result=[];
  for(const {tile,missing} of candidates){
    const g=historicOutline(tile.comparisonID,tile.r[0],false,true);
    const paths=unoccupiedPaths(g,land.nearby(g));
    if(!paths.length)continue;
    const outline={...g,paths};
    result.push({...tile,outline,context:missing});
    land.insert(outline)
  }
  return result
}
