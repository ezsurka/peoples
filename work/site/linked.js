// A historic outline can consist of known local units whose populations
// belong to another statistical series. Show that evidence as a separate
// map layer. It never adds an observation to mapped, tileHistory or totals.
const linkedByDate=new Map(),linkedByArea=new Map(),linkedTiles=new Map(),linkedSeats=new Map();
let linkedIndexed=false;
function indexLinkedTiles(){
  if(linkedIndexed||!db.refinements)return;
  // Only use whole geographic inventories. A partial set of locations
  // cannot explain an otherwise empty polygon. Start with one local cell
  // and test all its peers on exactly the same census date and question.
  for(const [id,g] of fixedOutlines){
    if(!g.editions||nativeCensus(g))continue;
    for(const [t,v] of g.editions){
      const ids=v.tiles;
      if(!ids?.length||db.incomplete?.[id]===t)continue;
      const first=byID.get(ids[0]);
      if(!first)continue;
      for(const row of first[5]){
        if(row[0]!==t)continue;
        const origin=fixedSource(first,row);
        if(!origin||fixedID(origin)===id)continue;
        const question=areaQuestion(row);
        const members=[],owners=new Set();
        for(const k of ids){
          const p=byID.get(k),r=p?.[5].find(r=>r[0]===t&&areaQuestion(r)===question);
          if(!r||municipalReturn(r)||isDistrict(r)||resolvedID(p,r,undefined,false)!==k)break;
          const source=fixedSource(p,r);
          if(!source)break;
          const owner=fixedID(source);
          if(owner===id||fixedOutlines.get(owner)?.co!==g.co)break;
          owners.add(owner);members.push({p,r,owner})
        }
        if(members.length!==ids.length)continue;
        // An independent observation for this measure always wins.
        if([...(historicContributors.get(id)||[])].some(p=>p[5].some(r=>{
          if(r[0]!==t||areaQuestion(r)!==question)return false;
          const k=fixedSource(p,r);
          return k&&fixedID(k)===id
        })))continue;
        const share=landShare(id,members);
        if(!meetsLandMinimum(share))continue;
        const entry={id,t,members,owners,version:v,share};
        addCandidate(linkedByDate,t,entry);
        addCandidate(linkedByArea,id,entry)
      }
    }
  }
  linkedIndexed=true
}
function linkedVisible(entry,asWindow,display){
  const {id,t,members,version}=entry;
  if(!finerBorders)return false;
  const g=fixedOutlines.get(id);
  if(asWindow&&g.editions.get(windowEdition(g.territory,t))!==version)return false;
  for(const {p,r,owner} of members){
    if(choose(p,t,asWindow)!==r)return false;
    if(display){
      const a=tileByID.get(owner);
      if(!a||!(a.parts||[a]).some(q=>q.p===p&&q.r===r))return false
    }
    // A borrowed fine tile can also hold additional villages. Do not
    // show its seat alone as though that were the complete local tally.
    for(const q of localContributors.get(p[6])||[]){
      if(q===p)continue;
      const other=choose(q,t,asWindow);
      if(other&&other[0]===t&&resolvedID(q,other,undefined,false)===p[6])return false
    }
  }
  return true
}
function planLinkedTiles(){
  linkedTiles.clear();linkedSeats.clear();
  if(!historicTiles||!finerBorders||!db.refinements)return;
  indexLinkedTiles();
  for(const date of shownYears())for(const entry of linkedByDate.get(date)||[]){
    const {id,members,owners}=entry;
    const direct=tileByID.get(id);
    // Focusing 1920 in a window that also includes 1930 should show
    // the requested local evidence. Otherwise prefer the actual return.
    if(direct&&(direct.r[0]===date||date!==preferredYear))continue;
    if(!linkedVisible(entry,grouped,true))continue;
    const g=historicOutline(id,date,grouped),p=historicSeat(id,g);
    const parts=members.map(({p,r,owner})=>({p,r,owner,outline:boundaryFor(p,r)}));
    const r=mergeArea(parts);
    const tile={p,r,outline:g,parts,landShare:entry.share,linked:owners,comparisonID:id,lead:r[4][0],value:selectedValue(r),
      edition:grouped?windowEdition(g.territory,date):date};
    linkedTiles.set(id,tile);
    linkedSeats.set(p,tile)
  }
  if(grouped&&preferredYear!=null&&linkedTiles.size){
    const displaced=new Set();
    for(const id of linkedTiles.keys()){
      const prior=tileByID.get(id);
      if(!prior)continue;
      tileByID.delete(id);
      displaced.add(prior);
      for(const q of [prior,...(prior.parts||[])])if(tileByPlace.get(q.p)===prior)tileByPlace.delete(q.p)
    }
    if(displaced.size)mapped=mapped.filter(a=>!displaced.has(a))
  }
}
function linkedHistory(id){
  if(!historicTiles||!finerBorders||!linkedByArea.has(id))return '';
  const dates=new Set();
  for(const entry of linkedByArea.get(id)){
    if(linkedVisible(entry,false,false))dates.add(entry.t)
  }
  if(!dates.size)return '';
  const buttons=[...dates].sort((a,b)=>a-b).map(t=>`<button class="link" data-y="${t}">${t}</button>`).join(' · ');
  return `<details class="incomplete linkedHistory"><summary>Local returns outside the chart (${dates.size})</summary><p class="small">These places were counted in another area. Select a year to inspect the local figures.</p>${buttons}</details>`
}
function reportingTile(tile,p){
  return tileByID.get(tile.parts.find(q=>q.p===p).owner)
}
function linkedNote(tile){
  const labels=[...tile.linked].map(k=>{
    const a=tileByID.get(k);
    return `<button class="link" data-owner="${esc(k)}">${esc(areaName(a))}</button>`
  });
  const units=tile.parts.map(({p,r})=>esc(p[0])+' ('+fmt(r[3])+')').join(' · ');
  const note=tile.comparisonID==='URO21_60026'&&tile.r[0]<=1920?
    'Valea Ierii was counted with Hășdate, and Cerc and Plopi with Finișel. '+anchor(kia+'erd2002/cjetn02.pdf#page=157','Cluj, pp. 157–158')+'. ':
    'This outline has no separate return for this census. ';
  return `<div class="linkedNote"><b><i></i>Local returns · ${tile.r[0]}</b><p>${units}</p>${note}These figures already count toward ${labels.join(' · ')}. The chart excludes them.</div>`
}
