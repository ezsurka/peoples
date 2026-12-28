// Index the locations and the actual outlines separately. A place can move
// between censuses and a viewport can be entirely inside a large polygon.
const pointCells=new Map(),outlineCells=new Map();
let visibleYears=[],coverageKey='',timelineIndex=-1;
function cellsIn(rect,visit){
  for(let i=Math.floor(rect.l);i<=rect.r;i++)
    for(let j=Math.floor(rect.t);j<=rect.b;j++)visit(i*1024+j)
}
function indexCoverage(){
  function add(index,cell,value){
    if(!index.has(cell))index.set(cell,[]);
    index.get(cell).push(value)
  }
  for(const p of places){
    if(p.swiss){
      for(const r of p[5]){
        const [x,y]=db.swiss[r[7]];
        add(pointCells,Math.floor(x)*1024+Math.floor(merc(y)),p)
      }
    }else add(pointCells,Math.floor(p.x)*1024+Math.floor(p.y),p)
  }
  for(const [id,dates] of outlines)for(const g of dates.values()){
    const fills=db.borderFills?.local[id],entry={id,g,fills},seen=new Set();
    const include=cell=>{
      if(!seen.has(cell)){seen.add(cell);add(outlineCells,cell,entry)}
    };
    for(const f of g.paths)cellsIn({l:f.a,r:f.c,t:f.b,b:f.d},include);
    for(const [,,[l,t,r,b]] of fills||[])cellsIn({l:l/1e4,t:t/1e4,r:r/1e4,b:b/1e4},include)
  }
}
function inFrame(x,y,v){return x>=v.l&&x<=v.r&&y>=v.t&&y<=v.b}
function touchesFrame(f,v){
  if(f.a>=v.r||f.c<=v.l||f.b>=v.b||f.d<=v.t)return false;
  if(f.a>=v.l&&f.c<=v.r&&f.b>=v.t&&f.d<=v.b)return true;
  if(queryPath.isPointInPath(f.p,(v.l+v.r)/2,(v.t+v.b)/2,'evenodd'))return true;
  // A corner of the bounding box alone is insufficient. Clip each edge
  // against the visible rectangle, including shorelines of interior holes.
  const l=v.l*1e4,r=v.r*1e4,t=v.t*1e4,b=v.b*1e4;
  for(const raw of f.rings){
    const ring=surveyRing(raw);
    let x=ring[0],y=ring[1];
    for(let i=2;i<ring.length;i+=2){
      const u=ring[i],w=ring[i+1];
      if(!(x<l&&u<l||x>r&&u>r||y<t&&w<t||y>b&&w>b)){
        if(x===u||y===w)return true;
        const x1=(l-x)/(u-x),x2=(r-x)/(u-x),y1=(t-y)/(w-y),y2=(b-y)/(w-y);
        if(Math.max(0,Math.min(x1,x2),Math.min(y1,y2))<=
           Math.min(1,Math.max(x1,x2),Math.max(y1,y2)))return true
      }
      x=u;y=w
    }
  }
  return false
}
function censusCoverage(v){
  const yearsHere=new Set(),windows=new Map(),seen=new Set(),visible=new Map();
  const areas=mapStyle==='area';
  function touches(g){
    if(!g)return false;
    if(!visible.has(g))visible.set(g,g.paths.some(f=>touchesFrame(f,v)));
    return visible.get(g)
  }
  const seenGroups=new Map();
  // For an automatic tile lookup use precisely the same regional selection
  // as the map. Only resolve a family once for each window in this viewport.
  function visibleGroup(id,t,asWindow){
    const key=id+'|'+(asWindow?'w'+firstYear(t):t);
    if(seenGroups.has(key))return seenGroups.get(key);
    const members=new Set((historicTiles?historicContributors:localContributors).get(id));
    if(!historicTiles)for(const k of historicMembers.get(id)||[])for(const p of localContributors.get(k)||[])members.add(p);
    const rows=[];
    for(const p of members||[]){
      const r=choose(p,t,asWindow);
      if(!r)continue;
      const outline=boundaryFor(p,r),local=resolvedID(p,r,outline);
      if(local&&historicID(local,historicTiles&&r)===id)rows.push({p,r,outline})
    }
    const parts=areaPlan(rows);
    const tiles=asWindow?latestTiles(parts):parts;
    const result=historicTiles?poolHistoric(tiles,asWindow?t:null):tiles;
    seenGroups.set(key,result);
    return result
  }
  // For a nested area its other contributors can lie outside the viewport.
  // Consult the full family only when the two outlines give different answers.
  function visibleUnit(p,r,asWindow){
    if(!areas){
      if(!p.swiss)return inFrame(p.x,p.y,v);
      const [x,y]=db.swiss[r[7]];
      return inFrame(x,merc(y),v)
    }
    const g=boundaryFor(p,r);
    if(officialFirst){
      const k=resolvedID(p,r,g);
      if(!k)return false;
      const id=historicID(k,historicTiles&&r);
      if(historicTiles){
        if(!touches(historicOutline(id,r[0],asWindow)))return false;
        return visibleGroup(id,r[0],asWindow).some(a=>geometryID(a)===id&&touches(a.outline))
      }
      if(historicMembers.has(id)&&asWindow)return visibleGroup(id,r[0],true).some(a=>touches(a.outline));
      return touches(reportingOutline(k,r,areaShape(k,r)))
    }
    if(g?.unit||g?.shape)return touches(datedShape(g.unit||g.shape,g,r[0]));
    const a=placement(p,r,g);
    if(!a)return false;
    const fine=touches(areaShape(a.fine,r));
    if(!a.parent)return fine;
    const outer=touches(areaShape(a.parent,r));
    if(outer===fine)return fine;
    const multiple=families.get(a.parent).some(q=>{
      if(q===p)return false;
      const row=choose(q,r[0],asWindow);
      return row&&placement(q,row,boundaryFor(q,row))?.visit===a.parent
    });
    return multiple?fine:outer
  }
  function visit(p){
    if(!p||seen.has(p))return;
    seen.add(p);
    for(const r of p[5]){
      const t=r[0],lo=firstYear(t);
      if(yearsHere.has(t)&&(!grouped||windows.has(lo)))continue;
      if(!eligible(p,r))continue;
      if(!yearsHere.has(t)&&visibleUnit(p,r,false))yearsHere.add(t);
      if(!grouped||windows.has(lo))continue;
      const chosen=choose(p,t,true);
      if(chosen&&visibleUnit(p,chosen,true))windows.set(lo,chosen[0])
    }
  }
  if(historicTiles){
    eachFixed(v,g=>{
      const id=g.fixedID;
      if(!g.editions&&!touches(g))return;
      for(const q of historicContributors.get(id)||[])visit(q);
    })
  }
  const visited=new Set();
  if(!historicTiles)cellsIn(v,cell=>{
    if(!areas){
      for(const p of pointCells.get(cell)||[])visit(p);
      return
    }
    for(const entry of outlineCells.get(cell)||[]){
      if(!officialFirst&&entry.g.unit||visited.has(entry))continue;
      visited.add(entry);
      // A viewport can be entirely inside the restored strip. The
      // date-specific polygon still has to pass visibleUnit above.
      if(!touches(entry.g)&&!entry.fills?.some(([,,[l,t,r,b]])=>
        l<v.r*1e4&&r>v.l*1e4&&t<v.b*1e4&&b>v.t*1e4))continue;
      if(officialFirst){
        const id=historicID(entry.g.shape||entry.id);
        if(visited.has(id))continue;
        visited.add(id);
        for(const q of localContributors.get(id)||[])visit(q);
        for(const k of historicMembers.get(id)||[])for(const q of localContributors.get(k)||[])visit(q);
        continue
      }
      visit(byID.get(entry.id));
      for(const k of familyOf.get(entry.id)||[]){
        if(!officialFirst&&officialOutlines.has(k)||visited.has(k))continue;
        visited.add(k);
        for(const q of families.get(k))visit(q)
      }
    }
  });
  // The entire viewport can lie inside the unreported part of a dated
  // outline. Its source and all of the reporting seats may be off screen.
  if(areas&&!historicTiles&&officialFirst&&db.refinements){
    function showsContext(g,t,asWindow){
      const tile=contextReturn(g.fixedID,t,asWindow);
      if(!tile||visibleGroup(g.fixedID,t,asWindow).some(a=>geometryID(a)===g.fixedID))return false;
      return g.editions.get(t).cells.some(k=>visibleGroup(historicID(k),t,asWindow)
        .some(a=>geometryID(a)===k&&sameReturn(a,tile)))
    }
    eachFixed(v,g=>{
      if(!g.editions||nativeCensus(g))return;
      for(const [t,edition] of g.editions){
        if(edition.cells.length<2)continue;
        const lo=firstYear(t),single=!yearsHere.has(t),span=grouped&&!windows.has(lo);
        if(!(single||span)||!touches(historicOutline(g.fixedID,t,false,true)))continue;
        if(single&&showsContext(g,t,false))yearsHere.add(t);
        if(span&&showsContext(g,t,true))windows.set(lo,t)
      }
    })
  }
  visibleYears=years.filter(t=>yearsHere.has(t));
  if(!grouped)return visibleYears;
  // Use the last local date as the slider's representative year. All sources
  // in the window are still eligible for rendering, including offscreen ones.
  for(const t of visibleYears)if(windows.has(firstYear(t)))windows.set(firstYear(t),t);
  return [...windows.values()].sort((a,b)=>a-b)
}
function gridCoverage(v){
  const dates=[],active=new Uint8Array(1121*564);
  const x=n=>Math.floor((n+24.5000622)/.0833333);
  const y=n=>Math.floor((76.9999332-latAt(n))/.0833333);
  const l=x(v.l),r=x(v.r),t=y(v.t),b=y(v.b);
  let count=0;
  for(let i=0;i<gridSteps.length;i++){
    const delta=gridSteps[i];
    for(let j=0;j<delta.length;j+=2){
      const at=delta[j],col=at%1121,row=(at/1121)|0;
      if(col<l||col>r||row<t||row>b)continue;
      const next=delta[j+1]?1:0;
      count+=next-active[at];active[at]=next
    }
    if(count)dates.push(1886+i)
  }
  return dates
}
// The timeline depends on the viewport, while a census layout covers all
// places for a given date. Both use the same record and boundary settings.
function recordSignature(){
  return [mode,requestedStyle,regionLayout,mapStyle,historicTiles,finerBorders,activeTable,basis,austrianView,greekView,officialFirst,grouped,windowSize,offsetYear,preferredYear].join('/')
}
const recentCoverage=new Map();
function viewSignature(){return [recordSignature(),cx,cy,z,W,H].join('/')}
function refreshCoverage(){
  const signature=viewSignature();
  if(coverageKey===signature)return;
  coverageKey=signature;
  if(regionalView()){steps=regionalCoverage(viewport());return}
  const cached=recentCoverage.get(signature);
  if(cached){
    steps=cached.steps;
    if(mode==='c')visibleYears=cached.visibleYears;
    return
  }
  steps=mode==='c'?censusCoverage(viewport()):gridCoverage(viewport());
  if(recentCoverage.size>=12)recentCoverage.delete(recentCoverage.keys().next().value);
  recentCoverage.set(signature,{steps,visibleYears})
}
const stepDate=t=>mode==='c'&&grouped?firstYear(t):t;
function adjacentStep(direction){
  const current=stepDate(year);
  return direction>0?steps.findIndex(t=>stepDate(t)>current):steps.findLastIndex(t=>stepDate(t)<current)
}
