"""Exercise browser entry points on desktop and a touch layout without any network."""
from playwright.sync_api import sync_playwright
from pathlib import Path
import tempfile,sys,struct,csv
target=Path(sys.argv[1] if len(sys.argv)>1 else '../index.html').resolve().as_uri()
def run():
    with sync_playwright() as pw, tempfile.TemporaryDirectory() as td:
        b=pw.chromium.launch()
        errors=[];web=[]
        def start(width,height,phone=False,hash=''):
            page=b.new_page(viewport={'width':width,'height':height},is_mobile=phone,has_touch=phone,accept_downloads=True)
            page.context.set_offline(True)
            page.on('pageerror',lambda err:errors.append(str(err)))
            page.on('console',lambda msg:errors.append(msg.text) if msg.type=='error' else None)
            page.on('request',lambda r:web.append(r.url[:100]) if r.url.startswith('http') else None)
            page.set_default_timeout(12000)
            page.goto(target+hash)
            page.wait_for_selector('#loading',state='hidden')
            page.wait_for_timeout(160)
            return page
        p=start(1440,900)
        ev=p.evaluate
        def see(s,sel='#detail'):
            value=p.locator(sel).inner_text()
            assert s in value,(s,value[:350])
        def click(s):
            p.locator(s).click()
        def search(n):
            p.fill('#query',n)
            p.wait_for_selector('#result0')
            p.press('#query','Enter')
        def preset(v):
            p.select_option('#jump',v)
            p.wait_for_timeout(160)
        def save(action):
            click('#download')
            with p.expect_download(timeout=30000) as f:click('#'+action)
            downloaded=f.value
            path=Path(td)/downloaded.suggested_filename
            downloaded.save_as(path)
            assert path.stat().st_size>100
            if action in ('saveMap','saveSheet'):
                assert path.read_bytes()[:8]==b'\x89PNG\r\n\x1a\n'
                return struct.unpack('>II',path.read_bytes()[16:24])
            with open(path,encoding='utf-8-sig') as file:return list(csv.DictReader(file))
        see('Cluj-Napoca');see('60,808');see('50,704')
        assert ev("all.length===30837 && grouped && steps.length>12 && steps.length<27 && !steps.some(t=>firstYear(t)===1885) && years.length===70 && hit.length>4000")
        assert ev("labelHits.some(h=>h.item.p[0]==='Budapest')")
        click('#more');assert p.locator('.share').count()==11;click('#more')
        click('#layers');click('#aliases');see('Kolozsvár','#detail h2');click('#aliases')
        p.select_option('#borders','modern');see('Modern','#carto')
        p.select_option('#borders','auto');click('#layers')
        click('#legToggle');click('#allKeys [data-key=hu]');assert ev("key==='hu'")
        click('#legToggle');click('#clearKey');assert ev("!key")
        click('#expand');assert ev("document.body.classList.contains('wide')");click('#expand')
        search('Nagyvarad');see('Oradea','#detail h2')
        search('Kolozsvar');see('Cluj-Napoca','#detail h2')
        click('#percent');click('#plot [aria-label^="1992"]')
        see('328,602');see('248,572');see('74,871')
        click('#other');see('251,697');see('Mother tongue')
        click('#layers');p.select_option('#basis','eth');click('#layers');see('248,572')
        click('#record');see('Árpád E. Varga','#dialog')
        assert p.locator('#modalContent a').first.get_attribute('href').endswith('cjetn02.pdf#page=2')
        click('#toSources');click('[data-section=limits]');assert p.locator('[data-goto]').count()==70
        click('[data-section=map]');see('CShapes','#dialog');click('#dismiss')
        click('#archive');see('1495','#dialog');click('[data-ri="0"]')
        assert p.locator('#rowStats .share').count()>2
        p.select_option('#series','1');click('[data-ri="9"]');see('Romanian','#rowStats');click('#dismiss')
        print('Search, place chart, measures, sources and historical summaries OK',flush=True)
        preset('galicia-1900');see('Lviv');see('159,877');see('1900–1905','#yearLabel')
        preset('bohemia-1910');see('223,741');see('2,570')
        click('#layers');p.select_option('#austria','district')
        assert ev("all.length===16625 && all.filter(a=>a.r[2]==='at').length===370")
        p.select_option('#austria','local');click('#layers')
        assert ev("all.length===30837 && all.filter(a=>a.r[2]==='at').length===141")
        preset('balkans-1990');see('Sarajevo');see('416,497');see('1991','.stamp')
        see('1990–1995','#yearLabel')
        assert ev("shownYears().join(',')==='1990,1991,1992,1993,1994' && choose(byID.get('MK785842'),year)[0]===1994")
        assert ev("all.some(a=>a.r[0]===1990) && all.some(a=>a.r[0]===1992)")
        click('#record');see('Population Statistics','#dialog');see('city parts','#dialog');click('#dismiss')
        years_in_map={row['year'] for row in save('saveView')}
        assert {'1991','1992','1994'}<=years_in_map, years_in_map
        x,y=ev("""()=>{const a=hit.find(a=>a.r[0]===1992&&a.x>80&&a.x<W-135&&a.y>100&&a.y<H-120&&at(a.x,a.y)===a&&at(Math.round(a.x),Math.round(a.y))===a);return [a.x,a.y]}""")
        p.mouse.move(x,p.locator('#symbols').bounding_box()['y']+y);see('1992','#hint')
        click('#period');click('#earlier');see('1989–1994','#yearLabel')
        assert ev("choose(byID.get('MK785842'),year)[0]===1991")
        click('#align');click('[data-exact="1991"]')
        assert ev("!grouped && all.every(a=>a.r[0]===1991)")
        click('#period');click('#five');click('#period')
        assert ev('grouped && all.length===34649')
        click('#next');see('2000–2005','#yearLabel')
        if ev('steps.some(t=>firstYear(t)===2005)'):
            click('#next');see('2005–2010','#yearLabel')
        click('#next');see('2010–2015','#yearLabel')
        assert ev("all.length===48849 && choose(selected,year)[0]===2013")
        click('#next');assert ev("shownYears().join(',')==='2020,2021,2022,2023,2024'")
        search('Cegrane');click('#plot [aria-label^="1991"]');see('boycott','.caution')
        assert any('boycott' in row['notes'] and row['year']=='1991' for row in save('saveHistory'))
        preset('greece-1928');see('244,680');see('Reported language')
        preset('balkans-2020');see('143,469');see('2024','.stamp')
        print('Austrian local and district layers, Balkans, shift and exact year OK',flush=True)
        preset('transylvania-1992');assert ev('year===1992 && all.length===34649 && grouped')
        rows=save('saveHistory')
        assert any(r['count']=='74871' and r['year']=='1992' and r['category']=='Hungarian' for r in rows)
        assert all(r['link'].startswith('https:') for r in rows)
        dims=save('saveMap');assert dims[0]>3500 and dims[1]>3000
        print('PNG',dims,'place CSV',len(rows),'rows',flush=True)
        assert save('saveSheet')==(5760,4000)
        preset('cluj');startz=ev('z')
        click('#plus');assert ev('z')>startz;click('#minus')
        box=p.locator('#symbols').bounding_box();mx=int(box['width']/2);my=int(box['y']+box['height']/2)
        p.mouse.move(mx,my);p.mouse.wheel(0,-210)
        p.wait_for_timeout(240);assert ev('z')>startz
        c=ev('cx');p.mouse.down();p.mouse.move(mx+95,my+35,steps=6);p.mouse.up()
        p.wait_for_timeout(200)
        assert ev('cx')<c
        x,y,name,tot=ev("""()=>{const a=hit.find(a=>a.r[3]<1000&&a.x>100&&a.x<W-110&&a.y>110&&a.y<H-120&&at(a.x,a.y)===a&&at(Math.round(a.x),Math.round(a.y))===a);return [a.x,a.y,a.p[0],a.r[3].toLocaleString('en-US')]}""")
        p.mouse.move(x,box['y']+y);see(name,'#hint')
        p.mouse.click(x,box['y']+y);see(name,'#detail h2');see(tot)
        small=save('saveView')
        assert any(row['place']==name for row in small)
        print('Zoom, drag, click on village',name,tot,'viewport CSV',len(small),'rows',flush=True)
        preset('empire-1910');see('Vienna');see('1,834,436');see('Language of daily use')
        preset('budapest-1949');see('1,057,912');assert ev('all.length===6400')
        assert ev('!steps.includes(1953)&&steps.includes(1960)')
        click('#next');assert ev('year===1960')
        click('#plot [aria-label^="1960"]');see('1,804,606');assert ev('all.length===3115')
        click('#plot [aria-label^="1949"]');assert ev('all.length===24')
        click('#limitedArea');assert ev("activeArea==='bud'")
        preset('slovakia-1930');see('Bratislava');see('123,844');click('#notes')
        see('Gyurgyík','#dialog');assert '#record-' in p.locator('#modalContent a').first.get_attribute('href');click('#dismiss')
        preset('vojvodina-1921');see('Subotica');see('90,961')
        preset('transylvania-1992');click('#playPlace');p.wait_for_function('year!==1992');click('#play')
        assert ev('year===2002 && !playTimer')
        prev=ev('steps[adjacentStep(-1)]')
        click('#prev');assert ev('year')==prev
        p.mouse.move(600,855);p.mouse.wheel(0,125);p.wait_for_timeout(280);assert ev('year===2002')
        following=ev('steps[adjacentStep(1)]')
        click('#play');p.wait_for_function('year!==2002');click('#play');assert ev('year')==following and not ev('playTimer')
        p.press('#year','Home');assert ev('year===1850');p.press('#year','End');assert ev('year===steps.at(-1)')
        search('Budapest');see('multiple answers')
        click('#other');see('Mother tongue');see('1,368,763')
        assert not p.locator('.donut').count()
        preset('europe-1910');assert ev("mode==='e' && year===1910 && activeArea==='europe'")
        see('Map evidence');see('Romanian')
        p.press('#year','Home');assert ev('year===1886')
        p.press('#year','End');assert ev('year===2020')
        p.press('#year','ArrowLeft');assert ev('year===2019')
        p.wait_for_timeout(230)
        (px,py)=ev('screen(2.35,merc(48.86))')
        p.mouse.click(px,box['y']+py);see('French');rows=save('saveGrid');assert any(r['group']=='French' for r in rows)
        click('#cens');assert ev("mode==='c' && year===2019")
        print('Census and estimate timelines, play, wheel, grid, downloads OK',flush=True)
        assert not errors,errors
        p.close()
        p=start(390,844,True,'#transylvania-1992');ev=p.evaluate
        see('328,602');assert ev("year===1992 && activeArea==='trans'")
        assert ev('document.body.scrollWidth <= innerWidth+1')
        p.tap('#next');assert ev('periodTitle()==="2000–2005" && all.length===71921')
        p.tap('#prev');p.tap('#period');p.tap('[data-exact="1992"]')
        assert ev('!grouped && year===1992 && all.length===13493')
        p.tap('#layers');assert p.is_visible('#settings')
        p.tap('#layers');p.tap('#query');p.fill('#query','Nagyvarad');p.tap('#result0')
        see('Oradea','#detail h2')
        p.wait_for_timeout(500);assert ev('scrollY>0')
        p.tap('#sources');see('Sources & methods','#dialog');p.tap('#dismiss')
        p.tap('#est');assert ev("mode==='e'")
        p.tap('#cens');p.tap('#fit')
        assert not errors,errors
        assert not web,web
        print('390 × 844 touch layout OK. No external requests or JS errors.',flush=True)
        b.close()
if __name__=='__main__':run()

