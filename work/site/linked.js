// Invert the same inventory that draws the detailed outlines. Ownership
// follows the census date even when the user hides the finer borders.
const tileOwners=new Map();
function indexTileOwners(){
  for(const [id,versions] of Object.entries(db.refinements?.areas||{})){
    for(const [dates,source,,cells] of versions){
      if(!source)continue;
      for(const date of dates){
        if(!tileOwners.has(date))tileOwners.set(date,new Map());
        const owners=tileOwners.get(date);
        for(const cell of cells){
          if(owners.has(cell)&&owners.get(cell)!==id)throw Error('Multiple historic areas for '+cell+' in '+date);
          owners.set(cell,id)
        }
      }
    }
  }
}
function tileOwner(cell,r){
  const owner=tileOwners.get(r[0])?.get(cell);
  if(!owner)return;
  // Border cells may have a dated edition only on the opposite side.
  const country=censusTerritory(r);
  if(!country||comparisonOutline(owner)?.co===country)return owner
}
function commonID(id){return db.common?.parents[id]||id}
// A publication may have an extra question at commune level only.
// Keep it out of the point and local tile series, even on the same seat.
const communeUnits=new WeakMap(),communeMeasures=new Map(),referenceOnly=new Set();
function censusSeries(p,historic){
  return historic&&p.historicSeries||p[5]
}
function indexCommuneReturns(){
  for(const [id,rows] of Object.entries(db.communeReturns||{})){
    const p=byID.get(officialOutlines.get(id).seat);
    referenceOnly.add(id);
    for(const r of Object.values(rows)){
      communeUnits.set(r,id);
      if(p[5].some(q=>q[0]===r[0]&&areaQuestion(q)===areaQuestion(r)))continue;
      // These supplemental questions accompany an existing census date.
      if(!p[5].some(q=>q[0]===r[0]))continue;
      addCandidate(communeMeasures,r[0],r[1]);
      (p.historicSeries??=[...p[5]]).push(r)
    }
    p.historicSeries?.sort((a,b)=>a[0]-b[0]||areaPriority(a)-areaPriority(b))
  }
}
function verifiedMember(p,r){
  if(!officialFirst||db.chapter)return;
  if(communeUnits.has(r))return communeUnits.get(r);
  const key=p[6],link=db.official.links[key]?.[r[2]];
  if(link&&link[0].startsWith('URO')&&['SIRUTA','parent'].includes(link[1])&&
     db.fixed.units[fixedID(link[0])]&&r[2]!=='RC1956')return link[0];
  // The checked Varga roster also identifies GISta villages by their
  // 1910 return. Do not apply it to a different border point or commune.
  if(['h80','h90','h00','h10'].includes(r[2]))return db.villageRefs.owners[key]?.[0]
}
function historicID(k,r){
  // Without a return the caller is still choosing the local inventory.
  return r?commonID(tileOwner(k,r)||fixedID(k)):fixedID(k)
}
function namesakeMatch(owner,id){
  const match=db.refinements?.namesakes?.[id];
  return match&&match[0]===owner?match:null
}
function tileOverlap(owner,id){
  const ref=db.villageRefs?.owners?.[id];
  return namesakeMatch(owner,id)?.[2]??db.comparisons[owner]?.[id]??(ref&&ref[4]===owner?ref[5]:undefined)
}
