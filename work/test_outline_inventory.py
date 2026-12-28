"""Verify every pie selection against Tiles for each year and standard window."""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    b=pw.chromium.launch()
    p=b.new_page(viewport={'width':1450,'height':940})
    errors=[]
    p.on('pageerror',lambda e: errors.append(str(e)))
    p.context.set_offline(True)
    p.goto(Path(sys.argv[1]).resolve().as_uri(),timeout=90000)
    p.wait_for_selector('#loading',state='hidden',timeout=90000)
    stats=p.evaluate("""()=>{
      initFixed();planTiling();basis='auto';mode='c';selected=null;preferredYear=null;comparison=null;
      const stats=[],problems=[],absent={};
      const makeRows=()=>[...censusPool(shownYears())].map(p=>{const r=choose(p,year);return r?{p,r,outline:boundaryFor(p,r)}:null}).filter(Boolean).sort((a,b)=>b.r[3]-a.r[3]);
      for(const size of [1,5,10,20]){
        grouped=size>1;windowSize=size;
        let sum=0,n=0,gaps=0;
        for(const t of new Set(years.map(y=>grouped?firstYear(y):y))){
          year=t;requestedStyle='pie';historicTiles=false;mapStyle='pie';all=makeRows();planDisplay();
          const background=new Map([...tileByID].map(([id,a])=>[id,a.outline])),selectedShapes=new Map();
          for(const {p,r} of all){
            const g=displayBoundary(p,r);selectedShapes.set(p,g);if(g)continue;
            else absent[r[2]]=(absent[r[2]]||0)+1;
          }
          requestedStyle='area';mapStyle='area';all=makeRows();planDisplay();
          const tiles=new Set(mapped.map(a=>a.outline));
          const missing=mapped.filter(a=>background.get(geometryID(a))!==a.outline);
          const invalid=[...selectedShapes].filter(([p,g])=>g&&!tiles.has(g)||g!==localTile(p)?.outline);
          const wrong=mapped.filter(a=>(a.parts||[a]).some(({p})=>tileByPlace.get(p)!==a));
          if(wrong.length)problems.push([size,t,'member',wrong.length]);
          if(missing.length||background.size!==tileByID.size||invalid.length)problems.push([size,t,background.size,tileByID.size,missing.length,invalid.length]);
          const land=occupiedLand(mapped);
          for(const a of gapTiles){
            const g=a.outline;
            const overlap=landIntersection(g,[{paths:land.nearby(g)}],y=>y);
            if(overlap>1e-8||!meetsLandMinimum(a.landShare)||tileByID.has(a.comparisonID))
              problems.push([size,t,'historic fill',a.comparisonID,overlap]);
            land.insert(g);
            gaps++
          }
          n++;sum+=mapped.length;
        }
        stats.push([size,n,sum,gaps])
      }
      return {stats,problems,unlinked:Object.entries(absent).sort((a,b)=>b[1]-a[1]).slice(0,7)}
    }""")
    print(stats,flush=True)
    assert not errors,errors
    assert not stats["problems"]
    b.close()
