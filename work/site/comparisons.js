// A statistic has one stable geography. A map tile keeps its own geometry,
// color, hover, contributor list and source in every edition.
const comparisonOwner=new Map(),swissGeometries=new Map();
let comparison=null,visibleTile=null;
function indexComparisons(){
  for(const [id,children] of Object.entries(db.comparisons)){
    for(const k of Object.keys(children))comparisonOwner.set(k,id)
  }
}
function geometryID(tile){
  return tile.outline.unit||tile.outline.shape||tile.outline.paths[0].match
}
function comparisonID(tile){
  if(!officialFirst&&!tile.p.swiss)return;
  if(tile.outline.group)return tile.outline.unit;
  const k=geometryID(tile);
  return comparisonOwner.get(k)||(db.comparisons[k]?k:undefined)
}
function comparisonOutline(id){
  return officialOutlines.get(id)||swissGeometries.get(id)?.outline||outlines.get(id)?.values().next().value
}
function groupCandidates(ids){
  const pool=new Set();
  for(const id of ids){
    const swiss=swissGeometries.get(id);
    if(swiss){for(const p of swiss.places)pool.add(p);continue}
    const p=byID.get(id);
    if(p)pool.add(p);
    for(const q of families.get(id)||[])pool.add(q);
    // Include the other points in the same historical district so that the
    // resolution rule sees the same alternatives as it sees on the map.
    for(const parent of familyOf.get(id)||[]){
      if(!officialOutlines.has(parent))for(const q of families.get(parent))pool.add(q)
    }
  }
  return pool
}
function comparableTile(id,outline,p,tiles){
  const whole=tiles.find(a=>geometryID(a)===id);
  if(whole)return whole;
  const parts=[],origins=new Map();
  for(const a of tiles){
    for(const entry of a.parts||[a]){
      if(origins.has(entry.p))continue;
      origins.set(entry.p,geometryID(a));parts.push(entry)
    }
  }
  const r=mergeArea(parts);
  const expected=Object.keys(db.comparisons[id]).length;
  return {p,r,outline,parts,origins,comparisonID:id,units:tiles.length,
    partial:!swissGeometries.has(id)&&tiles.length<expected?expected:0}
}
function comparisonHistory(id){
  const outline=comparisonOutline(id);
  const seat=byID.get(outline.seat)||swissGeometries.get(id)?.seat||anchorFor(id);
  const ids=[id,...Object.keys(db.comparisons[id])];
  const series=new Map(),rows=[];
  for(const q of groupCandidates(ids))for(const r of q[5]){
    if(austrianView==='district'?localReturn(r):actualDistrict(q,r))continue;
    const k=r[0]+'|'+areaQuestion(r);
    if(!series.has(k))series.set(k,[]);
    series.get(k).push({p:q,r,outline:boundaryFor(q,r)})
  }
  for(const batch of series.values()){
    const tiles=areaPlan(batch).filter(a=>comparisonID(a)===id);
    if(tiles.length)rows.push(comparableTile(id,outline,seat,tiles))
  }
  rows.sort((a,b)=>a.r[0]-b.r[0]||areaPriority(a.r)-areaPriority(b.r));
  const profile=Object.assign([...seat],{x:seat.x,y:seat.y,nearby:[],areas:new Map(rows.map(a=>[a.r,a]))});
  profile[5]=rows.map(a=>a.r);
  return {id,outline,profile,selected,austrianView}
}
function syncTile(){
  visibleTile=mapStyle==='area'&&selected?(tileByPlace.get(selected)||tileByID.get(selected[6])):null;
  selectedTile=visibleTile;
  if(mapStyle!=='area'||!selected||!officialFirst&&!selected.swiss){comparison=null;return}
  // The chosen village may disappear in a merger, or belong to a different
  // same-named unit in a later year. Keep the chosen footprint until a click.
  if(comparison?.selected!==selected||comparison?.austrianView!==austrianView)comparison=null;
  const wider=widerByVillage.get(selected[6])||widerByUnit.get(comparison?.id);
  if(wider&&tileByID.has(wider.unit)){
    visibleTile=tileByID.get(wider.unit);
    if(comparison?.id!==wider.unit)comparison=widerHistory(wider)
  }
  if(!comparison&&visibleTile){
    const id=comparisonID(visibleTile);
    if(id)comparison=visibleTile.outline.group?widerHistory(visibleTile.outline):comparisonHistory(id)
  }
  if(!comparison)return;
  const {id,profile}=comparison,r=choose(profile,year);
  if(!comparison.outline.group&&visibleTile&&comparisonID(visibleTile)!==id)visibleTile=null;
  selectedTile=profile.areas.get(r)||null;
  if(!selectedTile)return;
  // Leave the map's own object untouched. A current whole-unit return already
  // has exactly the right counts and can be used directly, including its notes.
  const direct=tileByID.get(id)||visibleTile;
  if(direct&&geometryID(direct)===id&&r[0]===direct.r[0]&&areaQuestion(r)===areaQuestion(direct.r)&&
     direct.r[3]===r[3]&&areaCount(direct)===areaCount(selectedTile)){
    selectedTile=direct
  }
}
function comparisonLabel(a){
  const g=comparison.outline;
  if(g.group)return '1992 commune · '+g.group.units.length+' GISCO outlines from 2021';
  const ref=g.year?g.year+' '+g.source:'Modern cadastre';
  const proxy=visibleTile?.outline.year===null&&g.year?'Modern cadastre · ':'';
  const units=a.units?(a.partial?a.units+' of '+a.partial:a.units)+' '+(a.units===1&&!a.partial?'tile':'tiles')+' · ':'';
  return proxy+units+ref+' comparison outline'
}
function comparisonMethod(tile){
  return [...tile.origins.values()].some(k=>db.villageRefs.owners[k])?
    'Published village membership takes precedence where both names, the population and three language counts match. Other tiles use the largest land overlap.':
    'Tiles are grouped by largest land overlap.'
}
function comparisonNote(p,tile){
  const id=tile.origins.get(p),pct=db.comparisons[tile.comparisonID][id];
  const source=comparisonOutline(id);
  const ref=db.villageRefs.owners[id];
  const why=ref?'Village confirmed · Varga p. '+ref[3]+' · ':'';
  return why+(source.year?source.year+' ':'')+source.source+' · '+pct+'% of tile inside outline'
}
function markComparisons(c){
  if(z<410||!$('local').checked)return;
  const shown=new Set();
  c.save();
  c.setLineDash([]);c.lineWidth=1.1/z;c.strokeStyle='#16494984';
  for(const {a} of areaHits){
    const id=comparisonID(a);
    if(!id||shown.has(id)||geometryID(a)===id)continue;
    shown.add(id);
    if(Object.keys(db.comparisons[id]).length<2)continue;
    for(const f of comparisonOutline(id).paths)if(intersects(f))c.stroke(f.p)
  }
  c.restore()
}
