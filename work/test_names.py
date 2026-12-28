"""Place labels, sorting, persistence and alternate-name searches in all map styles."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

target=sys.argv[1] if len(sys.argv)>1 else '../index.html'
url=target if target.startswith('http') else Path(target).resolve().as_uri()
with sync_playwright() as pw:
    browser=pw.chromium.launch()
    for w,h in [(1460,950),(390,844)]:
        mobile=w<500
        p=browser.new_page(viewport={'width':w,'height':h},is_mobile=mobile,has_touch=mobile)
        errors=[]
        p.on('pageerror',lambda e: errors.append(str(e)))
        if url.startswith('file:'):p.context.set_offline(True)
        p.goto(url+'#oradea-1977-historic',timeout=120000)
        def ready():
            p.wait_for_function("()=>$('loading').hidden||!$('loading').querySelector('.spinner')",timeout=120000)
            assert p.is_hidden('#loading'),(p.inner_text('#loading'),errors)
        ready()
        ev=p.evaluate
        def sync():
            p.wait_for_function('!drawId&&!dirty&&!motion&&!sliding',timeout=30000)
            assert not errors,errors

        def check(lang,title,sub):
            p.select_option('#nameLanguage',lang,timeout=7500)
            sync()
            actual=ev("""()=>[document.querySelector('#detail h2').textContent,
                Array.from(document.querySelectorAll('#placeAliases bdi'),n=>n.firstChild.data).slice(0,2).join(', '),$('aliases').value,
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
            assert 'Russian' in languages and 'Ukrainian' in languages and 'Yiddish' in languages
            assert title not in {n for k,n,l in items}
            if lang=='en':
                first=[labels.split(', ')[0] for _,_,labels in items]
                assert first==sorted(first),first
            else:
                assert items[0][1]==sub.split(', ')[0]
            assert ev("getComputedStyle($('placeAliases')).whiteSpace==='normal' && $('placeAliases').scrollWidth<=$('placeAliases').clientWidth")
            (line.tap if mobile else line.click)()
            assert line.get_attribute('aria-expanded')=='false'
            assert 'Oradea-Mare' in p.inner_text('.names')
            assert 'Oradia' in p.inner_text('.names')
            assert 'Nagyvárad' in p.inner_text('.names')
            assert ev("document.querySelector('#nameLanguage').getBoundingClientRect().width>40")
        sync()
        for style in ('historic','areas','pies'):
            (p.tap if mobile else p.click)('#'+style,timeout=10000)
            sync()
            snapshot=ev("[selected[6],year,preferredYear,(selectedTile?.r||choose(selected,year))[3]]")
            check('ro','Oradea','Nagyvárad, Großwardein')
            check('hu','Nagyvárad','Oradea, Großwardein')
            check('de','Großwardein','Oradea, Nagyvárad')
            check('en','Oradea','Großwardein, Nagyvárad')
            assert ev("[selected[6],year,preferredYear,(selectedTile?.r||choose(selected,year))[3]]")==snapshot
            print(w,style,snapshot,'title, aliases and order verified',flush=True)
        assert ev("""()=>{
          const p=byID.get('M3700001');
          const describe=(code,de,hu)=>orderedNames(p,[0,0,0,0,['hu',hu,'de',de]],code).alternatives.map(a=>a.text).slice(0,2).join(', ');
          return describe('ro',80,20)==='Großwardein, Nagyvárad'&&
            describe('ro',20,80)==='Nagyvárad, Großwardein'&&
            describe('en',20,80)===describe('en',80,20)
        }""")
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
        p.click('#layers')
        p.select_option('#aliases','hu')
        p.click('#layers')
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
            assert ev("nameLanguage==='hu'&&$('aliases').value==='hu'&&$('nameLanguage').value==='hu'")
        assert not errors,errors
        p.close()
    browser.close()
