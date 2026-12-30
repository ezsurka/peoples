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
