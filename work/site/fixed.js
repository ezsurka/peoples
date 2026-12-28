// Census resolution and comparison geography are independent. A reference
// area retains its identity when a dated edition refines a shared edge.
const fixedOutlines=new Map(),fixedCells=new Map();
function fixedID(id){return db.fixed.owners[id]||id}
function fixedSource(p,r,g=boundaryFor(p,r)){
  // Administrative links (including the commune of a published village)
  // outrank a point that happens to lie in a borrowed historical tile.
  // Never use a neighboring seat for a published county-only observation.
  if(r[2]==='hr00'&&!r[8])return null;
  // A point with no national link can also have a competing district
  // across a border. Retain the source district for the comparison,
  // even when the new local layer leaves this point unassigned.
  const parent=!g?.unit&&r[2].startsWith('+HR')&&db.spatial.parents[p[6]];
  const source=parent||sourceID(p,r,g);
  const local=source||db.spatial.targets[p[6]]||p[6];
  const id=fixedID(local);
  if(!db.fixed.units[id]||!comparisonOutline(local))return null;
  const co=censusTerritory(r);
  const ref=officialOutlines.get(id);
  if(co&&ref?.co&&ref.co!==co)return null;
  return local
}
function initFixed(){
  if(fixedOutlines.size)return;
  for(const [id,[name,x,y,year,co,code,parts]] of Object.entries(db.fixed.extra)){
    const p=[name,'',co,x,y,[],id,''];
    Object.assign(p,{x,y:merc(y),nearby:[]});anchors.set(id,p);
    officialOutlines.set(id,{unit:id,year,co,code,source:co==='LV'?'VZD':'GISCO',
      paths:parts.map(r=>polygon(r,id))})
  }
  delete db.fixed.extra;
  const vintages=prepareVintages();
  for(const [id,components] of Object.entries(db.fixed.units)){
    const raw=officialOutlines.get(id)||swissGeometries.get(id)?.outline||outlines.get(id)?.values().next().value;
    if(!raw)throw Error('Missing reference geometry '+id);
    const base=datedShape(id,raw,2021),adjusted=db.fixed.edits[id];
    const g={...base,fixedID:id,components,paths:adjusted?adjusted.map(r=>polygon(r,id)):base.paths};
    fixedOutlines.set(id,g);
    const seen=new Set();
    const include=cell=>{
      if(seen.has(cell))return;
      seen.add(cell);
      if(!fixedCells.has(cell))fixedCells.set(cell,[]);
      fixedCells.get(cell).push(g)
    };
    for(const f of g.paths)cellsIn({l:f.a,r:f.c,t:f.b,b:f.d},include);
    if(nativeCensus(g))indexVintages(g,vintages.get(id),include);
    else indexRefinements(g,include)
  }
  delete db.fixed.edits;delete db.official.unions;
  if(db.refinements){
    indexHistoricLabels();
    delete db.refinements.areas
  }
}
function eachFixed(v,visit){
  if(v.r-v.l>18){
    for(const g of fixedOutlines.values())visit(g);
    return
  }
  const seen=new Set();
  cellsIn(v,cell=>{
    for(const g of fixedCells.get(cell)||[]){
      if(seen.has(g))continue;
      seen.add(g);visit(g)
    }
  })
}
function drawUnreported(c){
  if(!historicTiles||!$('local').checked)return;
  c.save();
  c.strokeStyle='#756d595c';c.lineWidth=.85/z;
  c.lineCap='round';c.setLineDash([.34/z,2.95/z]);
  eachFixed(mapArea,g=>{
    if(tileByID.has(g.fixedID)||linkedTiles.has(g.fixedID))return;
    for(const f of historicOutline(g.fixedID,year,grouped).paths)if(intersects(f))c.stroke(f.p)
  });
  c.restore()
}
function unreportedAt(lon,y){
  const cell=Math.floor(lon)*1024+Math.floor(y);
  for(const ref of fixedCells.get(cell)||[]){
    const id=ref.fixedID;
    if(tileByID.has(id)||!historicContributors.has(id))continue;
    const g=historicOutline(id,year,grouped);
    if(g.paths.some(f=>lon>=f.a&&lon<=f.c&&y>=f.b&&y<=f.d&&queryPath.isPointInPath(f.p,lon,y,'evenodd'))){
      return {p:historicSeat(id,g),outline:g,empty:true}
    }
  }
  return null
}
