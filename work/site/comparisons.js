// A statistic has one stable geography. A map tile keeps its own geometry,
// color, hover, contributor list and source in every edition.
const comparisonOwner=new Map(),swissGeometries=new Map();
let comparison=null,visibleTile=null;
const thinCoverage=new Set(),comparisonEdges=new Map();
function indexComparisons(){
  for(const id of db.partition.thin)thinCoverage.add(id);
  for(const [unit,group] of Object.entries(db.partition.unions)){
    if(group.swiss){
      officialOutlines.set(unit,{unit,seat:group.seat,source:'Swiss FSO',year:group.swiss,co:'CH',
        partition:group,paths:group.rings.map(rings=>polygon(rings,unit))});
      delete group.rings;
      continue
    }
    const a=officialOutlines.get(group.anchor);
    // Where two historic places acquired a shared modern name, show
    // the distinct period name of the annexed place on the source map.
    const seat=byID.get(group.seat);
    for(const k of group.old){
      const p=byID.get(k);
      if(seat&&p&&p!==seat&&p[0]===seat[0]&&p[1]&&!p[5].some(r=>r[0]>1945))p.censusName=p[1]
    }
    const outline={unit,seat:group.seat,source:a.source,year:a.year,co:a.co,
      code:group.units.map(k=>officialOutlines.get(k).code).join(' + '),partition:group,
      paths:group.rings.map(rings=>polygon(rings,unit))};
    delete group.rings;
    officialOutlines.set(unit,outline)
  }
  for(const [id,parts] of Object.entries(db.partition.clipped)){
    comparisonEdges.set(id,{...comparisonOutline(id),paths:parts.map(rings=>polygon(rings,id))})
  }
  delete db.partition.clipped;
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
  return comparisonEdges.get(id)||officialOutlines.get(id)||swissGeometries.get(id)?.outline||outlines.get(id)?.values().next().value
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
// A historical polygon can extend beyond a contemporary frontier.
// A later census in the neighbouring country cannot supply a missing city.
function censusTerritory(r){
  const s=r[2];
  if(s[0]==='v')return 'RO';
  if(s.startsWith('tksk'))return 'SK';
  if(s.startsWith('tksi'))return 'SI';
  if(s.startsWith('tkva')||s.startsWith('wYV'))return 'RS';
  if(s.startsWith('tkuk'))return 'UA';
  if(['h20','h30','h41','h00','bg','bk','ksh01'].includes(s))return 'HU';
  if(s.startsWith('RC'))return 'RO';
  const country=/^[+w]?(RO|HU|PL|SK|SI|CZ|HR|BA|RS|UA|AT)\d/.exec(s);
  return country?.[1]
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
  const current=tiles.some(a=>a.outline.unit);
  const group=outline.partition;
  const expected=group?(current?group.units:group.old).length:Object.keys(db.comparisons[id]).length;
  const partial=!group?.swiss&&!swissGeometries.has(id)&&tiles.length<expected?expected:0;
  // A single, original record still has its own citation button.
  const direct=parts.length===1&&expected===1&&parts[0].p===p;
  return {p,r,outline,parts:direct?undefined:parts,origins,comparisonID:id,units:tiles.length,partial}
}
function membersOf(a){
  return (a.parts||[a]).map(q=>q.p[6])
}
function missingSeat(a,rows,main,historic){
  if(a.wider)return false;
  const ids=membersOf(a);
  if(ids.includes(main)||ids.includes(historic))return false;
  // A village appearing together with the seat in another year cannot
  // stand for the entire municipality on its own. Check membership, not
  // the change in population. Some gazetteers have no formal seat ID.
  for(const other of rows){
    if(!other.parts||other===a)continue;
    const peers=new Set(membersOf(other));
    if(!peers.has(main)&&!peers.has(historic))continue;
    if(ids.every(k=>peers.has(k)))return true;
    if(!main&&!other.origins&&ids.length>1){
      // Check for a city missing from a return for surrounding villages.
      // An earlier mother-tongue census can confirm the same village IDs.
      if(ids.filter(k=>peers.has(k)).length>ids.length/2)return true
    }
  }
  return false
}
function flagLocalFragments(id,rows,outline){
  const main=outline?.seat;
  if(main){
    for(const a of rows)if(missingSeat(a,rows,main,null))a.fragment=true
  }else if(areaLevel(id)){
    // A district polygon borrowed for a single village is not itself a
    // district return. The original observation stays available on the map.
    for(const a of rows){
      if(!isDistrict(a.r)&&areaCount(a)===1&&a.parts?.[0].p[6]!==id)a.fragment=true
    }
  }
}
function flagFragments(id,rows,outline){
  const core=db.partition.cores[id];
  if(!core){
    if(thinCoverage.has(id))for(const a of rows)if(a.origins)a.fragment=true;
    return
  }
  const [historic,modern]=core;
  const main=officialOutlines.get(modern)?.seat;
  for(const a of rows){
    const units=a.origins?new Set(a.origins.values()):new Set([id]);
    const current=units.has(modern)||outline.partition?.units.some(u=>units.has(u));
    if(!current){
      if(thinCoverage.has(id)||!units.has(historic))a.fragment=true
    }else if(!units.has(modern)||missingSeat(a,rows,main,historic)){
      a.fragment=true
    }
  }
}
function comparisonHistory(id){
  const outline=comparisonOutline(id);
  const seat=byID.get(outline.seat)||swissGeometries.get(id)?.seat||anchorFor(id);
  const ids=[id,...Object.keys(db.comparisons[id])];
  const series=new Map(),rows=[];
  for(const q of groupCandidates(ids))for(const r of q[5]){
    if(austrianView==='district'?localReturn(r):actualDistrict(q,r))continue;
    const co=censusTerritory(r);
    if(co&&outline.co&&co!==outline.co)continue;
    const k=r[0]+'|'+areaQuestion(r);
    if(!series.has(k))series.set(k,[]);
    series.get(k).push({p:q,r,outline:boundaryFor(q,r)})
  }
  for(const batch of series.values()){
    const tiles=areaPlan(batch).filter(a=>comparisonID(a)===id);
    if(tiles.length)rows.push(comparableTile(id,outline,seat,tiles))
  }
  flagFragments(id,rows,outline);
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
  if(direct&&!selectedTile.fragment&&geometryID(direct)===id&&r[0]===direct.r[0]&&areaQuestion(r)===areaQuestion(direct.r)&&
     direct.r[3]===r[3]&&areaCount(direct)===areaCount(selectedTile)){
    selectedTile=direct
  }
}
function comparisonLabel(a){
  const g=comparison.outline;
  if(g.group)return '1992 commune · '+g.group.units.length+' GISCO outlines from 2021';
  if(g.partition?.swiss)return g.partition.units.length+' municipalities · '+g.year+' Swiss FSO comparison outline';
  if(g.partition)return g.partition.units.length+' municipalities · '+g.year+' '+g.source+' comparison outline';
  const ref=g.year?g.year+' '+g.source:'Modern cadastre';
  const proxy=visibleTile?.outline.year===null&&g.year?'Modern cadastre · ':'';
  const units=a.units?(a.partial?a.units+' of '+a.partial:a.units)+' '+(a.units===1&&!a.partial?'tile':'tiles')+' · ':'';
  return proxy+units+ref+' comparison outline'
}
function comparisonMethod(tile){
  if(tile.outline.partition)return 'The outline combines the same municipalities across years. Map colors show the individual returns.';
  if([...tile.origins.values()].some(k=>db.partition.seats[k]))return 'The municipal seat matches by place identifier, name and location. Other tiles use the largest land overlap.';
  return [...tile.origins.values()].some(k=>db.villageRefs.owners[k])?
    'Published village membership takes precedence where both names, the population and three language counts match. Other tiles use the largest land overlap.':
    'Tiles are grouped by largest land overlap.'
}
function comparisonNote(p,tile){
  const id=tile.origins.get(p),pct=db.comparisons[tile.comparisonID][id];
  const source=comparisonOutline(id);
  const ref=db.villageRefs.owners[id];
  const why=ref?'Village confirmed · Varga p. '+ref[3]+' · ':db.partition.seats[id]?'Seat confirmed · ':'';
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
    if(!db.comparisons[id]||Object.keys(db.comparisons[id]).length<2)continue;
    for(const f of comparisonOutline(id).paths)if(intersects(f))c.stroke(f.p)
  }
  c.restore()
}
