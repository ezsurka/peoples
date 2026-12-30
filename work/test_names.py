"""Interface language, place labels, persistence and alternate-name searches."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page, wait_for_map

target=sys.argv[1] if len(sys.argv)>1 else '../index.html'
url=target if target.startswith('http') else Path(target).resolve().as_uri()
with sync_playwright() as pw:
    for w,h in [(1460,950),(390,844)]:
        mobile=w<500
        p=atlas_page(pw, url, viewport={'width':w,'height':h},is_mobile=mobile,has_touch=mobile)
        errors=[]
        p.on('pageerror',lambda e: errors.append(str(e)))
        # Record the actual canvas lettering and halo, including exported maps.
        p.add_init_script("""{
          window.lettering=new Map();
          for(const method of ['fillText','strokeText']){
            const proto=CanvasRenderingContext2D.prototype,draw=proto[method];
            proto[method]=function(text,...args){
              lettering.set([this.canvas.id,method,text].join('|'),this.font);
              return draw.call(this,text,...args)
            }
          }
        }""")
        if url.startswith('file:'):p.context.set_offline(True)
        p.goto(url+'#oradea-1977-historic',timeout=120000)
        def ready():
            p.wait_for_function("()=>$('loading').hidden||!$('loading').querySelector('.spinner')",timeout=120000)
            assert p.is_hidden('#loading'),(p.inner_text('#loading'),errors)
        ready()
        ev=p.evaluate
        def sync():
            wait_for_map(p, '!drawId&&!dirty&&!motion&&!sliding',timeout=30000)
            assert not errors,errors

        def drawn(title,italic):
            fonts=ev("""t=>['strokeText','fillText'].map(m=>lettering.get('labelInk|'+m+'|'+t))""",title)
            assert fonts[0] and fonts[0]==fonts[1] and fonts[0].startswith('italic ')==italic,(title,fonts)

        def check(lang,title,sub):
            ev("lettering.clear()")
            p.select_option('#nameLanguage',lang,timeout=7500)
            sync()
            drawn(title,lang in ('hu','de'))
            assert ev("getComputedStyle(document.querySelector('#detail h2')).fontStyle==='normal'")
            ui=ev("""()=>[document.documentElement.lang,$('nameLanguage').options[0].text,
                document.querySelector('.brand h1').textContent,$('query').placeholder,
                $('layers').getAttribute('aria-label'),$('number').textContent,
                $('data').title,$('contact').title,$('legend').querySelector('#legToggle span').textContent]""")
            expected={
                'en':['Peoples of Europe','Search places','Map layers','Count','Data','Contact','Legend'],
                'hu':['Európa népei','Település keresése','Térképrétegek','Létszám','Adatok','Kapcsolat','Jelmagyarázat'],
                'de':['Völker Europas','Orte suchen','Kartenebenen','Anzahl','Daten','Kontakt','Legende'],
                'ro':['Popoarele Europei','Caută localități','Straturi de hartă','Număr','Date','Contact','Legendă']
            }
            assert ui==[lang,'English',*expected[lang]],ui
            actual=ev("""()=>[document.querySelector('#detail h2').textContent,
                Array.from(document.querySelectorAll('#placeAliases bdi'),n=>n.firstChild.data).slice(0,2).join(', '),$('nameCode').textContent.toLowerCase(),
                document.body.scrollWidth<=innerWidth+1,
                areaName(selectedTile||mapped.find(a=>a.p===selected))]""")
            assert actual==[title,sub,lang,True,title],actual
            line=p.locator('#placeAliases')
            assert line.get_attribute('aria-expanded')=='false'
            assert line.locator('.ellipsis').count()==1
            assert ev("getComputedStyle($('placeAliases')).whiteSpace==='nowrap'")
            short_height=line.bounding_box()['height']
            (line.tap if mobile else line.click)()
            assert line.get_attribute('aria-expanded')=='true'
            assert line.locator('.ellipsis').count()==0
            assert line.bounding_box()['height']>short_height
            items=line.locator('bdi').evaluate_all("nodes=>nodes.map(n=>[n.lang,n.firstChild.data,n.title])")
            assert len(items)==len(set(n for k,n,l in items)) and len(items)>=12
            languages=[l for k,n,labels in items for l in labels.split(', ')]
            assert len(languages)==len(set(languages))
            assert set(ev("['ru','uk','yi'].map(languageLabel)")).issubset(languages)
            assert title not in {n for k,n,l in items}
            assert items[0][1]==sub.split(', ')[0]
            ranking=[n for k,n,l in items if k in ('hu','sk','de')]
            assert ranking==[name for name in ['Nagyvárad','Veľký Varadín','Großwardein'] if name!=title],items
            assert ev("getComputedStyle($('placeAliases')).whiteSpace==='normal' && $('placeAliases').scrollWidth<=$('placeAliases').clientWidth")
            (line.tap if mobile else line.click)()
            assert line.get_attribute('aria-expanded')=='false'
            assert 'Oradea-Mare' in p.inner_text('.names')
            assert 'Oradia' in p.inner_text('.names')
            assert 'Nagyvárad' in p.inner_text('.names')
            assert ev("document.querySelector('#nameLanguage').getBoundingClientRect().width>40")
        sync()
        assert ev("""[...document.fonts].filter(f=>f.family==='Source Sans'&&f.style==='italic'&&f.status==='loaded').length===2""")
        for style in ('historic','areas','pies'):
            (p.tap if mobile else p.click)('#'+style,timeout=10000)
            sync()
            snapshot=ev("[selected[6],year,preferredYear,(selectedTile?.r||choose(selected,year))[3]]")
            check('ro','Oradea','Nagyvárad, Veľký Varadín')
            check('hu','Nagyvárad','Oradea, Veľký Varadín')
            check('de','Großwardein','Oradea, Nagyvárad')
            check('en','Oradea','Nagyvárad, Veľký Varadín')
            assert ev("[selected[6],year,preferredYear,(selectedTile?.r||choose(selected,year))[3]]")==snapshot
            print(w,style,snapshot,'title, aliases and order verified',flush=True)
        p.select_option('#nameLanguage','hu');sync()
        assert ev("""()=>{
          const label=id=>placeLabel(byID.get(id));
          return !label('M2700001').italic&&!label('M2710003').italic&&
            label('M3310000').italic&&label('M0707032').italic&&
            !placeLabel(['No alternate','','',0,0,[],'dummy']).italic
        }""")
        ev('lettering.clear()')
        p.click('#est');sync()
        drawn('Nagyvárad',True)
        drawn('Debrecen',False)
        p.select_option('#nameLanguage','fr');sync()
        assert ev("placeLabel(byID.get('CH2701')).text==='Bâle'&&!placeLabel(byID.get('CH2701')).italic")
        p.select_option('#nameLanguage','en');sync()
        p.click('#cens');sync()
        assert ev("""()=>{
          const describe=(code,de,hu)=>{
            const p=[...byID.get('M3700001')];
            p[5]=[[2040,'L','',100,['de',hu,'hu',de]],[2030,'N','',100,['de',de,'hu',hu]],
              [2020,'N','',100,['de',hu,'hu',de]]];
            return orderedNames(p,code).alternatives.map(a=>a.text).slice(0,2).join(', ')
          };
          return ['ro','en'].every(code=>describe(code,80,20)==='Großwardein, Nagyvárad'&&
            describe(code,20,80)==='Nagyvárad, Großwardein'&&describe(code,50,50)==='Großwardein, Nagyvárad')
        }""")
        # Older censuses still use today's language rule, including the
        # constituent settlements drawn separately at close zoom.
        if not mobile:
            p.click('#historic');sync()
            p.select_option('#jump','oradea-1977');sync()
            p.click('#plot [aria-label^="1941 "]');sync()
            for _ in range(10):
                if ev('z>=1800'):break
                p.click('#plus');sync()
            for lang,names in [('hu',('Nagyvárad','Biharpüspöki','Váradszőllős')),
                               ('ro',('Oradea','Episcopia Bihorului','Seleuș'))]:
                ev('lettering.clear()')
                p.select_option('#nameLanguage',lang);sync()
                for name in names:drawn(name,lang=='hu')
            p.select_option('#nameLanguage','en');sync()
        p.select_option('#jump','transylvania-1910')
        sync()
        for style in ('historic','areas','pies'):
            (p.tap if mobile else p.click)('#'+style,timeout=10000)
            sync()
            assert p.inner_text('#detail h2')=='Cluj-Napoca'
            assert ev("""()=>{
                const r=nameRanking(areaProfile(selectedTile));
                const names=[...document.querySelectorAll('#placeAliases bdi')].map(e=>e.firstChild.data);
                const header=$('namePicker').getBoundingClientRect(),sub=$('subscribe').getBoundingClientRect();
                return r[0]===2021&&r[1]==='N'&&year===1910&&names[0]==='Kolozsvár'&&names[1]==='Klausenburg'&&
                  header.left>=sub.right&&Math.abs(header.top-sub.top)<2
            }""")
        print(w,'Cluj-Napoca name order from 2021 verified in all three views of 1910')
        p.click('#historic')
        p.fill('#query','Frauenkirchen')
        p.wait_for_selector('#result0')
        p.click('#result0')
        sync()
        p.select_option('#nameLanguage','de')
        sync()
        assert p.inner_text('#detail h2')=='Frauenkirchen'
        line=p.locator('#placeAliases')
        assert line.get_attribute('aria-expanded')=='false'
        assert line.locator('.ellipsis').count()==1
        if mobile:line.tap()
        else:
            line.focus()
            p.keyboard.press('Enter')
        assert line.get_attribute('aria-expanded')=='true'
        assert {n for n in line.locator('bdi').evaluate_all('nodes=>nodes.map(n=>n.firstChild.data)')}=={'Svetica za jezerom','Boldogasszony','Фрауэнкирхен'}
        assert ev("document.body.scrollWidth<=innerWidth")
        print(w,'Frauenkirchen inline names verified')
        p.select_option('#nameLanguage','hu')
        sync()
        p.fill('#query','Großwardein')
        p.wait_for_selector('#result0',timeout=5000)
        assert 'Nagyvárad' in p.inner_text('#result0')
        p.click('#result0')
        sync()
        if not mobile:
            p.reload(timeout=120000)
            ready()
            sync()
            assert ev("nameLanguage==='hu'&&$('nameCode').textContent.toLowerCase()==='hu'&&$('nameLanguage').value==='hu'")
            assert p.inner_text('.brand h1')=='Európa népei'
            assert p.get_attribute('#query','placeholder')=='Település keresése'
            p.click('#download')
            assert p.inner_text('#modalHead h2')=='Exportálás'
            assert 'Térkép képként' in p.inner_text('#saveMap')
            for action in ('saveMap','saveSheet'):
                if action=='saveSheet':p.click('#download')
                ev("lettering.clear()")
                with p.expect_download(timeout=60000) as item:
                    p.click('#'+action)
                assert item.value.path().stat().st_size>10000
                assert ev("lettering.get('|strokeText|Nagyvárad')?.startsWith('italic ')"),action
            p.click('#regional')
            sync()
            assert p.get_attribute('#query','placeholder')=='Régió keresése'
            assert p.inner_text('#regionOptions button[data-layout=modern]')=='Mai területek'
            p.select_option('#nameLanguage','en')
            sync()
            assert p.get_attribute('#query','placeholder')=='Search regions'
            assert p.inner_text('#regionOptions button[data-layout=modern]')=='Present territories'
        assert not errors,errors
        p.context.close()
