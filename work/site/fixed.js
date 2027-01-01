// Census resolution and comparison geography are independent. A reference
// area retains its identity when a dated edition refines a shared edge.
const fixedOutlines=new Map(),fixedCells=new Map();
function fixedID(id){return db.fixed.owners[id]||id}
// A district spanning several reference areas can have no single owner.
// Recover individually enumerated places only. The district remains the
// reporting footprint for the land minimum and the ordinary Tiles view.
const laterMunicipalities=new WeakMap();
function laterMunicipality(p,r,cell,collect=false){
  const district=db.frontiers.divided?.[cell]?.[0]||cell;
  if(!districtID(district)||isDistrict(r)||!['Settlement','Municipality'].includes(noteBySrc(r[2])))return null;
  const cached=laterMunicipalities.get(r);
  if(cached)return cached.unit;
  const links=db.official.links[p[6]],candidate=db.districtPlaces?.[p[6]]?.[r[2]];
  if(!links&&!candidate)return null;
  let unit,year;
  for(const other of p[5]){
    if(other[0]<=r[0])continue;
    const id=links?.[other[2]]?.[0];
    if(!id)continue;
    if(unit&&unit!==id)return null;
    unit=id;year=Math.min(year??Infinity,other[0])
  }
  const byLocation=!unit&&candidate?.[0]===district;
  if(byLocation){
    unit=candidate[1];year=officialOutlines.get(unit)?.year;
    if(!(year>r[0]))return null
  }
  const g=officialOutlines.get(unit);
  if(!g||!p[6].startsWith(g.co)||!db.fixed.units[historicID(unit,r)])return null;
  const districtShape=surveyShape(cell,r);
  if(collect){
    for(const shape of [g,districtShape])for(const f of shape?.paths||[])deferShape(f);
    return
  }
  const inside=shape=>shape?.paths.some(f=>queryPath.isPointInPath(f.p,p.x,p.y,'evenodd'));
  if(!inside(g)||!inside(districtShape))return null;
  laterMunicipalities.set(r,{unit,year,byLocation});
  return unit
}
function fixedSource(p,r,g=boundaryFor(p,r),cell=localSource(p,r,g)){
  if(r[2]==='hr00'&&!r[8])return null;
  // Resolve a published village by its own identifier. A different point
  // using the same survey polygon can belong to another municipality.
  const member=verifiedMember(p,r);
  if(member&&historicID(cell,r)!==commonID(fixedID(member)))return member;
  if(tileOwner(cell,r))return cell;
  // A point with no national link can also have a competing district
  // across a border. Retain the source district for the comparison,
  // even when the new local layer leaves this point unassigned.
  const parent=!g?.unit&&r[2].startsWith('+HR')&&db.spatial.parents[p[6]];
  const source=parent||sourceID(p,r,g);
  const local=source||db.spatial.targets[p[6]]||p[6];
  const id=fixedID(local);
  if(!db.fixed.units[id])return local===cell?laterMunicipality(p,r,cell):null;
  if(!comparisonOutline(local))return null;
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
    const base=borderShape(id,raw),adjusted=db.fixed.edits[id];
    const common=db.common?.areas[id];
    const g={...base,fixedID:id,components,paths:adjusted?adjusted.map(r=>polygon(r,id)):base.paths};
    if(common){
      const [members,outline,display]=common;
      g.common=true;
      g.components=members;
      if(outline){
        const grid=officialOutlines.get(members[0]);
        g.year=grid.year;g.source=grid.source;g.trimmed=true;
        g.paths=borderPaths(outline,id)
      }
      if(display)g.display={...g,base:g,trimmed:true,paths:borderPaths(display,id)}
    }
    fixedOutlines.set(id,g);
    const seen=new Set();
    const include=cell=>{
      if(seen.has(cell))return;
      seen.add(cell);
      if(!fixedCells.has(cell))fixedCells.set(cell,[]);
      fixedCells.get(cell).push(g)
    };
    for(const f of (g.display||g).paths)cellsIn({l:f.a,r:f.c,t:f.b,b:f.d},include);
    if(nativeCensus(g))indexVintages(g,vintages.get(id),include);
    else indexRefinements(g,include)
  }
  delete db.fixed.edits;delete db.official.unions;
  if(db.refinements){
    indexGroupSurveys();
    indexHistoricLabels();
    applySurveyTransfers();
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
    if(!useReference(g)||tileByID.has(g.fixedID))return;
    for(const f of unreportedOutline(g.fixedID).paths)if(intersects(f)&&!deferShape(f))c.stroke(f.p)
  });
  c.restore()
}
function unreportedAt(lon,y){
  const cell=Math.floor(lon)*1024+Math.floor(y);
  for(const ref of fixedCells.get(cell)||[]){
    const id=ref.fixedID;
    if(!useReference(ref)||tileByID.has(id)||!historicContributors.has(id))continue;
    const g=unreportedOutline(id);
    if(g.paths.some(f=>lon>=f.a&&lon<=f.c&&y>=f.b&&y<=f.d&&!deferShape(f)&&queryPath.isPointInPath(f.p,lon,y,'evenodd'))){
      return {p:historicLabel(g),outline:g,empty:true}
    }
  }
  return null
}
