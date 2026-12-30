"""Verify the full municipal tables and the regressions behind the change audit."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

target=sys.argv[1] if len(sys.argv)>1 else '../index.html'
url=target if target.startswith('http') else Path(target).resolve().as_uri()

with sync_playwright() as pw:
    browser=pw.chromium.launch()
    for w,h in [(1400,950),(390,844)]:
        mobile=w<500
        p=browser.new_page(viewport={'width':w,'height':h},is_mobile=mobile,has_touch=mobile)
        if url.startswith('file:'):p.context.set_offline(True)
        errors=[]
        p.on('pageerror',lambda e: errors.append(str(e)))
        p.goto(url+'#croatia-2021-historic',timeout=90000)
        p.wait_for_selector('#loading',state='hidden',timeout=90000)
        ev=p.evaluate
        def sync():
            assert not errors,errors[:1]
            p.wait_for_function('ready&&!motion&&!drawId&&!dirty&&!sliding',timeout=30000)
        def click(s):
            (p.tap if mobile else p.click)(s,timeout=14000)
            sync()
        def visit(t):
            p.select_option('#jump','croatia-'+str(t))
            sync()
        def totals():
            return ev("""()=>{
              const a=mapped.filter(x=>x.outline?.co==='HR');
              const parts=a.flatMap(q=>q.parts||[q]);
              if(a.some(x=>x.r[3]!==responseTotal(x.r[4]))||new Set(a.map(geometryID)).size!==a.length||
                 new Set(parts.map(x=>x.p)).size!==parts.length)throw Error('Invalid map totals');
              return [a.length,a.reduce((n,x)=>n+x.r[3],0),selectedTile?.r[3],tileByID.get('UHR21_04685')?.r[3],tileByID.get('UHR21_03824')?.r[3]]
            }""")
        sync()
        assert ev("historicTiles&&comparison.id==='UHR21_01333'")
        assert ev("activeArea==='croatia'&&regions[activeArea][2]<42.6&&regions.slavonia[2]>44&&$('locText').textContent==='Croatia'")
        for year,size,n,capital,umag,seget in [(2021,556,3871833,767131,12699,4511),
                (2001,546,4437460,779145,12901,4904),(2011,556,4284889,790017,13467,4854)]:
            if year!=2021:visit(year)
            for mode,count in [('historic',506),('areas',size)]:
                click('#'+mode)
                result=totals()
                print(w,year,mode,result,flush=True)
                assert result==[count,n,capital,umag,seget],(result,errors)
                if year==2011:
                    click('#other')
                    assert totals()==result and ev("selectedTile.r[1]==='L'")
                    click('#other')
                if mode=='areas':
                    assert ev("tileByID.has('UHR21_h04448')=== (year===2001)&&tileByID.has('UHR21_06211')===(year!==2001)")
            click('#pies')
            returns=ev("""()=>{const a=all.filter(a=>/^\\+?HR(2001|2011|2021)/.test(a.r[2]));
                return [a.length,a.reduce((n,q)=>n+q.r[3],0),choose(byID.get('H7200001'),year)?.[3]]}""")
            print(w,year,'pie',returns,flush=True)
            assert returns==([3813,4087742,688163] if year==2011 else [size,n,capital])
            assert ev("!all.some(a=>a.r[2].startsWith('wHR2011'))&&document.body.scrollWidth<=innerWidth+1")
            click('#historic')
            assert totals()==[506,n,capital,umag,seget]
        click('#plot [aria-label^="2001 "]')
        assert ev("selectedTile.r[3]===779145&&comparison.id==='UHR21_01333'")
        click('#plot [aria-label^="2021 "]')
        assert ev("selectedTile.r[3]===767131")
        if not mobile:
            result=ev("""()=>{
              function profile(id){return tileHistory(id,null,true).profile}
              function row(id,t){
                const p=profile(id),r=p[5].find(q=>q[0]===t);
                return [r?.[3],!!p.areas.get(r)?.fragment,!!p.areas.get(r)?.scopeNote]
              }
              return [
                [1992,2002,2011,2021].map(t=>row('URO21_95239',t)[0]),
                [1850,1900,1910,1920,1930,1941,1966].map(t=>row('URO21_87175',t)[0]),
                row('URO21_87219',1920),row('DRS00_14',2011),row('UHR21_01554',1953),
                [1900,1910,1991,2001].map(t=>row('A104022',t)[0]),
                [1953,1961,1971,1981].map(t=>row('UXK17_46174442B68655904469874',t)[0]),
                [1971,1981,1991].map(t=>row('UHR21_01988',t)[0]),
                [1981,1991,2001,2011,2021].map(t=>row('UHR21_04685',t)[0])
              ]
            }""")
            print('Historic reconciliations',result,flush=True)
            assert result[0]==[3369,3421,4577,8295]
            assert result[1]==[1389,3016,10439,12177,14053,8075,21979]
            # The 1953 commune is recorded at Imotski but has no qualifying
            # reporting polygon. It cannot supply the entire municipality.
            assert ev("byID.get('HR3199111')[5].some(r=>r[2]==='+HR1953N'&&r[3]===28306)")
            assert result[2:5]==[[951,True,True],[336927,True,True],[None,False,False]]
            assert result[5]==[None,21349,None,24068]
            assert result[6][0]>40000 and min(result[7])>6000
            assert result[8]==[9362,11727,12901,13467,12699]
        p.select_option('#jump','hunedoara-1956')
        sync()
        for mode,pop in [('areas',38330),('historic',38330),('pies',36498)]:
            click('#'+mode)
            assert f'{pop:,}' in p.inner_text('#detail'),p.inner_text('#detail')[:310]
            if mode=='pies':continue
            assert ev("selectedTile.r[2]==='wRO1956N'&&areaCount(selectedTile)===1")
            click('#other')
            assert ev("selectedTile.r[3]===36498&&selectedTile.r[1]==='L'&&!!selectedTile.partial")
            click('#other')
            assert ev("selectedTile.r[3]===38330")
        assert not errors,errors
        print(w,'all Croatia checks passed',flush=True)
        p.close()
    browser.close()
