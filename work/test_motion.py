"""Verify the gesture surface, zoom anchoring and window bars through real inputs."""
from pathlib import Path
import math,sys
from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page, wait_for_map
target=sys.argv[1] if len(sys.argv)>1 else '../index.html'
url=target if target.startswith('http') else Path(target).resolve().as_uri()
with sync_playwright() as pw:
    for w,h,mobile in [(1440,940,False),(390,844,True)]:
        p=atlas_page(pw, url, viewport={'width':w,'height':h},device_scale_factor=2 if mobile else 1,is_mobile=mobile,has_touch=mobile)
        errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        if url.startswith('file:'):p.context.set_offline(True)
        else:p.add_init_script("localStorage.setItem('peoples.showGuide','off')")
        p.goto(url,timeout=90000)
        p.wait_for_selector('#loading',state='hidden',timeout=90000)
        ev=p.evaluate
        def sync():
            wait_for_map(p, '!motion&&!drawId&&!dirty&&!sliding')
        def choose(selector):
            (p.tap if mobile else p.click)(selector)
            sync()
        ev("""()=>{window.redraws=0;window.framesSeen=0;
           const prev=ground,render=showMotion;
           ground=(...args)=>{redraws++;return prev(...args)};
           showMotion=(...args)=>{framesSeen++;return render(...args)}
        }""")
        for view in ('#pies','#historic','#areas'):
            choose(view)
            p.wait_for_timeout(880)
            box=p.locator('#symbols').bounding_box()
            x=round(box['width']*.42)
            y=round(box['height']*.47)+box['y']
            p.mouse.move(x,y)
            pos="""([x,y])=>[z,cx+(x-W/2)/z,cy+(y-H/2)/z]"""
            start=ev(pos,[x,y-box['y']])
            for direction in [-1,1]:
                ev('redraws=framesSeen=0')
                if not mobile:
                    for _ in range(10):p.mouse.wheel(0,direction*95)
                    p.wait_for_function('framesSeen>=2')
                else:
                    session=p.context.new_cdp_session(p)
                    def touch(name,r):
                        touches=[] if r==0 else [{'id':k,'x':x+side*r,'y':y} for k,side in enumerate((-1,1))]
                        session.send('Input.dispatchTouchEvent',{'type':'touch'+name,'touchPoints':touches})
                    vals=list(range(35,91,5))[::(-direction)]
                    touch('Start',vals[0])
                    for r in vals[1:]:touch('Move',r)
                    touch('End',0)
                    session.detach()
                sync()
                after=ev(pos,[x,y-box['y']])
                assert ev("coverageKey===viewSignature()&&hit.length>0&&framesSeen>0&&redraws<6"),ev("[redraws,framesSeen]")
                assert all(abs(a-b)<.00001 for a,b in zip(start[1:],after[1:])),(start,after)
                assert after[0]>start[0]*2 if direction<0 else math.isclose(after[0],start[0],rel_tol=.0001)
                assert ev("!$('labelInk').style.transform&&!$('ground').style.visibility&&panCanvas.style.display==='none'")
            print(w,view,'gesture frames, anchor, return zoom and map hits OK',flush=True)
        for option in ('#five','#ten','#twenty','#single'):
            choose('#period');choose(option)
            if p.is_visible('#periodPopup'):choose('#period')
            if option=='#single':
                assert not p.locator('#ticks .interval').count() and p.is_visible('#rail')
                continue
            assert ev("""()=>steps.every((t,i)=>{
                const el=$('ticks').children[i],style=getComputedStyle(el,':before');
                if(el.textContent&&el.textContent!==String(firstYear(t)))return false;
                if(i===timelineIndex&&!el.textContent)return false;
                return el.classList.contains('interval')&&el.getAttribute('aria-label')===rangeLabel(t)&&
                       parseFloat(style.borderRadius)<5&&!$('rail').clientWidth
            })""")
            assert ev("""()=>{
                const items=[...document.querySelectorAll('#ticks b')].map(b=>b.getBoundingClientRect());
                return items.length>1&&items.every((r,i)=>r.left>=0&&r.right<=innerWidth+1&&items.slice(i+1).every(q=>q.left>=r.right||r.left>=q.right||q.top>=r.bottom||r.top>=q.bottom))
            }""")
            n=ev('steps.length')
            rect=p.locator('#track').bounding_box()
            for i in [0,n//2,n-1]:
                (p.touchscreen.tap if mobile else p.mouse.click)(rect['x']+(i+.5)*rect['width']/n,rect['y']+16)
                sync()
                assert ev('timelineIndex')==i,(option,i,ev('timelineIndex'))
        print(w,'5-, 10- and 20-year bars selectable, single-year dots preserved',flush=True)
        assert not errors,errors
        p.context.close()
