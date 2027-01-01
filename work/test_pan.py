"""Pan through dense area coverage, including cache turnover, then pick real villages."""
from pathlib import Path
import math,sys,struct
from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page, wait_for_map
target=sys.argv[1] if len(sys.argv)>1 else '../index.html'
url=target if target.startswith('http') else Path(target).resolve().as_uri()
with sync_playwright() as pw:
    for w,h,mobile in [(1440,940,False),(390,844,True)]:
        page=atlas_page(pw, url, viewport={'width':w,'height':h},device_scale_factor=2 if mobile else 1,is_mobile=mobile,has_touch=mobile)
        if url.startswith('file:'):page.context.set_offline(True)
        else:page.add_init_script("localStorage.setItem('peoples.showGuide','off')")
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(url,timeout=90000)
        page.wait_for_selector('#loading',state='hidden',timeout=90000)
        ev=page.evaluate
        # Exercise the optional survey layer explicitly.
        ev("$('finer').click()")
        def sync():
            wait_for_map(page, '!motion&&!drawId&&!dirty&&!sliding')
        def click(s):
            (page.tap if mobile else page.click)(s)
            sync()
        click('#areas')
        click('#layers');click('#labels');click('#layers')
        assert ev("year===1910&&activeArea==='basin'&&areaHits.length>12000&&!!panLayer")
        ev("""()=>{window.panStats=[0,0];const render=ground,compose=showPan;
            window.reused=0;
            ground=(...args)=>{
              panStats[0]++;
              const result=render(...args);
              if(args[3])reused+=areaHits.filter(({f})=>args[3](f)).length;
              return result
            };
            showPan=()=>{panStats[1]++;return compose()}
        }""")
        rect=page.locator('#symbols').bounding_box()
        def pan(fr,to,n):
            x1=round(fr*rect['width']);x2=round(to*rect['width'])
            y=round(rect['y']+rect['height']*.54)
            start,zoom=ev('[cx,z]')
            if mobile:
                session=page.context.new_cdp_session(page)
                def event(name,pts):
                    session.send('Input.dispatchTouchEvent',{'type':'touch'+name,'touchPoints':pts})
                event('Start',[{'x':x1,'y':y}])
                for i in range(1,n+1):event('Move',[{'x':round(x1+(x2-x1)*i/n),'y':y}])
                event('End',[])
                session.detach()
            else:
                page.mouse.move(x1,y);page.mouse.down()
                page.mouse.move(x2,y,steps=n)
                page.mouse.up()
            sync()
            assert abs((ev('cx')-start)*zoom-(x1-x2))<1.1,(start,ev('cx'),zoom,x1,x2)
            assert ev("!$('symbols').style.transform&&panLayer&&areaHits.every(({f})=>intersects(f))")
        pan(.21,.41,18)
        first=ev('panStats')
        assert first[0]==0 and first[1]>=4,first
        # A long drag before warm-up must never render the census overview
        # synchronously or transform a map many times larger than the screen.
        ev('clearTimeout(contextTimer);contextView=null')
        pan(.03,.89,26)
        assert ev('panStats[0]===1&&reused>0&&contextView.backdropOnly')
        assert ev('contextScreen.width<=831&&contextScreen.height<=831&&!contextScreen.style.transform')
        pan(.89,.03,26)
        assert ev('panStats[0]===1&&recentFrames.length<=3')
        pan(.41,.21,18)
        # Compare the cache to an independently redrawn viewport. A one-pixel
        # edge can differ after snapping transforms. Interior pixels must agree.
        delta=ev("""()=>{
            const W0=bg.canvas.width,H0=bg.canvas.height;
            const before=bg.getImageData(0,0,W0,H0).data;
            recentFrames.length=0;dirty=true;paint();
            const after=bg.getImageData(0,0,W0,H0).data;
            let changed=0,blank=0;
            for(let i=0;i<before.length;i+=4){
              if(before[i]+before[i+1]+before[i+2]===0)blank++;
              if(Math.abs(before[i]-after[i])+Math.abs(before[i+1]-after[i+1])+Math.abs(before[i+2]-after[i+2])>95)changed++
            }
            return [changed/(W0*H0),blank]
        }""")
        assert delta[0]<.025 and delta[1]==0,delta
        print(w,'short drag [geometry redraws, compositions]',first,'edge refill difference',delta,flush=True)
        pan(.4,.48,7)
        x,y,name=ev("""()=>{
            for(let y=Math.round(H*.4);y<H-100;y+=4)for(let x=Math.round(W*.3);x<W-95;x+=4){
                let a=at(x,y);
                if(a&&a.outline&&a.p!==selected&&a.r[3]<5000&&at(x+1,y+1)===a&&at(x-1,y-1)===a)return [x,y,a.p[0]]
            }
        }""")
        (page.touchscreen.tap if mobile else page.mouse.click)(x+rect['x'],y+rect['y'])
        sync()
        assert ev('selected[0]')==name,(name,ev('selected[0]'))
        print(w,'Selected after drag',name,flush=True)
        if not mobile:
            ev('window.lastLayer=panLayer')
            click('#plus')
            assert ev('panLayer!==lastLayer')
            page.select_option('#jump','bohemia-1910');sync()
            assert ev("areaHits.length>8000&&all.filter(a=>a.outline?.year===null).length===8441")
            assert 'Modern cadastre' in page.inner_text('#carto') and 'Modern cadastre' in page.inner_text('#detail')
            click('#historic')
            assert ev("selectedTile.origins.size===69&&visibleTile.outline.base===fixedOutlines.get('UCZ21_554782')&&visibleTile.outline.fineTiles.length===69&&visibleTile.outline.year===null")
            click('#members summary')
            page.locator('#members [data-notes]').first.click()
            assert 'ČÚZK' in page.inner_text('#dialog')
            click('#dismiss')
            click('#areas')
            page.select_option('#jump','galicia-1900');sync()
            assert ev("areaHits.length>=5000&&all.filter(a=>a.p[6].startsWith('GAL')&&borrowed(a)).length===5321")
            assert '1910 Galicia outline' in page.inner_text('#detail')
            pan(.36,.44,12)
            click('#download')
            with page.expect_download(timeout=35000) as f:click('#saveMap')
            size=struct.unpack('>II',f.value.path().read_bytes()[16:24])
            assert min(size)>3000
            assert ev('!!panLayer&&bg.canvas===$("ground")&&areaHits.length>3000')
            click('#pies')
            # Pie charts retain the dotted local outlines when enabled.
            assert ev("$('local').checked&&areaHits.length>3000&&hit.every(a=>!a.area)")
            click('#layers');click('#local');click('#layers')
            assert ev('panLayer&&areaHits.length===0&&hit.length>0&&hit.every(a=>!a.area)')
            def cached_drag():
                ev('panStats=[0,0]')
                pan(.4,.55,10)
                assert ev("panStats[0]===0&&panStats[1]>=4&&panCanvas.style.display==='none'"),ev("panStats")
            cached_drag()
            page.select_option('#jump','gurani-2011');sync()
            cached_drag()
            assert ev("hit.length>0&&hit.every(a=>!a.area)")
            click('#areas');cached_drag()
            assert ev("areaHits.length>0&&hit.every(a=>a.area)")
            print('Zoom, Prague, Lviv, export',size,'and village drags in both views OK',flush=True)
        else:
            # A larger 2x viewport has a reduced moving layer. Check the
            # native pixels after an uncached drag, before returning home.
            page.set_viewport_size({'width':1100,'height':860})
            click('#pies')
            ev("go('basin')")
            wait_for_map(page, 'panLayer&&panLayer.ratio<dpr&&sharpView&&!dirty')
            rect=page.locator('#symbols').bounding_box()
            ev('reused=0')
            pan(.20,.53,15)
            wait_for_map(page, 'sharpView&&!sharpView.saved&&!drawId')
            assert ev('reused>0&&recentFrames.length<=3')
            difference=ev("""()=>{
                const ref=document.createElement('canvas');
                const w=ref.width=bg.canvas.width,h=ref.height=bg.canvas.height;
                const c=ref.getContext('2d');
                const marks=scene(c,0,0,0,0,panLayer.origin);
                const a=bg.getImageData(0,0,w,h).data,b=c.getImageData(0,0,w,h).data;
                let changed=0;
                for(let i=0;i<a.length;i+=4)
                    if(Math.abs(a[i]-b[i])+Math.abs(a[i+1]-b[i+1])+Math.abs(a[i+2]-b[i+2])>95)changed++;
                return [changed/(w*h),marks.length===hit.length&&marks.every((m,i)=>m.p===hit[i].p)]
            }""")
            assert difference[0]<.001 and difference[1],difference
            print('High-density pan matched fresh pixels and pie targets',difference,flush=True)
        assert not errors,errors
        page.context.close()
