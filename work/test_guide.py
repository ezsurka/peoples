"""Exercise the homepage guide and its shortcuts against a served build."""
import sys
from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page, wait_for_map

if len(sys.argv)>1:
    url=sys.argv[1]
else:
    # Serve the local web build on an ephemeral port. File URLs are the
    # offline edition, where the guide is available only on request.
    import atexit,threading
    from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
    class AtlasPage(SimpleHTTPRequestHandler):
        def __init__(self,*args,**kwargs):
            super().__init__(*args,directory='../public',**kwargs)
        def log_message(self,*args):pass
    server=ThreadingHTTPServer(('127.0.0.1',0),AtlasPage)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    atexit.register(server.shutdown)
    url=f'http://127.0.0.1:{server.server_port}/'

with sync_playwright() as pw:
    for width,height in [(1440,900),(360,670)]:
        mobile=width<500
        p=atlas_page(pw, url, viewport=dict(width=width,height=height),is_mobile=mobile,has_touch=mobile,reduced_motion='reduce')
        errors=[]
        p.on('pageerror',lambda e: errors.append(str(e)))
        ev=p.evaluate
        click=p.tap if mobile else p.click
        guide='#dialog[open] #atlasGuide'

        def loaded():
            p.wait_for_selector('#loading',state='hidden',timeout=150000)
            wait_for_map(p, '!drawId&&!dirty&&!motion&&!sliding')
            assert not errors,errors

        def shortcut(control):
            if not p.is_visible(guide):click('#guide')
            click('[data-tool="'+control+'"]')

        # Pause both the download and the final initial draw.
        p.add_init_script("""{
            if(!sessionStorage.getItem('returnVisit')){
                sessionStorage.setItem('returnVisit','yes');
                window.assetCount=0;
                const fetchAsset=window.fetch,waiting=new Promise(resolve=>window.releaseAssets=resolve);
                window.fetch=async(...args)=>{if(!String(args[0]).includes('/assets/languages/')){window.assetCount++;await waiting}return fetchAsset(...args)}
                // Hold the map font until the data is ready to draw.
                const load=FontFaceSet.prototype.load;
                FontFaceSet.prototype.load=async function(font, text){
                    if (font.startsWith('italic 600 14px')) {
                        await new Promise(resolve=>window.releaseDrawing=resolve);
                    }
                    return load.call(this,font,text)
                }
            }
        }""")
        p.goto(url,wait_until='domcontentloaded',timeout=120000)
        p.wait_for_selector(guide)
        assert p.is_checked('#guideAuto') and p.is_visible('#loadMap')
        assert not p.is_visible('#openMap') and not p.is_visible('#guideProgress')
        assert ev("document.activeElement.id==='dismiss'&&!ready")
        # Switch languages before census data arrive, including the RTL
        # layout. The footer and close button must remain accessible.
        assert ev("Object.keys(catalogue.strings).length===0")
        assert ev("""async()=>{
            const dialog=$('dialog'),body=document.querySelector('.guideBody');
            const picker=$('guideLanguage');
            for(const code of Object.keys(catalogue.languages)){
                await loadLanguage(code);
                picker.value=code;
                picker.dispatchEvent(new Event('change'));
                if($('modalTitle').innerText!==tr('How to use the atlas')||
                   body.scrollWidth>body.clientWidth+1||dialog.scrollWidth>dialog.clientWidth+1||
                   dialog.scrollHeight>dialog.clientHeight+1||$('guideAuto').offsetHeight<10)
                    throw Error('Guide title or layout in '+code+' at '+innerWidth)
            }
            const bottom=dialog.getBoundingClientRect().bottom;
            body.scrollTop=body.scrollHeight;
            const visible=$('loadMap').getBoundingClientRect().bottom<=bottom&&
                  $('dismiss').getBoundingClientRect().top>=dialog.getBoundingClientRect().top;
            body.scrollTop=0;
            return visible&&body.scrollWidth===body.clientWidth
        }""")
        p.select_option('#guideLanguage','hu')
        assert 'atlasz' in p.inner_text('#modalTitle') and ev("nameLanguage==='hu'")
        p.uncheck('#guideAuto')
        assert ev("assetCount===0&&bytesLoaded===0&&!atlasLoaded")
        if mobile:
            click('#loadMap')
            assert not p.is_visible('#loadMap') and p.is_visible('#guideProgress')
        else:
            shortcut('historic')
            assert not p.is_visible(guide)
        p.wait_for_function('assetCount>0')
        ev("releaseAssets()")
        p.wait_for_function("ready&&typeof releaseDrawing==='function'",timeout=150000)
        if mobile:
            assert p.is_visible(guide) and p.is_visible('#guideProgress')
            assert not p.is_visible('#openMap')
        ev('releaseDrawing()')
        loaded()
        if mobile:
            assert p.is_visible(guide) and p.is_visible('#openMap') and not p.is_visible('#guideProgress')
            click('#openMap')
            assert not p.is_visible(guide)
        assert p.input_value('#nameLanguage')=='hu'
        if not mobile:assert ev('historicTiles')
        assert ev("""()=>{
          const b=$('guide').getBoundingClientRect();
          return $('guide').contains(document.elementFromPoint(b.x+b.width/2,b.y+b.height/2))
        }""")
        click('#guide')
        assert not p.is_checked('#guideAuto') and not p.is_visible('#guideProgress')
        p.select_option('#guideLanguage','en')
        assert p.inner_text('#modalTitle')=='How to use the atlas'
        p.keyboard.press('Escape')
        p.wait_for_selector(guide,state='hidden')
        assert ev("document.activeElement.id==='guide'") or mobile
        p.reload(wait_until='domcontentloaded',timeout=120000)
        loaded()
        assert not p.is_visible('#dialog') and p.input_value('#nameLanguage')=='en'
        print(width,'startup, drawing, language, dismissal, reload and toolbar OK',flush=True)

        for control,condition in [('regional','regionalView()'),
                ('areas',"mode==='c'&&requestedStyle==='area'"),('historic','historicTiles'),
                ('pies',"mode==='c'&&requestedStyle==='pie'")]:
            shortcut(control)
            loaded()
            assert ev(condition) and not p.is_visible('#dialog'),control
        shortcut('query')
        assert ev("document.activeElement.id==='query'")
        p.fill('#query','Nagyvárad')
        p.wait_for_selector('#result0')
        p.press('#query','Enter')
        loaded()
        assert p.inner_text('#detail h2')=='Oradea'
        for control,pop in [('period','#periodPopup'),('legToggle','#keyPopup'),('layers','#settings')]:
            shortcut(control)
            assert p.is_visible(pop),pop
            p.keyboard.press('Escape')
        for control,title in [('sources','Sources & methods'),('download','Export')]:
            shortcut(control)
            p.wait_for_function("!$('indexPending')")
            assert not errors,errors[:1]
            assert p.inner_text('#modalTitle')==title,(control,p.inner_text('#modalTitle'))
            click('#dismiss')
        click('#guide')
        p.check('#guideAuto')
        click('#dismiss')
        assert not p.is_visible('#dialog')
        p.goto(url+'#oradea-1977-historic',timeout=120000)
        p.reload(wait_until='domcontentloaded',timeout=120000)
        loaded()
        assert not p.is_visible('#dialog') and ev("selected[6]==='M3700001'&&historicTiles&&year===1977")
        click('#guide')
        assert p.is_checked('#guideAuto')
        click('#openMap')
        assert ev("selected[6]==='M3700001'&&historicTiles&&year===1977")
        assert not errors,errors
        print(width,'all four views, tools, deep links and returning to the map OK',flush=True)
        p.context.close()
