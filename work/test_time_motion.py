"""Sample the displayed interpolation while scrubbing real census bars."""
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
        p.on('pageerror',lambda e: errors.append(str(e)))
        if url.startswith('file:'):
            p.context.set_offline(True)
        p.goto(url+'#dumbrava-1920',timeout=90000)
        p.wait_for_selector('#loading',state='hidden',timeout=90000)
        p.context.set_offline(True)
        ev=p.evaluate
        def sync():
            p.wait_for_function('!drawId&&!dirty&&!motion&&!timeTween&&!sliding')
        def press(name):
            (p.tap if mobile else p.click)(name)
        sync()
        ev("""()=>{window.samples=[];window.fades=[];window.fps=[];
            function sample(t){
                const m=timeTween?.focus?.item;
                if(m){
                   const sector=new Map(pairs(m.sectors));
                   samples.push([t,m.radius,sector.get('hu'),responseTotal(m.sectors),hit[0].r[3]]);
                }
                if(timeTween&&!timeTween.pies)fades.push(+timeInk.style.opacity);
                requestAnimationFrame(sample)
            }
            requestAnimationFrame(sample)
        }""")
        def original():
            return ev("""()=>{const a=hit[0];return [a.radius,new Map(pairs(a.r[4])).get('hu')/responseTotal(a.r[4]),a.r[3]]}""")
        v0=original()
        press('#plot [aria-label^="1910 "]')
        sync()
        v1=original()
        data=ev('samples')
        print(width,'transition',v0,v1,'frames',len(data),flush=True)
        assert v0[2]==1718 and v1[2]==1989
        assert len(data)>=3,data[:3]
        assert any(v0[0]<row[1]<v1[0] and v1[1]<row[2]<v0[1] for row in data)
        for t,r,x,total,destination in data:
            u=(r*r-v0[0]**2)/(v1[0]**2-v0[0]**2)
            v=(x-v0[1])/(v1[1]-v0[1])
            assert abs(u-v)<1e-6 and abs(total-1)<1e-7 and destination==1989
        assert ev("timeInk.style.display==='none'&&hit[0].r[3]===1989")
        # An interruption starts from the actual in-flight sizes and shares.
        ev("""()=>{selectDate(1900);requestAnimationFrame(()=>{
             requestAnimationFrame(()=>selectDate(1930))
        })}""")
        p.wait_for_function('year===1930')
        sync()
        assert ev("hit[0].r[3]===1487&&hit[0].p===selected")
        press('#areas')
        sync()
        ev('fades.length=0')
        press('#plot [aria-label^="1910 "]')
        sync()
        assert ev("fades.some(x=>x>0&&x<1)&&selectedTile.r[3]===1989&&visibleTile.r[3]===1989")
        press('#historic')
        sync()
        assert ev("selectedTile.r[3]===4413&&visibleTile===selectedTile")
        p.emulate_media(reduced_motion='reduce')
        ev('samples.length=fades.length=0')
        press('#pies')
        press('#plot [aria-label^="1920 "]')
        sync()
        assert ev("samples.length===0&&fades.length===0&&hit[0].r[3]===1718")
        assert not errors,errors
        print(width,'sectors, disk areas, interruptions, area fade and reduced motion verified',flush=True)
        p.close()
    browser.close()
