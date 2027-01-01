"""Follow the 1941 outlines through real map hits, chart dates, layers and CSV."""
import csv
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page, wait_for_map

target=sys.argv[1] if len(sys.argv)>1 else '../index.html'
url=target if target.startswith('http') else Path(target).resolve().as_uri()
with sync_playwright() as pw:
    for width,height in [(1460,950),(390,844)]:
        mobile=width<500
        p=atlas_page(pw, url, viewport={'width':width,'height':height},is_mobile=mobile,has_touch=mobile)
        errors=[]
        p.on('pageerror',lambda e: errors.append(str(e)))
        if url.startswith('file:'):
            p.context.set_offline(True)
        p.goto(url+'#borod-1941-historic',timeout=120000)
        p.wait_for_selector('#loading',state='hidden',timeout=120000)
        ev=p.evaluate
        assert ev("historicBorders==='auto'")

        def sync():
            wait_for_map(p, '!drawId&&!dirty&&!motion&&!sliding',timeout=30000)
            assert not errors,errors

        def click(s):
            (p.tap if mobile else p.click)(s,timeout=9000)
            sync()

        def check(name,t,n,count):
            sync()
            data=ev("""()=>[comparison.id,selectedTile?.r[0],selectedTile?.r[3],
               selectedTile?.outline.fineTiles?.length||0,grouped,windowSize,selectedTile===visibleTile,
               comparison.outline===historicOutline(comparison.id,selectedTile.r[0],selectedTile),periodTitle()]""")
            start=t//10*10
            assert data==[name,t,n,count,True,10,True,True,f'{start}–{start+10}'],data
            assert f'{n:,}' in p.inner_text('#detail')
            print(width,data,flush=True)

        borod='URO21_27560'
        check(borod,1941,7008,5)
        if not mobile:
            # Test ownership across the full inventory, including settlements
            # whose local tile crosses the administrative boundary.
            labels=ev("""()=>{
              const owners=new Map(),changes={};
              for(const [id,g] of fixedOutlines)for(const v of g.editions?.values()||[]){
                for(const k of v.tiles||[]){
                  if(owners.has(k)&&owners.get(k)!==id)throw Error('Multiple owners for '+k);
                  owners.set(k,id)
                }
              }
              for(const [id,g] of fixedOutlines){
                if(!g.labelPlace)continue;
                const key=historicSeat(id,g)[6],old=owners.has(key)?key:db.spatial.targets[key];
                if(!owners.has(old)||owners.get(old)===id||owners.get(g.labelPlace[6])!==id)
                  throw Error('Wrong name source for '+id);
                const name=formatPlace(g.labelPlace);
                if(orderedNames(tileHistory(id,null,true).profile).title!==name)throw Error('Title mismatch '+id);
                if(name!==formatPlace(historicSeat(id,g)))changes[id]=name
              }
              return changes
            }""")
            assert 'URO21_26653' not in labels and 'URO21_114453' not in labels
            assert labels['UPL21_1001121200102']=='Łapczyca'
            # The modern cut leaves Záhony with its own area alongside Zsurk.
            assert 'ZHU21_16203' not in labels
            assert ev("""()=>{
              const g=fixedOutlines.get('ZHU21_16203');
              return historicLabel(g)[0]==='Záhony'&&
                g.editions.get(1910).tiles.join()==='M3402046,M4009023'
            }""")
            assert 'ZHU21_05449' not in labels and 'URO21_31379' not in labels
            print(len(labels),'distinct historic area names changed',flush=True)
        assert '5 local tiles · 1910 GISta' in p.inner_text('#detail')
        click('.edgeSource summary')
        assert all(k in p.inner_text('.edgeSource') for k in ('Borozel','Borod','Cetea','Valea Mare de Criș','Cornițel'))
        if not mobile:
            click('#download')
            with p.expect_download() as save:
                click('#saveHistory')
            with open(save.value.path(),encoding='utf-8-sig') as file:
                rows=list(csv.DictReader(file))
            assert {r['fixed_area_id'] for r in rows}=={borod}
            line=next(r for r in rows if r['year']=='1941')
            assert line['reference_year']=='2021' and line['outline_year']=='1910',line
            assert line['boundary_edition']=='1941' and len(line['boundary_tiles'].split())==5,line
        for t,n,count in [(1956,5262,0),(1900,4715,5),(1941,7008,5)]:
            click(f'#plot [aria-label^="{t} "]')
            check(borod,t,n,count)
        for count in (0,5):
            click('#layers');p.select_option('#finer','fixed' if count==0 else 'auto');click('#layers')
            check(borod,1941,7008,count)
        p.select_option('#jump','dobresti-1941')
        check('URO21_29154',1941,5894,8)
        # A directly linked cell moves once. An unreported parcel remains
        # in the survey union without creating a population return.
        assert ev("""!byID.has('X18')&&comparison.outline.fineTiles.includes('X18')&&
          comparison.outline.fineTiles.includes('M3710028')&&
          !tileByID.get('URO21_30470').outline.fineTiles.includes('M3710028')&&
          !selectedTile.parts.some(part=>db.spatial.targets[part.p[6]]==='X18')""")
        # Hit a point strictly within the unreported polygon and check its owner.
        if not mobile:
            spot=ev("""()=>{
              const b=$('symbols').getBoundingClientRect();
              const f=townPaths.find(x=>x.id==='X18');
              for(let i=1;i<30;i++)for(let j=1;j<30;j++){
                const x=f.a+(f.c-f.a)*i/30,y=f.b+(f.d-f.b)*j/30;
                const [u,v]=screen(x,y);
                if(u<80||v<100||u>W-80||v>H-100)continue;
                if(queryPath.isPointInPath(f.p,x,y,'evenodd')&&
                   at(u,v)===selectedTile&&at(Math.round(u),Math.round(v))===selectedTile)
                  return [u+b.left,v+b.top];
              }
            }""")
            assert spot,spot
            p.mouse.click(*spot)
            check('URO21_29154',1941,5894,8)
            assert ev("""()=>{
              const byTile=new Map();
              for(const [id,g] of fixedOutlines){
                const variant=g.editions?.get(1941);
                if(!variant?.tiles||g.territory!=='RO')continue;
                for(const tile of variant.tiles){
                  if(byTile.has(tile))throw Error('Two owners for '+tile);
                  byTile.set(tile,id);
                }
              }
              return byTile.size===4157&&new Set(byTile.values()).size===1124&&
                [...byTile.keys()].filter(k=>k.endsWith('_RO_0')).length===4&&
                [...byTile.keys()].filter(k=>k.startsWith('X')).length===23
            }""")
        # These surveys formerly went straight to the coarser boundaries.
        # The comparison depends on matching places, not on country or year.
        for link,t,tiles,score in [('vojvodina-1931',1931,3,'267 local tiles or 36 reference areas'),
                                   ('prekmurje-1941',1941,11,'107 local tiles or 19 reference areas'),
                                   ('transcarpathia-1941',1941,3,'441 local tiles or 295 reference areas')]:
            p.select_option('#jump',link)
            sync()
            status=ev("""[year,selectedTile?.r[0],selectedTile?.outline.fineTiles?.length,
               selectedTile?.outline.source,comparison.id,selectedTile?.r[3]]""")
            print(width,link,status,flush=True)
            if link in ('vojvodina-1931','prekmurje-1941'):
                assert ev('selectedTile.outline.common'),status
            assert status[:4]==[t,t,tiles,'GISta'],status
            click('.edgeSource summary')
            assert score in p.inner_text('.edgeSource'),p.inner_text('.edgeSource')
            if not mobile:
                click('#layers');p.select_option('#finer','fixed');click('#layers')
                check(status[4],t,status[5],0)
                click('#layers');p.select_option('#finer','auto');click('#layers')
                check(status[4],t,status[5],tiles)
        assert not errors,errors
        p.context.close()
