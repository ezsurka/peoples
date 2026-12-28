// The crosswalk assigns one geographic owner to each underlying tile.
const swissGeometries=new Map();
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
}
function geometryID(tile){
  return tile.outline.unit||tile.outline.shape||tile.outline.paths[0].match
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
  // The Kingdom's 1900 settlement register extends into present-day
  // Austria, Croatia and Poland. It has no single modern country code.
  if(['h20','h30','bg','bk','ksh01'].includes(s))return 'HU';
  if(s.startsWith('RC'))return 'RO';
  const country=/^[+w]?(RO|HU|PL|SK|SI|CZ|HR|BA|RS|UA|AT)\d/.exec(s);
  return country?.[1]
}
// An area owns entire constituent polygons. The wider published commune
// wins over each of its later subdivisions in every year.
const historicOwners=new Map(),historicMembers=new Map(),mergedShapes=new Map();
const historicID=k=>historicOwners.get(k)||k;
function indexHistoricAreas(){
  for(const [id,members] of Object.entries(db.comparisons)){
    for(const k of Object.keys(members))historicOwners.set(k,id)
  }
  for(const [seat,group] of Object.entries(db.communes)){
    const id='RO56_'+seat;
    for(const u of group.units)historicOwners.set(u,id);
    for(const k of Object.keys(group.villages))if(outlines.has(k))historicOwners.set(k,id)
  }
  // Split municipalities can also be children of an earlier joint unit.
  // Assign each original tile once, including the full 1956 returns.
  for(const [k,id] of historicOwners){
    if(widerByUnit.has(id))historicOwners.set(k,widerByUnit.get(id).unit)
  }
  for(const [k,id] of historicOwners)addCandidate(historicMembers,id,k)
}
function historicSeat(id,g){
  return byID.get(g.seat)||swissGeometries.get(id)?.seat||anchorFor(id)
}
function historicLayers(id,g){
  if(g.partition?.swiss||swissGeometries.has(id))return null;
  const modern=g.group?.units||g.partition?.units||[id];
  const early=[...(historicMembers.get(id)||[])].filter(k=>!modern.includes(k));
  return {modern,early}
}
// Keep each fill/hit polygon intact. Only the outside of the combined
// footprint gets an inked line. Edges shared by two polygons cancel.
function exterior(g){
  if(!g.composite)return null;
  if(g.border)return g.border;
  const edges=new Map();
  for(const f of g.paths)for(const ring of f.rings){
    let x=ring.at(-2),y=ring.at(-1);
    for(let i=0;i<ring.length;i+=2){
      const u=ring[i],v=ring[i+1];
      if(x===u&&y===v)continue;
      const key=x<u||x===u&&y<v?[x,y,u,v].join(','):[u,v,x,y].join(',');
      if(!edges.delete(key))edges.set(key,[x,y,u,v,f]);
      x=u;y=v
    }
  }
  const path=new Path2D();
  // GISta simplified adjacent rings independently. An interior line
  // can therefore have slightly different endpoints on the two sides.
  // Check the two sides of each remaining segment without moving any
  // observation, polygon vertex or hit target.
  for(const [x,y,u,v,own] of edges.values()){
    if(g.source==='GISta'&&g.paths.length>1){
      const mx=(x+u)/2e4,my=(y+v)/2e4;
      const d=Math.hypot(u-x,v-y);
      const offset=Math.min(8,d/3)/1e4,dx=offset*(y-v)/d,dy=offset*(u-x)/d;
      if(g.paths.some(f=>f!==own&&f.a-offset<mx&&f.c+offset>mx&&f.b-offset<my&&f.d+offset>my&&
        (queryPath.isPointInPath(f.p,mx+dx,my+dy,'evenodd')||queryPath.isPointInPath(f.p,mx-dx,my-dy,'evenodd'))))continue
    }
    path.moveTo(x/1e4,y/1e4);path.lineTo(u/1e4,v/1e4)
  }
  return g.border=path
}
function combinedShape(id,base,keys){
  if(!keys.length)return base;
  const sorted=[...keys].sort(),cacheKey=id+'|'+sorted.join('|');
  let g=mergedShapes.get(cacheKey);
  if(g)return g;
  const pieces=sorted.map(comparisonOutline);
  if(pieces.some(q=>!q))return base;
  const {source,year}=pieces[0];
  g={...base,unit:id,source,year,composite:sorted,base,
    paths:pieces.flatMap(q=>q.paths)};
  mergedShapes.set(cacheKey,g);
  return g
}
function historicShape(id,base,keys,layers){
  if(!layers){
    // Swiss geometries are dated. Use only this census's edition.
    return keys.includes(id)?base:combinedShape(id,base,keys)
  }
  const {modern,early}=layers;
  // A later city often reports once for several former settlements.
  // Ownership comes from the full regional crosswalk, never from which
  // components happen to have their own row in the selected year.
  if(keys.every(k=>early.includes(k)))return combinedShape(id,base,early);
  // A coarser native return may still use the combined outline. Use
  // a common fine reference throughout the matching regional inventory.
  const region=unitsByRegion.get(regionsByUnit.get(modern[0]));
  if(early.length&&region&&region.early.size>=region.local.size&&
     !thinCoverage.has(id)&&early.every(k=>regionsByUnit.get(k)===regionsByUnit.get(modern[0]))){
    return combinedShape(id,base,early)
  }
  return base
}
function comparableTile(id,tiles){
  const base=comparisonOutline(id);
  const p=historicSeat(id,base),layers=historicLayers(id,base);
  const whole=tiles.find(a=>geometryID(a)===id);
  if(whole)tiles=[whole];
  const keys=tiles.map(geometryID);
  const outline=datedComparison(id,historicShape(id,base,keys,layers),tiles[0].r[0]);
  if(whole){
    const parts=whole.parts||(p!==whole.p?[whole]:undefined);
    return {...whole,p,parts,outline,comparisonID:id}
  }
  const parts=[],origins=new Map();
  for(const a of tiles){
    for(const entry of a.parts||[a]){
      if(origins.has(entry.p))continue;
      origins.set(entry.p,geometryID(a));parts.push(entry)
    }
  }
  const r=mergeArea(parts);
  const modern=layers&&keys.some(k=>layers.modern.includes(k));
  const expected=layers?(modern?layers.modern:layers.early).length:0;
  // Varga explicitly records both suburban annexations at Oradea by
  // 1956. The published city return covers the three linked settlements.
  const unified=id==='URO21_26564'&&r[0]>=1956&&origins.has(p);
  const partial=!unified&&tiles.length<expected?expected:0;
  return {p,r,outline,parts,origins,comparisonID:id,units:tiles.length,partial,
    wider:!!base.group,lead:r[4][0],value:selectedValue(r)}
}
function poolHistoric(tiles){
  const groups=new Map(),output=[];
  for(const a of tiles){
    const k=geometryID(a),id=historicID(k);
    if(!historicMembers.has(id)){output.push(a);continue}
    const country=censusTerritory(a.r),base=comparisonOutline(id);
    if(country&&base.co&&country!==base.co)continue;
    const prior=groups.get(id),r=a.r;
    if(prior){
      const other=prior[0].r;
      if(r[0]<other[0])continue;
      if(r[0]===other[0]){
        if(areaQuestion(other)===areaQuestion(r)){prior.push(a);continue}
        if(areaPriority(other)<=areaPriority(r))continue
      }
    }
    groups.set(id,[a])
  }
  for(const [id,items] of groups)output.push(comparableTile(id,items));
  return output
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
  const main=outline?.seat||byID.get(id)?.[6];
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
      if(thinCoverage.has(id)||!units.has(historic)||missingSeat(a,rows,main,historic))a.fragment=true
    }else if(!units.has(modern)||missingSeat(a,rows,main,historic)){
      a.fragment=true
    }
  }
}
// Pin the polygon identity on click. Equal names, shared seats and nearby
// coordinates are insufficient to join two different local geometries.
function tileHistory(id,seed,historic){
  const outline=historic?comparisonOutline(id):seed.outline;
  const seat=historic?historicSeat(id,outline):seed.p;
  const series=new Map(),rows=[];
  const candidates=officialFirst?(historic?historicContributors:localContributors).get(id):
    groupCandidates([id,seed.p[6]]);
  for(const q of candidates||[])for(const r of q[5]){
    if(austrianView==='district'?localReturn(r):actualDistrict(q,r))continue;
    const g=boundaryFor(q,r);
    if(officialFirst){
      const k=resolvedID(q,r,g);
      if((historic?historicID(k):k)!==id)continue
    }
    const key=r[0]+'|'+areaQuestion(r);
    if(!series.has(key))series.set(key,[]);
    series.get(key).push({p:q,r,outline:g})
  }
  for(const batch of series.values()){
    const local=areaPlan(batch);
    const item=(historic?poolHistoric(local):local).find(a=>geometryID(a)===id);
    if(item)rows.push(item)
  }
  if(historic&&historicMembers.has(id))flagFragments(id,rows,outline);
  else if(officialFirst)flagLocalFragments(id,rows,outline);
  rows.sort((a,b)=>a.r[0]-b.r[0]||areaPriority(a.r)-areaPriority(b.r));
  const profile=Object.assign([...seat],{x:seat.x,y:seat.y,nearby:[],areas:new Map(rows.map(a=>[a.r,a]))});
  profile[5]=rows.map(a=>a.r);
  return {id,outline,profile,selected,austrianView,historic,officialFirst}
}
function syncTile(){
  selectedTile=visibleTile=null;
  if(mapStyle!=='area'||!selected){comparison=null;return}
  if(comparison?.selected!==selected||comparison?.austrianView!==austrianView||
     comparison?.historic!==historicTiles||comparison?.officialFirst!==officialFirst)comparison=null;
  if(!comparison){
    const first=tileByPlace.get(selected)||tileByID.get(selected[6]);
    if(!first)return;
    comparison=tileHistory(geometryID(first),first,historicTiles)
  }
  const {id,profile}=comparison;
  const direct=tileByID.get(id);
  if(!direct)return;
  visibleTile=selectedTile=direct;
  const row=profile[5].find(r=>r[0]===direct.r[0]&&areaQuestion(r)===areaQuestion(direct.r));
  const item=profile.areas.get(row);
  if(item?.fragment)direct.fragment=true
}
function comparisonLabel(a){
  const g=a.outline;
  const ref=g.year?g.year+' '+g.source:'Modern cadastre';
  if(g.composite){
    const n=g.composite.length;
    return (n>1?n+' combined tiles · ':'')+ref+' outline'
  }
  if(g.group)return '1956 commune · '+g.group.units.length+' municipalities';
  if(g.partition)return g.partition.units.length+' municipalities · '+ref;
  return ref+' outline'
}
function comparisonMethod(tile){
  if(tile.outline.partition)return 'The historic area combines the same municipalities across years.';
  if([...tile.origins.values()].some(k=>db.partition.seats[k]))return 'The municipal seat matches by place identifier, name and location. Other tiles use the largest land overlap.';
  return [...tile.origins.values()].some(k=>db.villageRefs.owners[k])?
    'Published village membership takes precedence where names, population and three language counts match. Other tiles use the largest land overlap.':
    'Tiles are grouped by largest land overlap.'
}
function comparisonNote(p,tile){
  const id=tile.origins.get(p),pct=db.comparisons[tile.comparisonID]?.[id];
  const source=comparisonOutline(id);
  const ref=db.villageRefs.owners[id];
  const why=ref?'Village confirmed · Varga p. '+ref[3]+' · ':db.partition.seats[id]?'Seat confirmed · ':'';
  return why+(source.year?source.year+' ':'')+source.source+(pct==null?'':' · '+pct+'% of tile inside reference area')
}
