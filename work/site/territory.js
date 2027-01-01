// The comparison denominator is the complete, stable reference. The
// dated outline can itself cover only the surveyed side of a frontier.
const minimumLandShare=.2;
const namesakeNote='Because the names match, we assume the reported figures cover the whole historic area.';
function historicCoverageRule(){
  const limit=minimumLandShare*100+'%';
  return nameLanguage==='en'?
    'Reporting tiles must cover at least '+limit+' of the reference area unless a tile with the same name overlaps it.':
    tr('Coverage')+' ≥ '+limit+' / '+tr('Name match')+' + '+tr('Coverage')+' > 0%'
}
let rejectedAreas=new Map(),rejectedSeats=new Map();
const landCache=new WeakMap(),surfaceKeys=new WeakMap();
let nextSurface=0;
function surfaceKey(paths){
  if(!surfaceKeys.has(paths))surfaceKeys.set(paths,++nextSurface);
  return surfaceKeys.get(paths)
}

// Cylindrical equal-area ordinate on the WGS84 ellipsoid. Atlas rings
// store Web Mercator in 1/10000 degree units. Scale factors cancel in
// the ratio. Treat each polygon as one even-odd path, holes included.
function equalAreaY(y){
  const e=.08181919084262149,s=Math.tanh(y*Math.PI/1800000);
  return s/(1-e*e*s*s)+Math.atanh(e*s)/e
}
function landIntersection(reference,surfaces,ordinate=equalAreaY){
  const edges=[];
  let paths=0;
  function add(shape){
    for(const f of shape.paths){
      const path=paths++;
      for(const ring of f.rings){
        let x=ring.at(-2),y=ordinate(ring.at(-1));
        for(let i=0;i<ring.length;i+=2){
          const u=ring[i],v=ordinate(ring[i+1]);
          if(y!==v){
            const low=y<v;
            edges.push({path,lo:low?y:v,hi:low?v:y,x:low?x:u,end:low?u:x,
              slope:(u-x)/(v-y),a:0,b:0,mid:0})
          }
          x=u;y=v
        }
      }
    }
  }
  add(reference);
  const target=paths;
  for(const g of surfaces)add(g);
  if(!edges.length)return 0;
  edges.sort((a,b)=>a.lo-b.lo);
  const active=[],inside=new Uint8Array(paths);
  let total=0,covered=0;
  // Between any two consecutive vertices or edge crossings the width
  // is linear. Integrate exactly at the midpoint. Overlapping data
  // polygons count once, even if they come from different inventories.
  function strip(from,to,height){
    const mid=(from+to)/2;
    // Most strips contain no crossing, so the endpoint order already
    // gives the exact midpoint order. Check it before sorting again.
    let last=-Infinity,ordered=true;
    for(const e of active){
      e.mid=e.a+(e.b-e.a)*mid;
      if(e.mid<last)ordered=false;
      last=e.mid
    }
    if(!ordered)active.sort((a,b)=>a.mid-b.mid);
    let ref=0,data=0,left=0;
    for(const e of active){
      if(ref){
        const area=(e.mid-left)*height;
        total+=area;
        if(data)covered+=area
      }
      const delta=(inside[e.path]^=1)?1:-1;
      if(e.path<target)ref+=delta;else data+=delta;
      left=e.mid
    }
  }
  const cuts=[];
  let y=edges[0].lo,i=0;
  while(i<edges.length||active.length){
    let n=0;
    for(const e of active)if(e.hi>y)active[n++]=e;
    active.length=n;
    while(i<edges.length&&edges[i].lo===y)active.push(edges[i++]);
    let top=edges[i]?.lo??Infinity;
    for(const e of active)top=Math.min(top,e.hi);
    if(!active.length){y=top;continue}
    // Continuing edges are nearly sorted from the preceding strip.
    // Insert the new edges in stable order, breaking ties by upper end.
    for(let j=0;j<active.length;j++){
      const e=active[j];
      e.a=e.lo===y?e.x:e.x+(y-e.lo)*e.slope;
      e.b=e.hi===top?e.end:e.x+(top-e.lo)*e.slope;
      let k=j;
      while(k>0){
        const prev=active[k-1];
        if(prev.a<e.a||prev.a===e.a&&prev.b<=e.b)break;
        active[k--]=prev
      }
      active[k]=e
    }
    // Only inversions of the two endpoint orders introduce a crossing.
    cuts.length=0;
    let max=-Infinity;
    for(let j=0;j<active.length;j++){
      const e=active[j];
      if(e.b<max){
        for(let h=0;h<j;h++){
          const f=active[h];
          if(f.b>e.b&&e.a>f.a)cuts.push((e.a-f.a)/((e.a-f.a)+(f.b-e.b)))
        }
      }else max=e.b
    }
    let from=0;
    if(cuts.length>1)cuts.sort((a,b)=>a-b);
    for(const to of cuts){
      if(to>from)strip(from,to,(to-from)*(top-y));
      from=to
    }
    strip(from,1,(1-from)*(top-y));
    y=top
  }
  return total?Math.min(1,covered/total):0
}
// First census including a former settlement in the seat's own return.
// Varga, Arad pp. 2–3 and 68, Bihor pp. 1–3. These are reporting facts,
// independent of whether historic context is drawn in the remaining gaps.
const incorporations=new Map([
  ['M4400001',[[1930,'M4401007'],[1948,'M4401015'],[1956,'M4709004'],[1956,'M4709015']]],
  ['M4406007',[[1977,'M4406002']]],
  ['M3700001',[[1956,'M3709005'],[1956,'M3709043']]]
]);
function incorporatedCells(k,t){
  return incorporations.get(k)?.filter(([since])=>t>=since).map(([,id])=>id)||[]
}
function reportingCells(p,r){
  // The heading reports the whole commune, even when its seat has a
  // much smaller or detached local survey polygon.
  const commune=communeUnits.get(r);
  if(commune)return [commune];
  // The reporting footprint is evidence from the original census. A
  // coarser display grid cannot turn partial reporting into full land.
  const k=localSource(p,r,boundaryFor(p,r));
  if(!k)return [];
  if(k===p[6]&&incorporations.has(k))return [k,...incorporatedCells(k,r[0])];
  // officialFor distinguishes the earlier settlement series from the
  // published borough unions in the Slovak city tables.
  if(r[2].startsWith('tksk')){
    const unit=officialFor(p,r)?.unit;
    if(unit&&db.municipalGroups[unit])return [unit]
  }
  return [k]
}
function landShare(id,members){
  const base=fixedOutlines.get(id);
  const cells=new Map();
  // Statistical membership can follow an administrative crosswalk. Use
  // the actual Tiles assignment of each contributing record for land.
  for(const {p,r} of members)for(const k of reportingCells(p,r)){
    if(cells.has(k))continue;
    const g=surveyShape(k,r);
    if(!g)continue;
    if(g.paths===base.paths)return 1;
    cells.set(k,g)
  }
  if(!cells.size)return 0;
  const keys=[];
  for(const {paths} of cells.values())keys.push(surfaceKey(paths));
  const key=keys.length===1?keys[0]:keys.sort((a,b)=>a-b).join('/');
  let seen=landCache.get(base);
  if(!seen)landCache.set(base,seen=new Map());
  if(!seen.has(key)){
    // Different editions can overlap. Wait for every surface before caching
    // the union. An incomplete calculation must not decide the land minimum.
    if(assetIndex){
      let pending=false;
      for(const shape of [base,...cells.values()])for(const f of shape.paths)if(deferShape(f))pending=true;
      if(pending){repeatPlan=true;return 0}
    }
    seen.set(key,landIntersection(base,cells.values()))
  }
  return seen.get(key)
}
function meetsLandMinimum(share){
  return share>=minimumLandShare-1e-12
}
// Compare the actual contributors, never the label copied onto their
// aggregate. A namesake outside the reference cannot borrow another
// village's overlap. Use stable local names regardless of UI language.
function reportingNamesake(id,parts){
  const label=historicLabel(fixedOutlines.get(id));
  const name=norm(label[0]);
  if(!name||label[0].startsWith('GISta area '))return false;
  return parts.some(q=>{
    const local=db.refinements?.cellNames?.[q.p[6]]||q.p[0];
    return norm(local)===name&&landShare(id,[q])>0
  })
}
function measuredCoverage(a,rejected,allowNamesake){
  const id=a.comparisonID;
  const parts=a.parts||[a];
  a.landShare??=landShare(id,parts);
  if(meetsLandMinimum(a.landShare))return true;
  // Keep the measured fraction for display and export. Zero also means
  // the web map is still waiting for a boundary packet.
  if(allowNamesake&&a.landShare>0&&(a.namesakeCoverage??=reportingNamesake(id,parts)))return true;
  if(rejected)rejected.set(id,{share:a.landShare,year:a.r[0],parts});
  if(rejected===rejectedAreas){
    for(const entry of parts)rejectedSeats.set(entry.p,id);
    rejectedSeats.set(a.p,id)
  }
  return false
}
function coverageExplanation(id){
  const item=historicTiles&&rejectedAreas.get(id);
  if(!item)return '';
  const limit=minimumLandShare*100;
  const pct=(item.share*100).toFixed(1);
  if(nameLanguage!=='en'){
    const covered=Number(pct)===limit?'< '+limit+'%':formatShare(item.share*100);
    return `${item.year} · ${tr('Coverage')} ${covered} (${tr('minimum')} ${limit}%). → ${tr('Tiles')}`
  }
  const fraction=Number(pct)===limit?'just under '+limit:pct;
  return 'The '+item.year+' reporting tiles cover '+fraction+'% of the historic area. At least '+limit+'% is required. See Tiles for local returns.'
}
