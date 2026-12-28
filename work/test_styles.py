"""Check marker geometry, the painted layer, polygon picking and coincident strokes."""
from pathlib import Path
import math,sys
from playwright.sync_api import sync_playwright

url=Path(sys.argv[1] if len(sys.argv)>1 else '../index.html').resolve().as_uri()
with sync_playwright() as pw:
    browser=pw.chromium.launch()
    errors=[]
    def load(w,h,mobile=False):
        page=browser.new_page(viewport={'width':w,'height':h},has_touch=mobile,is_mobile=mobile)
        page.context.set_offline(True)
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(url)
        page.wait_for_selector('#loading',state='hidden')
        page.wait_for_timeout(200)
        return page
    page=load(1440,940)
    ev=page.evaluate
    def sync():
        page.wait_for_function('!motion && !drawId && !dirty')
    def click(id):
        page.click('#'+id);sync()
    def scale():
        sync()
        out=ev("""()=>{
           const arr=hit.filter(a=>!a.area);
           const ratios=arr.map(a=>a.radius**2/a.r[3]);
           return [ratios.length,Math.min(...ratios),Math.max(...ratios)]
        }""")
        assert out[0]>0 and math.isclose(out[1],out[2],rel_tol=1e-10),out
        return out[1]
    # The default decade includes 1919. The five-year window includes
    # 1911, while the selected local record still comes from 1910.
    assert ev("borderMode==='both'&&borderYear===1919&&mapStyle==='pie'")
    click('period');click('five');click('period')
    units=scale()
    assert ev('hit.some(a=>isDistrict(a.r))&&hit.some(a=>a.r[3]<100)&&hit.some(a=>a.r[3]>1800000)')
    assert ev("borderMode==='both'&&borderYear===1911&&mapStyle==='pie'&&hit[0].r[0]===1910")
    pairs=ev("""()=>['Vienna','Cluj-Napoca','Budapest'].map(n=>{
        let a=hit.find(a=>a.p[0]===n);return [n,a.r[3],a.radius]})""")
    print('Map radii (CSS px)',pairs,flush=True)
    # Interior pixels on a Hungarian and Romanian sector of the selected disk.
    def pixels():
        return ev("""()=>{
          const a=hit[0];
          return [[.5,.1],[-.50,-.45]].map(([u,v])=>
             Array.from(bg.getImageData(Math.floor(a.x+u*a.radius),Math.floor(a.y+v*a.radius),1,1).data))
        }""")
    wedges=pixels()
    assert wedges[0]!=wedges[1],wedges
    assert ev("Array.from($('display').children,b=>b.dataset.view).join(',')==='pie,area,historic,regional'")
    click('areas')
    assert ev("areaHits.length>6000 && hit.length>0&&hit.every(a=>a.area&&!a.radius)&&mapped.every(hasArea)&&!$('detail').querySelector('.donut')")
    click('pies')
    assert scale()==units and pixels()==wedges
    assert ev("""mixColor([0,'N','t',20,['hu',10,'ro',10]])==='rgb(228,139,54)' &&
                 mixColor([0,'N','t',1,['hu',1]])==='#db5734' &&
                 mixColor([0,'X','t',11,['hu',10,'ro',10]])==='rgb(228,139,54)'""")
    click('layers')
    page.press('#size','Home');assert math.isclose(scale(),units/16)
    page.press('#size','End');assert math.isclose(scale(),units*4)
    for i in range(20):page.press('#size','ArrowLeft')
    assert math.isclose(scale(),units)
    def paint_inks():
        return ev("""()=>{
          const c=borderCanvas.getContext('2d'),v=c.getImageData(0,0,borderCanvas.width,borderCanvas.height).data;
          let oak=0,modern=0;
          for(let j=0;j<v.length;j+=4){
            if(v[j+3]<180)continue;
            if(v[j]>v[j+1]+28&&v[j+1]>v[j+2]+21)oak++;
            if(v[j]<95&&v[j+1]>v[j]+11&&v[j+2]>v[j]+7)modern++
          }
          return [oak,modern]
        }""")
    both=paint_inks();assert min(both)>80,both
    page.select_option('#borders','modern');sync()
    modern=paint_inks();assert modern[0]==0 and modern[1]>80,modern
    page.select_option('#borders','off');sync();assert paint_inks()==[0,0]
    page.select_option('#borders','auto');sync();click('layers')
    # Draw a test boundary that shares its first section and then splits.
    assert ev("""()=>{
        const base=document.createElement('canvas'),out=document.createElement('canvas');
        base.width=140;base.height=90;
        const m={rank:1,points:new Int32Array([2,30,130,30].map(v=>coordinateScale*v)),from:0,to:2};
        const lines=historicBlocks([[1900,1930,[2,30,62,30,123,81].map(v=>coordinateScale*v)]]);
        function draw(choice,date){
          makeBorders(out,base.getContext('2d'),()=>true,1,choice,date,1,new Path2D(),[m],lines);
          return out.getContext('2d').getImageData(0,0,140,90).data
        }
        let a=draw('modern',1910),b=draw('both',1910),c=draw('both',1950),different=0;
        for(let i=0;i<a.length;i++){
          if(a[i]!==c[i])return false;
          if(a[i]!==b[i]){
            if(Math.floor(i/4)%140<58)return false;
            different++
          }
        }
        return different>100
    }""")
    print('Rendered slices',wedges,'oak/modern pixels',both,modern,flush=True)
    # Near Balassagyarmat, put a real Hungary-Slovakia boundary vertex at
    # the center of the viewport. Exercise close zoom via the map controls.
    assert ev("db.modernInfo.counts.HU===54506&&modernPaths.reduce((n,f)=>n+(f.to-f.from)/2,0)>1700000")
    distance=ev("""()=>{
        let best=Infinity, x, y;
        const lat=merc(48.084);
        for(const f of modernPaths){
          if(f.c<19.22||f.a>19.32||f.b>lat+.05||f.d<lat-.05)continue;
          for(let j=f.from;j<=f.to;j+=2){
            const u=f.points[j]/coordinateScale,v=f.points[j+1]/coordinateScale;
            const d=Math.hypot(u-19.27,v-lat);
            if(d<best){best=d;x=u;y=v}
          }
        }
        free();cx=x;cy=y;z=6000;requestMap(true);
        return best
    }""")
    assert distance<.03,distance
    sync()
    def check_detail():
        assert ev("""()=>{
            const f=modernPaths.find(intersects);
            return displayTolerance(z,bg)===0&&f&&visibleVertices(f,0).length===f.to-f.from+2
        }""")
        center=ev("Array.from(borderCanvas.getContext('2d').getImageData(Math.floor((borderCanvas.width-bg.canvas.width+W*dpr)/2),Math.floor((borderCanvas.height-bg.canvas.height+H*dpr)/2),1,1).data)")
        assert all(abs(n-ref)<=5 for n,ref in zip(center,[72,90,84,255])),center
    check_detail()
    click('plus');check_detail()
    assert ev('z>6000')
    print('Full-resolution modern line verified at two zooms',flush=True)
    page.select_option('#jump','basin');sync()
    click('areas')
    assert ev("mapStyle==='area'&&mapped.length===24953&&mapped.every(hasArea)&&areaHits.length>6000")
    page.select_option('#jump','cluj');sync()
    assert ev("areaHits.length>70&&hit.every(a=>a.area)&&$('noData').hidden")
    # Pick a polygon well away from its symbol center, then check its record.
    click('layers');click('labels');click('rivers');click('layers')
    x,y,ident,name,total=ev("""()=>{
      for(let y=120;y<H-110;y+=4)for(let x=95;x<W-110;x+=4){
        const a=at(x,y);
        if(!a||a.p===selected||!hasArea(a))continue;
        const [u,v]=screen(a.p.x,a.p.y);
        if(Math.hypot(u-x,v-y)<13)continue;
        const c=bg.getImageData(x,y,1,1).data;
        well.fillStyle=mixColor(a.r);well.fillRect(0,0,1,1);
        const t=well.getImageData(0,0,1,1).data;
        if(t.every((val,i)=>c[i]===val))return [x,y,a.p[6],a.p[0],a.r[3].toLocaleString('en-US')];
      }
    }""")
    box=page.locator('#symbols').bounding_box()
    page.mouse.move(box['x']+x,box['y']+y)
    assert name in page.inner_text('#hint')
    page.mouse.click(box['x']+x,box['y']+y);sync()
    assert ev('selected[6]')==ident and ev("fmt(visibleTile.r[3])")==total
    assert ev('fmt(selectedTile.r[3])') in page.inner_text('#detail')
    assert ev("visibleTile.r[3]===selectedTile.r[3]||selectedTile.origins?.get(visibleTile.p)===geometryID(visibleTile)")
    click('pies');scale()
    # Local outlines remain available for pies. Only disks carry colors.
    assert ev("$('local').checked&&areaHits.length>0&&hit.every(a=>!a.area)")
    click('layers');click('local');click('layers')
    assert ev('hit[0].p===selected&&areaHits.length===0')
    page.select_option('#jump','empire-1910');sync()
    click('areas');click('layers');page.select_option('#austria','district');sync()
    assert ev('mapped.length===16625&&mapped.every(hasArea)&&hit.every(a=>a.area)')
    click('layers')
    page.select_option('#jump','balkans-1990');sync()
    assert ev("mapStyle==='area'&&!$('display').hidden&&areaHits.length>0&&preferredYear===1991&&borderYear===1991")
    click('pies');scale()
    click('period');click('earlier')
    assert ev("borderYear===1993&&periodTitle()==='1989–1994'")
    click('period')
    page.press('#year','Home');sync()
    assert ev("borderMode==='both'&&borderYear===1850")
    page.press('#year','End');sync()
    assert ev("borderMode==='modern'&&borderYear===shownYears().at(-1)&&borderYear>=2024")
    page.select_option('#jump','europe-1910');sync()
    assert ev("$('display').hidden&&borderMode==='both'&&borderYear===1910")
    assert min(paint_inks())>30
    print('Area selection',ident,name,total,'districts, shifted dates and estimates OK',flush=True)
    page.close()
    page=load(390,844,True)
    assert page.locator('#display button').count()==4
    assert page.get_attribute('#pies','aria-pressed')=='true'
    page.tap('#areas');sync()
    assert page.get_attribute('#areas','aria-pressed')=='true'
    page.tap('#legToggle')
    assert page.is_visible('#blendMode')
    page.tap('#legToggle')
    page.tap('#pies');sync()
    page.tap('#legToggle')
    assert not page.is_visible('#blendMode')
    assert page.locator('#samples span').count()==3
    page.tap('#legToggle')
    for w in [320,360,375,390,680,768,881,1040,1150,1230,1400,1536]:
        page.set_viewport_size({'width':w,'height':844})
        page.wait_for_timeout(130);sync()
        assert page.evaluate("""()=>{
          const boxes=[$('mode'),$('display'),document.querySelector('.mapactions')].map(e=>e.getBoundingClientRect());
          return boxes.every((b,i)=>b.left>=0&&b.right<=W+.5&&
            boxes.every((a,j)=>i===j||b.right<=a.left||a.right<=b.left||b.bottom<=a.top||a.bottom<=b.top))
        }"""),w
    assert not errors,errors
    print('Touch controls and responsive toolbar OK',flush=True)
    browser.close()
