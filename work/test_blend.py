"""Exercise the area color controls, actual canvas, exports and unfiltered pies."""
from pathlib import Path
import struct
import sys
from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page, wait_for_map

target=sys.argv[1] if len(sys.argv)>1 else '../index.html'
url=target if target.startswith('http') else Path(target).resolve().as_uri()

with sync_playwright() as pw:
    for width,height in [(1440,940),(390,844)]:
        mobile=width<500
        p=atlas_page(pw, url, viewport={'width':width,'height':height},is_mobile=mobile,has_touch=mobile,
                           reduced_motion='reduce')
        errors=[]
        p.on('pageerror',lambda e: errors.append(str(e)))
        if url.startswith('file:'):p.context.set_offline(True)
        p.goto(url+'#oradea-1977-areas',timeout=150000)
        p.wait_for_selector('#loading',state='hidden',timeout=150000)
        ev=p.evaluate
        def sync():
            wait_for_map(p, '!drawId&&!dirty&&!motion&&!sliding')
            assert not errors,errors
        def click(selector):
            (p.tap if mobile else p.click)(selector)
            sync()
        def toggle(group):
            click('#blendKeys input[value="'+group+'"]')
            assert p.is_visible('#blendKeys')
        def preset(name):
            p.select_option('#jump',name)
            sync()
        def download(button):
            click('#download')
            with p.expect_download(timeout=60000) as item:
                click(button)
            return item.value.path().read_bytes()
        def check_area():
            # Compute the expected color independently of the mix cache and
            # find that exact color in the rendered selected polygon.
            assert ev("""()=>{
              const a=selectedTile;
              const kept=pairs(a.r[4]).filter(([k])=>k!=='ro'&&k!=='hu');
              const total=kept.reduce((n,[k,w])=>n+w,0);
              const expected=[0,1,2].map(i=>Math.round(kept.reduce((n,[k,w])=>n+w*rgb(k)[i],0)/total));
              if(mixColor(a.r)!=='rgb('+expected.join(',')+')')return false;
              const data=bg.getImageData(0,0,W,H).data;
              for(let y=2;y<H-1;y+=2)for(let x=2;x<W-1;x+=2){
                const i=(y*Math.floor(W)+x)*4;
                if(data[i]===expected[0]&&data[i+1]===expected[1]&&data[i+2]===expected[2]&&at(x,y)===a)return true
              }
              return false
            }"""),ev('[selectedTile?.p[0],selectedTile?.r[4],W,H,mode]')
        sync()
        click('#pies')
        ev('window.unfilteredPies=bg.canvas.toDataURL();true')
        click('#areas')
        before=p.inner_text('#detail')
        if not mobile:
            csv=download('#saveHistory')
        click('#legToggle')
        click('#blendMode')
        p.fill('#blendSearch','xyzzy')
        assert p.is_visible('#blendEmpty')
        p.fill('#blendSearch','romani')
        assert p.is_visible('#blendKeys [value=ro]') and p.is_hidden('#blendKeys [value=hu]')
        toggle('ro')
        p.fill('#blendSearch','')
        toggle('hu')
        assert p.inner_text('#detail')==before
        assert p.inner_text('#blendBadge')=='−2' and p.locator('#keys [data-key=hu]').count()==0
        check_area()
        assert ev("""()=>{
          const r=[2001,'X','t',9,['ro',7,'de',2,'hu',1,'sk',1]];
          return mixColor(r)==='rgb(49,133,164)'&&mixColor([0,'N','t',1,['hu',1]])==='rgb(209,212,210)'&&
            mixColor([0,'N','t',2,['hu',1,'ro',1]])==='rgb(209,212,210)'&&r[4].length===8
        }""")
        click('#legToggle')
        if not mobile:
            assert download('#saveHistory')==csv
            png=download('#saveMap')
            assert png.startswith(b'\x89PNG')
            assert struct.unpack('>I',png[20:24])[0]==ev("(H+170+($('lauCredit').hidden?0:20))*Math.max(2,Math.min(4,Math.floor(5600/W)))")
        click('#pies')
        click('#legToggle')
        assert p.is_hidden('#legendMode') and p.is_hidden('#blendBadge')
        assert p.is_visible('#allKeys [data-key=hu]') and ev('bg.canvas.toDataURL()===window.unfilteredPies')
        click('#legToggle')
        click('#historic')
        check_area()
        click('#plot [aria-label^="1948 "]')
        assert ev('selectedTile.r[3]===82282')
        check_area()
        print(width,'Oradea, partial coverage, unchanged pie pixels and totals verified',flush=True)
        # Highlighting one of the omitted groups uses its real share.
        click('#legToggle')
        click('#highlightMode')
        click('#allKeys [data-key=hu]')
        assert ev("key==='hu'&&Math.abs(selectedTile.value-52541/82282)<1e-10&&$('blendBadge').hidden")
        click('#legToggle')
        click('#blendMode')
        assert ev("!key&&excludedColors.size===2")
        click('#legToggle')
        check_area()
        for name in ['regions-1910','regions-1910-historical']:
            preset(name)
            assert ev('regionalView()')
            check_area()
        preset('europe-1910')
        def check_grid(expected):
            # Oradea has three groups in this HEG cell. Check the actual
            # raster and the untouched cell readings behind the tooltip.
            assert ev("""expected=>{
              const lon=21.94,lat=47.05,idx=cellAt(lon,lat),x=idx%1121;
              const y=Array.from({length:2160},(_,i)=>i).find(i=>cellAt(lon,latAt(-120+(i+.5)/24))===idx);
              const pixel=gridCanvas.getContext('2d').getImageData(x,y,1,1).data;
              return expected.every((n,i)=>Math.abs(n-pixel[i])<=1)&&pixel[3]===216&&
                JSON.stringify(gridInfo(lon,lat))==='[["ro",613],["hu",375],["de",12]]'
            }""",expected)
        check_grid([52,121,173])
        click('#legToggle')
        toggle('de')
        check_grid([209,212,210])
        toggle('de')
        check_grid([52,121,173])
        click('#resetBlend')
        check_grid([228,151,56])
        assert ev("!excludedColors.size&&$('blendBadge').hidden&&$('resetBlend').disabled")
        click('#legToggle')
        preset('oradea-1977')
        click('#areas')
        assert ev("mixColor(selectedTile.r)==='rgb(227,144,56)'")
        p.select_option('#nameLanguage','hu')
        click('#legToggle')
        assert p.inner_text('#blendMode')=='Színkeverés'
        click('#blendMode')
        p.fill('#blendSearch','roman')
        toggle('ro')
        assert ev("excludedColors.has('ro')&&$('keyPopup').scrollWidth<=$('keyPopup').clientWidth")
        click('#resetBlend')
        assert not errors,errors
        print(width,'Highlight, both regional layouts, estimate pixels, reset and localized search verified',flush=True)
        p.context.close()
