// The comparison denominator is the complete, stable reference. The
// dated outline can itself cover only the surveyed side of a frontier.
const minimumLandShare=.5;
const rejectedAreas=new Map(),rejectedSeats=new Map();
const landCache=new WeakMap(),surfaceKeys=new WeakMap();
let nextSurface=0;

// Cylindrical equal-area ordinate on the WGS84 ellipsoid. Atlas rings
// store Web Mercator in 1/10000 degree units. Scale factors cancel in
// the ratio. Treat each polygon as one even-odd path, holes included.
function equalAreaY(y){
  const e=.08181919084262149,s=Math.tanh(y*Math.PI/1800000);
  return s/(1-e*e*s*s)+Math.atanh(e*s)/e
}
function landIntersection(reference,surfaces){
  const edges=[];
  let paths=0;
  function add(shape){
    for(const f of shape.paths){
      const path=paths++;
      for(const ring of f.rings){
        let x=ring.at(-2),y=equalAreaY(ring.at(-1));
        for(let i=0;i<ring.length;i+=2){
          const u=ring[i],v=equalAreaY(ring[i+1]);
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
    for(const e of active)e.mid=e.a+(e.b-e.a)*mid;
    active.sort((a,b)=>a.mid-b.mid);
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
  let y=edges[0].lo,i=0;
  while(i<edges.length||active.length){
    let n=0;
    for(const e of active)if(e.hi>y)active[n++]=e;
    active.length=n;
    while(i<edges.length&&edges[i].lo===y)active.push(edges[i++]);
    let top=edges[i]?.lo??Infinity;
    for(const e of active)top=Math.min(top,e.hi);
    if(!active.length){y=top;continue}
    for(const e of active){
      e.a=e.lo===y?e.x:e.x+(y-e.lo)*e.slope;
      e.b=e.hi===top?e.end:e.x+(top-e.lo)*e.slope
    }
    active.sort((a,b)=>a.a-b.a||a.b-b.b);
    // Only inversions of the two endpoint orders introduce a crossing.
    const cuts=[];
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
    for(const to of cuts.sort((a,b)=>a-b)){
      if(to>from)strip(from,to,(to-from)*(top-y));
      from=to
    }
    strip(from,1,(1-from)*(top-y));
    y=top
  }
  return total?Math.min(1,covered/total):0
}
// Source-defined reporting areas take precedence over a borrowed seat
// polygon. Varga, Bihor pp. 1–3 (oradea.py) records both incorporations
// by 1956. The city row is one observation covering all three old cells.
function reportingCells(p,r){
  const k=resolvedID(p,r,undefined,false);
  if(!k)return [];
  if(k==='M3700001'&&r[0]>=1956&&p[6]===k)return [k,'M3709005','M3709043'];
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
    const g=areaShape(k,r);
    if(!g)continue;
    if(g.paths===base.paths)return 1;
    cells.set(k,g)
  }
  if(!cells.size)return 0;
  const keys=[];
  for(const {paths} of cells.values()){
    if(!surfaceKeys.has(paths))surfaceKeys.set(paths,++nextSurface);
    keys.push(surfaceKeys.get(paths))
  }
  const key=keys.length===1?keys[0]:keys.sort((a,b)=>a-b).join('/');
  let seen=landCache.get(base);
  if(!seen)landCache.set(base,seen=new Map());
  if(!seen.has(key))seen.set(key,landIntersection(base,cells.values()));
  return seen.get(key)
}
function meetsLandMinimum(share){
  return share>=minimumLandShare-1e-12
}
function measuredCoverage(a,rejected){
  const id=a.comparisonID;
  a.landShare=landShare(id,a.parts||[a]);
  if(meetsLandMinimum(a.landShare))return true;
  if(rejected)rejected.set(id,{share:a.landShare,year:a.r[0],parts:a.parts||[a]});
  if(rejected===rejectedAreas){
    for(const entry of a.parts||[a])rejectedSeats.set(entry.p,id);
    rejectedSeats.set(a.p,id)
  }
  return false
}
function coverageExplanation(id){
  const item=historicTiles&&rejectedAreas.get(id);
  if(!item)return '';
  const limit=minimumLandShare*100;
  const pct=(item.share*100).toFixed(1);
  const fraction=Number(pct)===limit?'just under '+limit:pct;
  return 'The '+item.year+' reporting tiles cover '+fraction+'% of the historic area. At least '+limit+'% is required. See Tiles for local returns.'
}
