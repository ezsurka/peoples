"""Walk only covered dates using the map's own timeline controls."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

target=sys.argv[1] if len(sys.argv)>1 else '../index.html'
url=target if target.startswith('http') else Path(target).resolve().as_uri()
with sync_playwright() as pw:
    b=pw.chromium.launch()
    for w,h,mobile in [(1400,920,False),(390,844,True)]:
        p=b.new_page(viewport={'width':w,'height':h},is_mobile=mobile,has_touch=mobile)
        errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        if url.startswith('file:'):p.context.set_offline(True)
        p.goto(url+'#gurani-2011-areas',timeout=90000)
        p.wait_for_selector('#loading',state='hidden',timeout=90000)
        p.context.set_offline(True)
        def sync():
            p.wait_for_function('!drawId&&!dirty&&!sliding')
        def click(s):
            (p.tap if mobile else p.click)(s)
            sync()
        ev=p.evaluate
        sync()
        assert ev("steps.length>=10&&steps.length<20&&!visibleYears.includes(1888)&&!visibleYears.includes(1949)&&visibleYears.includes(2011)")
        assert '2011' in p.inner_text('#dateSummary') and '2013' not in p.inner_text('#dateSummary')
        click('#period')
        assert ev("!document.querySelector('[data-exact=\"2013\"]')&&!!document.querySelector('[data-exact=\"2011\"]')")
        click('#single')
        if p.is_visible('#periodPopup'):click('#period')
        assert ev("year===2011&&!grouped&&steps.includes(1966)")
        # Check a narrow rectangle contained in a polygon far from the marker.
        # Also test a hole and a rectangle inside the bounding box only.
        assert ev("""()=>{
          const p=byID.get('M3717018'),a=tileByPlace.get(p)||tileByID.get(p[6]),x=22.608,y=merc(46.632);
          const rect={l:x-.003,t:y-.003,r:x+.003,b:y+.003};
          const f=polygon([[0,0,50000,0,0,50000,0,0],[10000,10000,10000,20000,20000,20000,20000,10000,10000,10000]],'test');
          const overlap=(l,t,r,b)=>touchesFrame(f,{l,t,r,b});
          return !inFrame(p.x,p.y,rect)&&a.outline.paths.some(o=>touchesFrame(o,rect))&&
            !overlap(1.2,1.3,1.8,1.7)&&!overlap(4,4,4.5,4.5)&&overlap(1.5,1.2,2.1,1.5)&&overlap(-.1,2.9,5.1,3)
        }""")
        def walk():
            dates=ev('steps.slice()')
            assert len(dates)>5
            for i,t in enumerate(dates):
                p.press('#year','ArrowRight' if i else 'Home')
                sync()
                got=ev("""()=>[stepDate(year),$('noData').hidden,
                  mapStyle==='area'?areaHits.some(h=>touchesFrame(h.f,viewport())):
                    hit.some(a=>inFrame(a.p.x,a.p.y,viewport())),steps.length]""")
                assert got==[ev('t=>stepDate(t)',t),True,True,len(dates)],(t,got,dates)
            assert p.is_disabled('#next') and not p.is_disabled('#prev')
            print(w,ev('[mapStyle,grouped?windowSize:1]'),len(dates),'steps, every one visible',flush=True)
        if not mobile:walk()
        click('#pies')
        assert ev("""()=>{
            const v=viewport();
            const wanted=years.filter(t=>byYear[t].some(q=>inFrame(q.x,q.y,v)&&choose(q,t)));
            return JSON.stringify(steps)===JSON.stringify(wanted)
        }""")
        if mobile:walk()
        if not mobile:
            click('#period');click('#ten');click('#period')
            walk()
            click('#areas');click('#period');click('#five');click('#period')
            walk()
            click('#period');click('#later');click('#period')
            assert ev('offsetYear===1')
            first=ev('steps[0]')
            click('#play')
            p.wait_for_function('!!playTimer&&year!==steps[0]',timeout=8500)
            click('#play')
            assert ev('!playTimer&&steps.includes(year)&&areaHits.length>0')
        ev('()=>{free();cx=-18;cy=merc(48);z=4500;requestMap(true)}')
        sync()
        assert ev("""!steps.length&&$('year').disabled&&$('next').disabled&&$('prev').disabled&&$('play').disabled&&!$('noData').hidden&&!$('track').innerHTML.includes('NaN')""")
        p.select_option('#jump','europe')
        sync()
        assert ev('steps.length>12&&!$("year").disabled')
        if not mobile:
            p.select_option('#jump','gurani-2011')
            sync()
            click('#layers');p.select_option('#basis','eth');click('#layers')
            assert ev("basis==='eth'&&!visibleYears.includes(1910)&&visibleYears.includes(2011)")
            click('#prev')
            assert ev("basis==='eth'&&hit.length>0")
            p.press('#year','Home')
            sync()
            click('#layers')
            assert p.is_visible('#basis')
            p.select_option('#basis','auto')
            click('#layers')
            assert ev("visibleYears.includes(1910)")
        assert not errors,errors
        print(w,'Map-only dates, polygons, empty viewport and zoom out passed',flush=True)
        p.close()
    b.close()
