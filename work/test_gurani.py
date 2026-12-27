"""Verify the location, selection, counts and actual fill on each side of the border."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

target=sys.argv[1] if len(sys.argv)>1 else '../index.html'
url=target if target.startswith('http') else Path(target).resolve().as_uri()
with sync_playwright() as pw:
    browser=pw.chromium.launch()
    for width,height in [(1360,905),(390,844)]:
        mobile=width<500
        p=browser.new_page(viewport={'width':width,'height':height},is_mobile=mobile,has_touch=mobile)
        errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        if url.startswith('file:'):p.context.set_offline(True)
        p.goto(url+'#gurani-2011',timeout=90000)
        p.wait_for_selector('#loading',state='hidden',timeout=90000)
        p.context.set_offline(True)
        ev=p.evaluate
        def sync():
            p.wait_for_function('!drawId&&!dirty')
        def click(s):
            (p.tap if mobile else p.click)(s)
            sync()
        sync()
        click('#layers');p.select_option('#reference','historic');click('#layers')
        assert ev('!officialFirst')
        assert ev("selected[6]==='M3717018' && mapStyle==='pie' && choose(selected,year)[3]===618")
        click('#areas')
        assert ev("selectedTile?.p===selected&&selectedTile.r[3]===618&&hit.every(a=>a.area)")
        assert 'Gurani' in p.inner_text('#detail h2') and '618' in p.inner_text('#detail')
        if len(sys.argv)>2:p.screenshot(path=sys.argv[2]+'-'+str(width)+'.png')
        # Test both the exact marker position and actual raster data well
        # inside Gurani, away from the border highlight, names and river strokes.
        assert ev("""()=>{
          const g=selectedTile,c=tileByID.get('M3717015');
          const covers=(a,p)=>a.outline.paths.some(f=>queryPath.isPointInPath(f.p,p.x,p.y,'evenodd'));
          if(!c||!covers(g,g.p)||!covers(c,c.p)||covers(c,g.p)||covers(g,c.p))return false;
          if(c.r[3]!==518||c.parts||g.parts)return false;
          const [x,y]=screen(22.608,merc(46.632));
          const pixel=bg.getImageData(Math.round(x*dpr),Math.round(y*dpr),1,1).data;
          return at(x,y)===g&&mixColor(g.r)==='rgb('+pixel.slice(0,3).join(',')+')'
        }""")
        p.locator('#symbols').scroll_into_view_if_needed()
        box=p.locator('#symbols').bounding_box()
        for code,name,count in [('M3717015','Cociuba Mică','518'),('M3717018','Gurani','618')]:
            x,y=ev("k=>{let q=byID.get(k);return screen(q.x,q.y)}",code) if code=='M3717015' else ev('screen(22.608,merc(46.632))')
            (p.touchscreen.tap if mobile else p.mouse.click)(box['x']+x,box['y']+y)
            sync()
            assert p.inner_text('#detail h2')==name and count in p.inner_text('#detail'),p.inner_text('#detail')[:110]
            p.locator('#symbols').scroll_into_view_if_needed()
        for t,n in [(1910,1056),(1966,916),(1992,807),(2002,693),(2011,618)]:
            click(f'#plot [aria-label^="{t}"]')
            assert ev("selectedTile?.p[6]==='M3717018' && selectedTile.r[3]==="+str(n))
        click('#pies')
        assert ev("selected[6]==='M3717018'&&mapStyle==='pie'")
        assert not errors,errors
        print(width,'Gurani and Cociuba Mică independently colored, selectable and verified across dates',flush=True)
        p.close()
    browser.close()
