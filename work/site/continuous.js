// A display layer over the ordinary Tiles roster. Never pool counts across
// different years or questions, or assign a census record to a missing tile.
const noMajority='noMajority';
const joinedTiles=()=>mode==='c'&&requestedStyle==='area'&&$('joinTiles').checked;
const joinHelp='Tiles sharing an edge join when the same group has more than 50%. Gray means No Majority. Gaps first use the previous census of a covering historic area. For other gaps, including strips between surveys, all but at most one neighbor on the same side of the border must share a majority. Each fill counts in the next round until no more qualify. Select a place for its local figures.';
let sectionFocus='',sectionMap=null;
let sectionLayouts=new WeakMap(),sectionGraph=null;
function tileMajority(r){
  if(!r||!r[4]?.length)return null;
  let total=shareBase(r);
  if(!(total>0))return null;
  // Remove just the excluded responses from the published denominator.
  // Preserve unclassified residents, percentage units and the source record.
  if(excludedColors.size)for(let i=0;i<r[4].length;i+=2){
    if(excludedColors.has(r[4][i]))total-=r[4][i+1]
  }
  if(total<=0)return noMajority;
  let winner=null;
  for(let i=0;i<r[4].length;i+=2){
    if(r[4][i+1]*2<=total||excludedColors.has(r[4][i]))continue;
    if(winner)return noMajority; // More than one majority in a multiple-response table.
    winner=r[4][i]
  }
  return !winner||winner==='na'?noMajority:winner
}
function sectionGroups(order){
  const present=sectionMap?.groups||new Set(mapped.map(a=>tileMajority(a.r)));
  return [noMajority,...order.filter(k=>present.has(k))]
}
function planSections(){
  sectionMap=null;
  if(!joinedTiles()){sectionFocus='';sectionGraph=null;return}
  if(sectionGraph?.roster!==areaPaintOrder)sectionGraph=null;
  if(sectionLayouts.has(areaPaintOrder)){
    sectionMap=sectionLayouts.get(areaPaintOrder);
    return
  }
  // A Groups edit changes membership, never adjacency. Retain the compact
  // edge pairs only for the current layout, even when scrubbing the timeline.
  if(!sectionGraph)sectionGraph=sectionInventory();
  if(sectionGraph&&prepareSectionHistory(sectionGraph)){
    sectionMap=classifySections(sectionGraph);
    sectionLayouts.set(areaPaintOrder,sectionMap)
  }
}
function sectionInventory(){
  const reports=[],blanks=[],occupied=new Map(),grids=new Map(),seen=new Set();
  const grid=g=>[g.source,g.year,g.co].join('/');
  const country=surveyCountry,mixed=areaPaintOrder.mixed||new Set();
  let pending=false;
  function collect(f,id,a,group,owner){
    if(seen.has(f))return;
    seen.add(f);
    if(deferShape(f)){pending=true;return}
    if(group)reports.push({a,f,co:a.outline.co||country(id)||mapTerritory(a)});
    else{
      owner=owner||commonID(fixedID(id));
      blanks.push({id,f,owner,co:fixedOutlines.get(owner)?.co||country(id)})
    }
  }
  for(const a of areaPaintOrder){
    if(a.context)continue;
    const g=a.outline,id=geometryID(a),group=tileMajority(a.r);
    occupied.set(id,g);
    for(const k of g.joined||[])occupied.set(k,g);
    for(const k of g.localCells||[])occupied.set(k,g);
    if(g.paths.length){
      const key=grid(g);
      if(!grids.has(key))grids.set(key,new Set());
      grids.get(key).add(a.edition??a.r[0])
    }
    for(const f of g.paths)collect(f,id,a,group)
  }
  // Restrict missing returns to known cells from the active boundary editions.
  for(const a of gapTiles){
    for(const f of a.outline.paths)collect(f,geometryID(a),null,null,a.comparisonID);
    // The clipped remainder already represents these missing survey cells.
    // A second copy would compete with it on the same side of each edge.
    for(const id of a.context)occupied.set(id,a.outline)
  }
  for(const [key,dates] of grids)grids.set(key,[...dates].sort((a,b)=>dateRank(b)-dateRank(a)));
  function missingShape(id,g){
    // A blank and its neighbors must use the same cleaned survey edges.
    const base=borderShape(id,g);
    if(db.refinements?.local?.[id]||db.borderFills?.local?.[id]){
      for(const t of grids.get(grid(g))){
        const shape=areaShape(id,[t]);
        if(shape&&shape!==base&&grid(shape)===grid(g))return shape
      }
    }
    return base
  }
  const clipped=[],margins=[];
  for(const [id,dates] of outlines){
    const drawn=occupied.get(id);
    for(const g of dates.values()){
      const active=grids.get(grid(g));
      if(!active)continue;
      const parent=db.frontiers.divided?.[id]?.[0];
      if(!drawn&&parent&&occupied.has(parent)&&!mixed.has(parent))continue;
      // At a junction such as Beba Veche the blank third bank has no
      // report of its own. It still meets the other two active surveys.
      const co=country(id)||g.co;
      const besideMixed=!drawn&&db.surveyContacts?.[id]?.some(k=>
        occupied.has(k)&&mixed.has(k)&&country(k)!==co);
      const shared=!mixed.has(id)&&!g.divided&&!besideMixed;
      // The uncut survey can identify a missing edge where the neighbor
      // across the frontier was trimmed back to its own country.
      if(!shared&&co&&db.frontiers.edits[id]){
        for(const f of g.paths){
          const block={a:f.a,b:f.b,c:f.c,d:f.d,co,raw:f};
          clipped.push(block);
          if(drawn?.trimmed)margins.push(block)
        }
      }
      if(drawn===g)continue;
      // Clipping can leave a disconnected survey piece without a return.
      // Check it independently, without borrowing the mainland's majority.
      if(drawn&&(g.paths.length<2||grid(drawn)!==grid(g)))continue;
      let owner;
      for(const t of grids.get(grid(g))){
        const k=tileOwners.get(t)?.get(id);
        if(k){owner=commonID(k);break}
      }
      for(const f of (drawn?g:shared?wholeSurvey(id,g):missingShape(id,g)).paths){
        if(drawn?.paths.some(o=>o.a<f.c&&o.c>f.a&&o.b<f.d&&o.d>f.b))continue;
        collect(f,id,null,null,owner)
      }
    }
  }
  // Some survey cells have no linked place at all, so the census lookup
  // above never sees them. Use the same enclosure test for their outlines.
  const survey={source:'GISta',year:1910};
  if(grids.has(grid(survey)))for(const f of townPaths){
    const id=f.match;
    if(outlines.has(id)||occupied.has(id))continue;
    const base={paths:[f]};
    for(const part of wholeSurvey(id,base).paths)collect(part,id)
  }
  if(pending)return;
  const borders=occupiedLand([{outline:{paths:modernPaths}},{outline:{paths:clipped}}]);
  for(const node of blanks){
    const {a,b,c,d}=node.f,co=node.co;
    const nearby=borders.nearby({paths:[{a:a-.0001,b:b-.0001,c:c+.0001,d:d+.0001}]});
    for(const block of nearby){
      if(block.raw){
        if(!co||co===block.co)continue;
        if(deferShape(block.raw)){pending=true;continue}
        for(const points of block.raw.rings)(node.borders??=[]).push({...block,points,from:0,to:points.length-2})
      }else (node.borders??=[]).push(block)
    }
  }
  if(pending)return;
  const graph=sectionEdges(reports,blanks,margins);
  for(const node of blanks)delete node.borders;
  graph.roster=areaPaintOrder;
  return graph
}

// Missing cells can extend all the way to the edge of a survey. Never
// transplant a past census onto that unbounded part of the map.
function enclosedSections(nodes){
  const open=new Set(),inside=new Set();
  for(const node of nodes){
    if(node.neighbors.some(n=>!n.a&&!n.inferred))open.add(node);
    if(node.neighbors.some(n=>n.a))inside.add(node)
  }
  for(const region of [open,inside])for(const node of region){
    for(const n of node.neighbors)if(n.inferred)region.add(n)
  }
  for(const node of open)inside.delete(node);
  return inside
}
function previousSectionRows(id,before){
  let latest=-Infinity;
  const rows=[];
  for(const p of historicContributors.get(id)||[])for(const r of censusSeries(p,true)){
    if(r[0]>=before||r[0]<latest||!eligible(p,r,'historic'))continue;
    const outline=boundaryFor(p,r);
    if(historicID(fixedSource(p,r,outline),r)!==id)continue;
    if(r[0]>latest){latest=r[0];rows.length=0}
    rows.push({p,r,outline})
  }
  return rows
}
// Test containment in the map projection. Splitting a straight survey edge
// must not change its course by projecting two different sets of vertices.
const sectionOverlap=(a,b)=>landIntersection(a,[b],y=>y);
const coversSection=(outline,cell)=>sectionOverlap(cell,outline)>=1-1e-8;
function prepareSectionHistory(graph){
  if(graph.historyReady||!officialFirst)return true;
  // Follow the same dated owners, questions and coverage rules as Historic
  // Tiles. Fetch counts only for the earlier returns needed by this layout.
  const before=grouped?firstYear(year):year,missing=new Set(),owners=new Map();
  for(const node of graph.bounded){
    const id=node.owner;
    if(!fixedOutlines.has(id))continue;
    if(!owners.has(id)){
      const rows=previousSectionRows(id,before);
      for(const {r} of rows)if(typeof r[4]==='number')missing.add(r[4]);
      owners.set(id,{rows,nodes:[]})
    }
    owners.get(id).nodes.push(node)
  }
  if(waitForSeries([...missing],updateRecords))return false;
  for(const [id,{rows,nodes}] of owners){
    if(!rows.length)continue;
    try{
      const local=areaPlan(rows,true,false);
      const previous=poolHistoric(local,null,{asWindow:false}).find(a=>a.comparisonID===id);
      if(!previous)continue;
      const {outline,p,r}=previous;
      if(outline.paths.filter(deferShape).length)continue;
      for(const node of nodes){
        if(outline.paths.includes(node.f)||coversSection(outline,{paths:[node.f]})){
          node.prior={p,r}
        }
      }
    }catch(error){
      if(!(error instanceof NeededPacket))throw error;
      missingPackets.add(error.packet)
    }
  }
  if(missingPackets.size||repeatPlan)return false;
  graph.historyReady=true;
  return true
}

const sectionScale=100,clipPrecision=1e-7;
const sectionCoord=v=>Math.round(v*sectionScale);
function sectionSpan(ux,uy,length,X,Y,U,V,tolerance,side){
  const c=X*ux+Y*uy,d=U*ux+V*uy;
  const left=Math.max(0,Math.min(c,d)),right=Math.min(length,Math.max(c,d));
  if(right-left<=tolerance||(d>c?1:-1)===side)return;
  const offset=Y*ux-X*uy,slope=((V-Y)*ux-(U-X)*uy)/(d-c);
  if(Math.abs(slope)>.25||Math.abs(offset+(left-c)*slope)>tolerance||Math.abs(offset+(right-c)*slope)>tolerance)return;
  return {c,d,left,right}
}
// Test the unsimplified national lines, independent of zoom and border
// visibility. A border closes that stretch without supplying a vote.
function sectionBorderEdge(blocks,p,i,blank,from,matched){
  const x=p[i],y=p[i+1],dx=p[i+2]-x,dy=p[i+3]-y,length=Math.hypot(dx,dy);
  if(!length)return matched;
  const ux=dx/length,uy=dy/length,unit=1e4/coordinateScale;
  const l=Math.min(x,p[i+2])-1,r=Math.max(x,p[i+2])+1;
  const t=Math.min(y,p[i+3])-1,b=Math.max(y,p[i+3])+1;
  const spans=[];
  let precision=unit;
  for(const block of blocks){
    if(block.a*1e4>r||block.c*1e4<l||block.b*1e4>b||block.d*1e4<t)continue;
    // An uncut foreign cell can explain an unpaired edge only. Never
    // displace a shared local edge in the displayed survey.
    if(block.raw&&matched)continue;
    const q=block.points,scale=block.raw?1:unit;
    // As in the neighbor test, a rounded survey cut can shift by one
    // survey unit. Modern lines retain their own finer clipping grid.
    const tolerance=block.raw?1:unit*Math.SQRT1_2+clipPrecision;
    for(let k=block.from;k<block.to;k+=2){
      const a=q[k]*scale,c=q[k+2]*scale;
      if(Math.max(a,c)<l||Math.min(a,c)>r)continue;
      const v=q[k+1]*scale,w=q[k+3]*scale;
      if(Math.max(v,w)<t||Math.min(v,w)>b)continue;
      const span=sectionSpan(ux,uy,length,a-x,v-y,c-x,w-y,tolerance,0);
      if(span){
        spans.push(span);
        if(block.raw)precision=1
      }
    }
  }
  if(!spans.length)return matched;
  function covered(lo,hi){
    for(const {left,right} of spans){
      if(left>lo+precision)return false;
      lo=Math.max(lo,right);
      if(lo>=hi-precision)return true
    }
    return false
  }
  blank.frontier=true;
  spans.sort((a,b)=>a.left-b.left);
  const local=[];
  for(let k=from;k<blank.links.length;k++){
    const link=blank.links[k],{left,right,a,b}=link;
    const u=(left-a)/(b-a)*length,v=(right-a)/(b-a)*length;
    const lo=Math.min(u,v),hi=Math.max(u,v);
    if(covered(lo,hi))link.across=true;
    else local.push({left:lo,right:hi})
  }
  if(matched)return true;
  spans.push(...local);
  spans.sort((a,b)=>a.left-b.left);
  return covered(0,length)
}
function sectionMask(size){
  const hidden=new Uint8Array(size),partial=new Map();
  function hide(j,start,end,lo,hi){
    if(start>end)[lo,hi]=[hi,lo];
    if(start===lo&&end===hi){hidden[j]=1;return}
    if(!partial.has(j))partial.set(j,[]);
    partial.get(j).push([(lo-start)/(end-start),(hi-start)/(end-start)])
  }
  return {hidden,partial,hide}
}
const sectionVertex=(x,y)=>sectionCoord(x)*2e8+sectionCoord(y);
function surfaceMask(size,full,split,enclosed=[]){
  const mask=sectionMask(size);
  for(const j of full)mask.hidden[j]=1;
  function cover(s){
    mask.hide(s.j,s.a,s.b,s.left,s.right);
    mask.hide(s.n,s.c,s.d,s.left,s.right)
  }
  for(const s of split)cover(s);
  for(const n of enclosed)for(const link of n.links)cover(link);
  return mask
}
// Emit the still-visible directed spans, including partially paired edges.
function exposedSpans(ring,{hidden,partial},visit){
  const p=ring.points;
  for(let i=0;i+2<p.length;i+=2){
    const j=ring.start+i/2;
    if(hidden[j])continue;
    const x=p[i],y=p[i+1],dx=p[i+2]-x,dy=p[i+3]-y;
    function segment(lo,hi){
      if(ring.side<0)[lo,hi]=[hi,lo];
      visit(x+lo*dx,y+lo*dy,x+hi*dx,y+hi*dy)
    }
    let end=0;
    const cuts=partial.get(j);
    if(cuts)for(const [lo,hi] of cuts.sort((a,b)=>a[0]-b[0])){
      if(lo>end)segment(end,lo);
      end=Math.max(end,hi)
    }
    if(end<1)segment(end,1)
  }
}
// Two surveys can disagree about where an edge is split. Trace the holes
// in the reporting layer itself, independent of the missing survey cells.
// Only an unambiguous closed inner ring can establish enclosure.
function reportHoles(rings,reportSize,full,split){
  const mask=surfaceMask(reportSize,full,split);
  const next=new Map(),holes=occupiedLand([]);
  for(const ring of rings){
    if(!ring.node.a)break;
    exposedSpans(ring,mask,(x,y,u,v)=>{
      const from=sectionVertex(x,y),to=sectionVertex(u,v);
      if(from===to)return;
      next.set(from,next.has(from)?null:{from,to,x,y,node:ring.node})
    })
  }
  for(const start of next.values()){
    const points=[],neighbors=new Set();
    let area=0;
    for(let e=start;e;){
      points.push(e.x,e.y);
      neighbors.add(e.node);
      next.delete(e.from);
      const v=e.to===start.from?start:next.get(e.to);
      if(!v)break;
      area+=(e.x-start.x)*(v.y-start.y)-(v.x-start.x)*(e.y-start.y);
      if(v===start){
        if(area<0){
          points.push(start.x,start.y);
          const f=polygon([points],'');
          f.neighbors=neighbors;
          holes.insert({paths:[f]})
        }
        break
      }
      e=v
    }
  }
  return holes
}
// A survey trimmed to the modern frontier can leave a strip with no
// tile ID. Follow exposed survey edges from the border back to the same
// line. Use its original vertices to close the land on this bank only.
function borderGaps(rings,size,full,split,enclosed,clipped,borders){
  const cut=occupiedLand([{outline:{paths:clipped}}]);
  const unit=1e4/coordinateScale,epsilon=unit*Math.SQRT1_2+clipPrecision;
  const points=new Map(),edges=[];
  const mask=surfaceMask(size,full,split,enclosed);
  let current,blocks;
  for(const ring of rings){
    const node=ring.node;
    if(!node.a&&!node.inferred)continue;
    if(node!==current){
      const {a,b,c,d}=node.f;
      const box={paths:[{a:a-.00001,b:b-.00001,c:c+.00001,d:d+.00001}]};
      blocks=cut.nearby(box).some(g=>g.co!==node.co)?borders.nearby(box):null;
      current=node
    }
    // The inland edge may have no frontier segment of its own.
    if(!blocks||!node.co)continue;
    function vertex(x,y){
      const k=sectionVertex(x,y);
      if(points.has(k))return points.get(k);
      const v={x,y};
      points.set(k,v);
      let best=epsilon*epsilon;
      for(const block of blocks){
        if(block.a*1e4>x+epsilon||block.c*1e4<x-epsilon||block.b*1e4>y+epsilon||block.d*1e4<y-epsilon)continue;
        const q=block.points;
        for(let i=block.from;i<block.to;i+=2){
          const a=q[i]*unit,b=q[i+2]*unit;
          if(x<Math.min(a,b)-epsilon||x>Math.max(a,b)+epsilon)continue;
          const c=q[i+1]*unit,d=q[i+3]*unit,dx=b-a,dy=d-c;
          if(y<Math.min(c,d)-epsilon||y>Math.max(c,d)+epsilon||(!dx&&!dy))continue;
          const u=clamp(((x-a)*dx+(y-c)*dy)/(dx*dx+dy*dy),0,1);
          const dist=(x-a-u*dx)**2+(y-c-u*dy)**2;
          if(dist<best){
            v.line=q;v.at=i/2+u;best=dist;
            if(dist===0)return v
          }
        }
      }
      return v
    }
    exposedSpans(ring,mask,(x,y,u,v)=>{
      const from=vertex(x,y),to=vertex(u,v);
      if(from===to||from.line&&from.line===to.line&&Math.abs(from.at-to.at)<=1+clipPrecision)return;
      const edge={from,to,node};
      if(!from.next)from.next=edge;
      else (from.branch??=[]).push(edge);
      if(from.line)edges.push(edge)
    })
  }
  // At a corner shared by several polygons, stay on the same face.
  function follow({from,to}){
    if(!to.branch)return to.next;
    const angle=Math.atan2(from.y-to.y,from.x-to.x);
    let next,best=Infinity;
    for(const edge of [to.next,...to.branch]){
      const {x,y}=edge.to;
      const turn=(Math.atan2(y-to.y,x-to.x)-angle+2*Math.PI)%(2*Math.PI);
      if(turn<best){best=turn;next=edge}
    }
    return next
  }
  const gaps=[];
  for(const start of edges){
    const {from}=start,q=from.line;
    const path=[from.x,from.y],owners=new Set();
    let edge=start;
    while(edge&&!edge.used){
      edge.used=true;
      const to=edge.to;
      if(edge.node.co)owners.add(edge.node.co);
      path.push(to.x,to.y);
      if(to.line){
        if(to.line!==q||owners.size!==1||to===from)break;
        const step=from.at>to.at?1:-1;
        for(let j=step>0?Math.floor(to.at)+1:Math.ceil(to.at)-1;(from.at-j)*step>0;j+=step){
          path.push(q[2*j]*unit,q[2*j+1]*unit)
        }
        path.push(from.x,from.y);
        let twice=0;
        for(let i=2;i<path.length;i+=2)twice+=(path[i-2]-from.x)*(path[i+1]-from.y)-(path[i]-from.x)*(path[i-1]-from.y);
        if(twice< -2*unit*unit){
          const co=owners.values().next().value,f=polygon([path],'');
          if(cut.nearby({paths:[f]}).some(g=>g.co!==co))gaps.push({co,f})
        }
        break
      }
      edge=follow(edge)
    }
  }
  return gaps
}
// A tiny strip can meet a province with tens of thousands of vertices.
// Collapse runs wholly beyond the same side of the strip's bounding box.
// Each shortcut stays strictly outside the box. All crossings and every
// vertex within the strip survive at the original survey precision.
function stripMask(f,o){
  const l=f.a*1e4-1,r=f.c*1e4+1,t=f.b*1e4-1,b=f.d*1e4+1;
  return {rings:o.rings.map(p=>{
    const ring=[];
    let side=0,previous=0;
    for(let i=0;i<p.length;i+=2){
      const x=p[i],y=p[i+1];
      const next=(x<l?1:x>r?2:0)|(y<t?4:y>b?8:0);
      if(side&next){
        side&=next;
        ring[ring.length-2]=x;
        ring[ring.length-1]=y
      }else{
        side=previous&next;
        ring.push(x,y)
      }
      previous=next
    }
    return ring
  })}
}
// A disconnected piece is its own vertex in the adjacency graph. A shared
// census ID alone cannot connect it to the mainland or to another island.
function sectionEdges(reports,blanks,clipped=[],frontiers=modernPaths){
  const rings=[];
  let size=1;
  function index(node){
    node.start=rings.length;
    for(const points of node.f.rings){
      let area=0;
      // Translate first so a very small clipped triangle retains its winding.
      for(let i=2;i<points.length;i+=2)area+=(points[i-2]-points[0])*(points[i+1]-points[1])-
        (points[i-1]-points[1])*(points[i]-points[0]);
      const side=(area<0?-1:1)*(node.start===rings.length?1:-1);
      rings.push({node,points,side,start:size});
      size+=points.length/2-1
    }
    node.end=rings.length
  }
  for(const node of reports)index(node);
  const reportSize=size;
  for(const node of blanks)index(node);
  // Keep the index temporary and compact even in the densest census. Hash
  // integer supporting lines, then check actual overlap on opposite sides.
  // This includes split edges, and excludes corner contacts and duplicates.
  const buckets=new Uint32Array(2**Math.ceil(Math.log2(size)));
  const next=new Uint32Array(size),owner=new Uint32Array(size);
  const full=new Uint32Array(reportSize),split=[],collapsed=[],cuts=[];
  let used=0;
  // Compare opposite-facing spans at the original clipping precision.
  // Cache nearby rings while walking the edges of a single polygon.
  let nearby;
  function cells({a,b,c,d},visit){
    cellsIn({l:(a-.0001)*10,t:(b-.0001)*10,r:(c+.0001)*10,b:(d+.0001)*10},visit)
  }
  function overlappingSpans(ring,i,cache,tolerance){
    const {points:p,node}=ring,x=p[i],y=p[i+1],dx=p[i+2]-x,dy=p[i+3]-y;
    const length=Math.hypot(dx,dy);
    if(length<=tolerance)return [];
    const ux=dx/length,uy=dy/length;
    if(!nearby){
      nearby=new Map();
      for(const other of rings)cells(other.node.f,k=>{
        if(!nearby.has(k))nearby.set(k,[]);
        nearby.get(k).push(other)
      })
    }
    if(!cache.near){
      const {a,b,c,d}=node.f;
      cache.near=new Set();
      cells(node.f,k=>{
        for(const other of nearby.get(k)||[]){
          const f=other.node.f;
          if(other.node!==node&&f.a<=c+.0001&&f.b<=d+.0001&&f.c>=a-.0001&&f.d>=b-.0001)cache.near.add(other)
        }
      })
    }
    const spans=[];
    for(const other of cache.near){
      const q=other.points;
      for(let t=0;t+2<q.length;t+=2){
        const X=q[t]-x,Y=q[t+1]-y,U=q[t+2]-x,V=q[t+3]-y;
        const span=sectionSpan(ux,uy,length,X,Y,U,V,tolerance,ring.side*other.side);
        if(span)spans.push({j:ring.start+i/2,n:other.start+t/2,a:0,b:length,...span,other:other.node})
      }
    }
    return spans
  }
  function coveredEdge(ring,i,blank,from,tolerance){
    const spans=overlappingSpans(ring,i,blank,tolerance);
    if(!spans.length)return false;
    let covered=0;
    for(const span of spans.sort((a,b)=>a.left-b.left)){
      if(span.left>covered+tolerance)return false;
      covered=Math.max(covered,span.right)
    }
    if(covered<spans[0].b-tolerance)return false;
    blank.links.length=from;
    blank.links.push(...spans);
    return true
  }
  function match(k,i,blank,insertOnly){
    const ring=rings[k],{points:p,node}=ring,j=ring.start+i/2;
    const x=sectionCoord(p[i]),y=sectionCoord(p[i+1]),u=sectionCoord(p[i+2]),v=sectionCoord(p[i+3]);
    if(x===u&&y===v){
      // Round line caps turn a collapsed segment into a visible dot.
      if(!blank)collapsed.push(j);
      return true
    }
    const a=x===u?y:x,b=x===u?v:u;
    const forward=a<b?1:-1,lo=Math.min(a,b),hi=Math.max(a,b);
    let g=Math.abs(u-x),h=Math.abs(v-y);
    while(h){const r=g%h;g=h;h=r}
    const dx=(u-x)*forward/g,dy=(v-y)*forward/g,offset=dx*y-dy*x;
    const slot=(Math.imul(dx,73856093)^Math.imul(dy,19349663)^Math.imul(offset,83492791))&(buckets.length-1);
    if(insertOnly){
      next[j]=buckets[slot];buckets[slot]=j;owner[j]=k;
      return true
    }
    if(!blank&&(p[i]!==x/sectionScale||p[i+1]!==y/sectionScale||
                p[i+2]!==u/sectionScale||p[i+3]!==v/sectionScale))cuts.push(j);
    const from=blank?.links.length;
    let roundedConflict=false;
    for(let n=buckets[slot];n;n=next[n]){
      const other=rings[owner[n]],q=other.points,t=(n-other.start)*2;
      if(other.node===node)continue;
      const X=sectionCoord(q[t]),Y=sectionCoord(q[t+1]),U=sectionCoord(q[t+2]),V=sectionCoord(q[t+3]);
      if(dx*Y-dy*X!==offset||dx*V-dy*U!==offset)continue;
      const c=dx?X:Y,d=dx?U:V;
      const low=Math.min(c,d),high=Math.max(c,d);
      const left=Math.max(lo,low),right=Math.min(hi,high);
      if(right<=left)continue;
      if((c<d?1:-1)*other.side===forward*ring.side){
        // A very thin clipped triangle can round both its sides onto the
        // same line. Reject a real overlap, but recheck that cut unrounded.
        if(blank){
          const vx=p[i+2]-p[i],vy=p[i+3]-p[i+1];
          const offsetAt=t=>Math.abs(vx*(q[t+1]-p[i+1])-vy*(q[t]-p[i]));
          if(Math.max(offsetAt(t),offsetAt(t+2))<=clipPrecision*Math.hypot(vx,vy))return false;
          roundedConflict=true
        }
        continue
      }
      if(blank)blank.links.push({j,n,left,right,a,b,c,d,other:other.node});
      else if(low===lo&&high===hi&&used+2<=full.length){
        full[used++]=j;full[used++]=n
      }else split.push({j,n,left,right,a,b,c,d,node,other:other.node})
    }
    if(!blank){
      next[j]=buckets[slot];buckets[slot]=j;owner[j]=k;
      return true
    }
    if(roundedConflict)return coveredEdge(ring,i,blank,from,clipPrecision);
    const links=blank.links;
    if(links.length===from+1&&links[from].left===lo&&links[from].right===hi)return true;
    let covered=lo;
    for(const link of links.slice(from).sort((a,b)=>a.left-b.left)){
      if(link.left>covered)break;
      covered=Math.max(covered,link.right)
    }
    // A clipped edge can be shorter than the source grid. Match the exact
    // cut first, then allow one grid unit only for rounded blank outlines.
    if(covered===hi)return true;
    // A long national border can contain thousands of unpaired segments.
    // Check it before searching every nearby survey ring for a rounded edge.
    if(node.borders&&sectionBorderEdge(node.borders,p,i,blank,from,false))return true;
    return coveredEdge(ring,i,blank,from,clipPrecision)||coveredEdge(ring,i,blank,from,1)
  }
  function scan(node,blank,insertOnly=false,partial=false){
    for(let k=node.start;k<node.end;k++){
      const p=rings[k].points;
      for(let i=0;i+2<p.length;i+=2){
        const from=blank?.links.length;
        const matched=match(k,i,blank,insertOnly);
        if(matched&&blank&&node.borders&&blank.links.length>from)sectionBorderEdge(node.borders,p,i,blank,from,true);
        if(!matched&&!partial)return false
      }
    }
    return true
  }
  for(const node of reports)scan(node,null);
  // Index blanks separately so their shared edges can support later rounds.
  // Only a verified national border can close an otherwise open edge.
  for(const node of blanks)scan(node,null,true);
  function neighbors(node,blank,hole){
    node.frontier=blank.frontier;
    const foreign=other=>node.co&&other.co&&node.co!==other.co;
    const local=new Set();
    for(const link of blank.links){
      // Tiny bends at a clipped junction can touch both sides. A known
      // foreign survey unit never votes, even if it shares another span.
      if(foreign(link.other))link.across=true;
      if(link.across)node.frontier=true;
      else local.add(link.other)
    }
    if(hole&&!node.historyOnly&&!node.frontier){
      local.clear();
      for(const other of hole.neighbors){
        if(foreign(other))node.frontier=true;
        else local.add(other)
      }
    }
    return [...local]
  }
  const enclosed=[];
  for(const node of blanks){
    const blank={links:[]};
    if(!scan(node,blank)||!blank.links.length)continue;
    node.inferred=true;
    node.links=blank.links;
    node.neighbors=neighbors(node,blank);
    enclosed.push(node)
  }
  // Rounding a fractional cut can move it off the straight edge it split.
  // Retry just those unmatched spans, requiring coincident lines at
  // clipping precision. As with exact edges, a corner alone never joins.
  if(cuts.length){
    const paired=new Uint8Array(reportSize);
    for(let i=0;i<used;i++)paired[full[i]]=1;
    let cache;
    for(const j of cuts){
      if(paired[j])continue;
      const ring=rings[owner[j]],node=ring.node;
      if(cache?.node!==node)cache={node};
      for(const span of overlappingSpans(ring,2*(j-ring.start),cache,clipPrecision)){
        if(span.n<reportSize&&!paired[span.n])split.push({node,...span})
      }
      paired[j]=1
    }
  }
  const paired=full.subarray(0,used),bounded=enclosedSections(enclosed);
  const land=occupiedLand([...reports,...blanks].map(n=>({outline:{paths:[n.f]}})));
  if(blanks.length>bounded.size&&reports.length){
    const holes=reportHoles(rings,reportSize,paired,split);
    for(const node of blanks){
      if(bounded.has(node))continue;
      const cell={paths:[node.f]};
      for(const hole of holes.nearby(cell)){
        const {a,b,c,d}=node.f;
        if(a<hole.a-1e-6||b<hole.b-1e-6||c>hole.c+1e-6||d>hole.d+1e-6)continue;
        const gap={paths:[hole]};
        if(!coversSection(gap,cell))continue;
        // Exclude islands of real reports and competing survey cells.
        if(land.nearby(cell).some(f=>f!==node.f&&sectionOverlap(cell,{paths:[f]})>1e-8))continue;
        if(!node.inferred){
          const blank={links:[]};
          scan(node,blank,false,true);
          node.inferred=true;
          node.links=blank.links;
          // A larger hole may contain several separate missing tiles.
          // Only the matching cell can use the hole's complete neighbor list.
          node.historyOnly=!coversSection(cell,gap);
          node.neighbors=neighbors(node,blank,hole);
          enclosed.push(node)
        }
        bounded.add(node);
        break
      }
    }
  }
  // A strip without a survey ID is display-only. Subtract every occupied
  // piece (including islands and known blanks) before counting neighbors.
  // Only actual survey cells can inherit a historic return.
  if(clipped.length){
    const borders=occupiedLand([{outline:{paths:frontiers}}]);
    for(const {co,f} of borderGaps(rings,size,paired,split,enclosed,clipped,borders)){
      const gap={paths:[f],trimmed:true};
      const masks=land.nearby(gap).map(o=>stripMask(f,o));
      const covered=sectionOverlap(gap,{paths:masks});
      if(covered>=1-1e-8)continue;
      const empty=covered>1e-12?unoccupiedPaths(gap,masks):[f];
      for(const piece of empty){
        const node={id:'border-'+size,co,f:piece,inferred:true,strip:true};
        const blank={links:[],frontier:true};
        index(node);
        node.borders=borders.nearby({paths:[piece]});
        scan(node,blank,false,true);
        delete node.borders;
        node.links=blank.links;
        node.neighbors=neighbors(node,blank);
        if(!node.neighbors.length)continue;
        land.insert({paths:[piece]});
        enclosed.push(node);
        for(const other of node.neighbors){
          if(other.inferred&&!other.neighbors.includes(node))other.neighbors.push(node)
        }
      }
    }
  }
  return {rings,reports,enclosed,bounded,size,full:paired,owner,split,collapsed}
}
function classifySections({rings,reports,enclosed,size,full,owner,split,collapsed}){
  const {hidden,partial,hide}=sectionMask(size);
  for(const j of collapsed)hidden[j]=1;
  for(const node of reports){
    node.parent=node;node.section=null;
    if(node.a.r)node.group=tileMajority(node.a.r)
  }
  function root(a){
    while(a.parent!==a){a.parent=a.parent.parent;a=a.parent}
    return a
  }
  function connect(a,b){
    const x=root(a),y=root(b);
    if(x!==y)y.parent=x
  }
  for(let i=0;i<full.length;i+=2){
    const j=full[i],n=full[i+1],a=rings[owner[j]].node,b=rings[owner[n]].node;
    if(a.group!==b.group)continue;
    hidden[j]=hidden[n]=1;
    connect(a,b)
  }
  function joinSpan(node,{other,j,n,left,right,a,b,c,d}){
    if(node.group!==other.group)return;
    connect(node,other);
    hide(j,a,b,left,right);
    hide(n,c,d,left,right)
  }
  for(const link of split)joinSpan(link.node,link);
  // A Groups change reuses the geometry but invalidates every inference.
  const inferred=[];
  let candidates=[];
  for(const node of enclosed){
    node.parent=node;node.section=null;
    const prior=tileMajority(node.prior?.r);
    node.fromHistory=!!prior&&prior!==noMajority;
    node.group=node.fromHistory?prior:null;
    if(node.group)inferred.push(node);
    else if(!node.historyOnly)candidates.push(node)
  }
  while(candidates.length){
    const round=[],remaining=[];
    for(const node of candidates){
      // Count distinct neighbors, including one possible exception of any
      // kind. A tile sharing a long, subdivided edge still gets one vote.
      const votes=new Map(),seen=new Set();
      for(const other of node.neighbors){
        const key=other.a||other;
        if(seen.has(key))continue;
        seen.add(key);
        const g=other.group;
        if(g&&g!==noMajority)votes.set(g,(votes.get(g)||0)+1)
      }
      const winners=[...votes].filter(([,n])=>seen.size-n<=1);
      if(winners.length===1)round.push([node,winners[0][0]]);
      else remaining.push(node)
    }
    // Apply each round together. Recheck every unresolved gap, even if a
    // rounded edge matched its newly filled neighbor in only one direction.
    if(!round.length)break;
    for(const [node,g] of round){node.group=g;inferred.push(node)}
    candidates=remaining
  }
  for(const node of inferred){
    for(const link of node.links)joinSpan(node,link);
    if(!node.frontier&&node.neighbors.every(other=>other.group===node.group)){
      hidden.fill(1,rings[node.start].start,rings[node.end]?.start??size)
    }
  }
  // Render only the uncovered spans of each section's perimeter. Preserve
  // the extra survey bends used by the fill and by the ordinary Tiles view.
  function perimeter(node){
    const start=rings[node.start].start,end=rings[node.end]?.start??size;
    if(!hidden.subarray(start,end).includes(0))return null;
    const path=new Path2D();
    let exposed=false,joined=false;
    for(let k=node.start;k<node.end;k++){
      const {points:p,start}=rings[k];
      let points=[];
      function flush(){
        if(points.length<4)return;
        // A projected partial overlap can also leave a zero-length tail.
        if(points.length===4&&sectionCoord(points[0])===sectionCoord(points[2])&&
           sectionCoord(points[1])===sectionCoord(points[3])){points=[];return}
        const line=surveyRing(points);
        path.moveTo(line[0]/1e4,line[1]/1e4);
        for(let i=2;i<line.length;i+=2)path.lineTo(line[i]/1e4,line[i+1]/1e4);
        exposed=true;points=[]
      }
      for(let i=0;i+2<p.length;i+=2){
        const j=start+i/2;
        if(hidden[j]){joined=true;flush();continue}
        const spans=partial.get(j);
        if(spans){
          joined=true;flush();
          const x=p[i],y=p[i+1],dx=p[i+2]-x,dy=p[i+3]-y;
          let last=0;
          for(const [lo,hi] of spans.sort((a,b)=>a[0]-b[0])){
            if(lo>last){points=[x+last*dx,y+last*dy,x+lo*dx,y+lo*dy];flush()}
            last=Math.max(last,hi)
          }
          if(last>=1)continue;
          points.push(x+last*dx,y+last*dy)
        }
        if(!points.length)points.push(p[i],p[i+1]);
        points.push(p[i+2],p[i+3])
      }
      flush()
    }
    return !joined?node.f.p:exposed?path:null
  }
  const byFeature=new Map(),byTile=new Map(),sections=[];
  for(const node of [...reports,...inferred]){
    const parent=root(node);
    if(!parent.section){
      parent.section={group:node.group,paths:[],tiles:new Set(),filled:new Set()};
      sections.push(parent.section)
    }
    const section=node.section=parent.section;
    const {a,f}=node;
    if(a){
      section.tiles.add(a);
      const id=geometryID(a);
      if(!byTile.has(id)||queryPath.isPointInPath(f.p,a.p.x,a.p.y,'evenodd'))byTile.set(id,node)
    }else section.filled.add(node.id);
    byFeature.set(f,node);
    node.edge=perimeter(node);
    if(node.edge)section.paths.push({a:f.a,b:f.b,c:f.c,d:f.d,p:node.edge})
  }
  return {byFeature,byTile,sections,inferred,groups:new Set(sections.map(s=>s.group))}
}

let pickedPart=null;
function tileSection(a){
  if(!a||!sectionMap)return null;
  const clicked=sectionMap.byFeature.get(a.pickedPart||pickedPart);
  if(clicked&&(clicked.a===a||clicked.a===a.originalTile))return clicked.section;
  return sectionMap.byTile.get(geometryID(a))?.section
}
function sectionCaption(section){
  if(!section)return '';
  const count=section.tiles.size,filled=section.filled.size;
  return `${legendDot(section.group)} ${esc(groupLabel(section.group,topYear))} · ${fmt(count)} ${tr(count===1?'tile':'tiles')}`+
    (filled?' · '+fmt(filled)+' '+tr('inferred'):'')
}
function inferredNote(node){
  const note=node.fromHistory?
    tr('Inferred from the previous census')+' · '+esc(formatPlace(node.prior.p))+' · '+node.prior.r[0]+'. '+tr('No population was added.'):
    tr('No local return. The color follows neighboring tiles. No population was added.');
  return `<strong>${sectionCaption(node.section)}</strong><small>${note}</small>`
}
function drawSections(c,covered,preview=false){
  c.lineWidth=1.1/z;
  function fill(f,group,measure){
    if(covered?.(f))return;
    c.fillStyle=c.strokeStyle=sectionFocus&&sectionFocus!==group?'#e4e1d7':color(group,measure);
    c.fill(f.p,'evenodd');
    c.stroke(f.p)
  }
  for(const node of sectionMap?.inferred||[])if(intersects(node.f))fill(node.f,node.group);
  for(const a of areaPaintOrder){
    if(a.context)continue;
    for(const f of a.outline.paths){
      if(!intersects(f)||deferShape(f))continue;
      const group=sectionMap?.byFeature.get(f)?.group||tileMajority(a.r);
      if(!group)continue;
      if(!preview)areaHits.push({f,a});
      fill(f,group,a.r[1])
    }
  }
}
function drawSectionEdges(c,covered){
  if(!sectionMap)return;
  c.save();
  c.strokeStyle='#483f4080';c.lineWidth=.72/z;c.lineCap='round';
  for(const {f} of areaHits){
    const edge=sectionMap.byFeature.get(f)?.edge;
    if(edge&&!covered?.(f))c.stroke(edge)
  }
  for(const {edge,f} of sectionMap.inferred)if(edge&&intersects(f)&&!covered?.(f))c.stroke(edge);
  c.restore()
}
