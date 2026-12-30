"""Check source bends in national and local lines and clicks across a shared edge."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

target=sys.argv[1] if len(sys.argv)>1 else '../index.html'
url=target if target.startswith('http') else Path(target).resolve().as_uri()
with sync_playwright() as pw:
    browser=pw.chromium.launch()
    for w,h in [(1460,940),(390,844)]:
        mobile=w<500
        p=browser.new_page(viewport={'width':w,'height':h},is_mobile=mobile,has_touch=mobile)
        errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        if url.startswith('file:'):p.context.set_offline(True)
        p.goto(url+'#santandrei-1910-historic',timeout=120000)
        p.wait_for_selector('#loading',state='hidden',timeout=120000)
        p.context.set_offline(True)
        ev=p.evaluate
        def sync():
            p.wait_for_function('!drawId&&!dirty&&!motion&&!sliding',timeout=45000)
            assert not errors,errors

        def center(x,y,zoom):
            ev('([x,y,s])=>{free();cx=x;cy=y;z=s;requestMap(true)}',[x,y,zoom])
            sync()

        sync()
        assert ev("historicTiles&&comparison.id==='URO21_26653'&&selectedTile.r[3]===2524")
        # This shared GISta bend is about 3.7 pixels from the generalized
        # segment at maximum zoom. Each neighboring tile must use it.
        center(21.86693,-53.49393,10000)
        point=ev("""()=>{
          const a=[218613,-534967],b=[218689,-534935];
          const line=surveyRing([...a,...b]);
          const reverse=surveyRing([...b,...a]);
          if(!line.some((x,i)=>x===218669.3&&line[i+1]===-534939.3))return;
          for(let i=0;i<line.length;i+=2){
            if(line[i]!==reverse[line.length-i-2]||line[i+1]!==reverse[line.length-i-1])return
          }
          if(surveyRing([...a,218669,-534943]).length!==4)return;
          const box=$('symbols').getBoundingClientRect();
          return [box.left+W/2,box.top+H/2]
        }""")
        assert point
        for offset,uid in [(-2,'URO21_26564'),(2,'URO21_26653')]:
            owners=ev("""dy=>{
              const x=21.86693,y=-53.49393+dy/z;
              return areaHits.filter(({f})=>queryPath.isPointInPath(f.p,x,y,'evenodd')).map(({a})=>a.comparisonID)
            }""",offset)
            assert owners==[uid],owners
            if not mobile:
                p.mouse.click(point[0],point[1]+offset)
                sync()
                assert ev("comparison.id")==uid
        assert ev("tileByID.get('URO21_26653').outline.fineTiles.join()==='M3709006,M3709037'")
        # A CShapes point absent from the old simplified 1910 outline.
        for zoom in (6000,10000):
            center(19.41224,-58.2689,zoom)
            stats=ev("""()=>{
              const blocks=cPaths.filter(f=>f.lo<=borderYear&&borderYear<=f.hi&&intersects(f));
              const exact=blocks.some(f=>{
                const xy=visibleVertices(f,displayTolerance(z,bg));
                for(let i=0;i<xy.length;i+=2)if(xy[i]===1941224&&xy[i+1]===-5826890)return true
              });
              const x=(borderCanvas.width-bg.canvas.width+W*dpr)/2;
              const y=(borderCanvas.height-bg.canvas.height+H*dpr)/2;
              const pixels=borderCanvas.getContext('2d').getImageData(x-7,y-7,15,15).data;
              let oak=0;
              for(let i=0;i<pixels.length;i+=4)
                if(pixels[i]>pixels[i+1]+28&&pixels[i+1]>pixels[i+2]+21&&pixels[i+3]>180)oak++;
              return [borderYear,displayTolerance(z,bg),exact,oak]
            }""")
            assert stats[:3]==[1910,0,True] and stats[3]>0,stats
        # A bend in the dated HistoGIS outline at the Danube. Check both the
        # focused year and the last census date used by an ordinary window.
        ev("openFeatured('danube-1890-areas')")
        sync()
        assert ev("year===1890&&borderYear===1890&&grouped&&windowSize===10&&requestedStyle==='area'")
        for date in (1890,1897):
            if date==1897:
                ev("changeYear(1890)")
                sync()
            center(20.56091,-50.28114,6100)
            stats=ev("""()=>{
              const vertices=new Set();
              for(const f of cPaths)if(f.lo<=borderYear&&borderYear<=f.hi){
                const xy=visibleVertices(f,0);
                for(let i=0;i<xy.length;i+=2)
                  if(xy[i]>2040000&&xy[i]<2060000)vertices.add(xy[i]+','+xy[i+1])
              }
              const x=(borderCanvas.width-bg.canvas.width+W*dpr)/2;
              const y=(borderCanvas.height-bg.canvas.height+H*dpr)/2;
              const pixels=borderCanvas.getContext('2d').getImageData(x-10,y-10,21,21).data;
              let oak=0;
              for(let i=0;i<pixels.length;i+=4)
                if(pixels[i]>pixels[i+1]+28&&pixels[i+1]>pixels[i+2]+21&&pixels[i+3]>180)oak++;
              return [borderYear,vertices.has('2056091,-5028114'),vertices.has('2059418,-5040916'),oak]
            }""")
            assert stats[:3]==[date,True,False] and stats[3]>0,stats
        print(w,'1890 and 1897 Danube, 1910 border detail and Sântandrei and Oradea verified',flush=True)
        p.close()
    browser.close()
