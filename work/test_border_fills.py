"""Look up formerly empty land in the 1960s Tiles window and the earlier survey."""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page, wait_for_map

target = sys.argv[1] if len(sys.argv) > 1 else '../index.html'
url = target if target.startswith('http') else Path(target).resolve().as_uri()

# Some strips span the frontier. Test both sides of Battonya, Kiszombor
# and the tripoint independently, including a cell with historic shading.
locations = [
    (21.08792, 46.24969, 'M4406007', 1966, 8289),
    (21.07100, 46.24692, 'M4406007', 1966, 8289),
    (21.08396, 46.25716, 'KHU332', 1960, 467861),
    (21.31524, 46.43942, 'M4404010', 1966, 2612),
    (21.17737, 46.30160, 'M4406003', 1966, 2274),
    (20.95287, 46.26381, 'M4406001', 1966, 1491),
    (20.60515, 46.14434, 'M4808005', 1966, 5614),
    (20.52886, 46.17113, 'M4808005', 1966, 5614),
    (20.38461, 46.14589, 'M4813013', 1966, 1607),
    (20.39281, 46.15392, 'KHU333', 1960, 434046),
    (20.27655, 46.11495, 'URS21_80276', 1961, 23946),
    (20.29015, 46.09629, 'URO21_155724', 1966, None),
]

# The 1960 Hungarian county returns cannot supply individual town histories.
# Both towns retain their own reference land even when they have no colour.
historic_owners = {
    'M4406007': 'URO21_11584',   # Pecica
    'KHU332': None,              # Battonya
    'M4404010': 'URO21_11398',   # Macea
    'M4406003': 'URO21_11352',   # Iratoșu
    'M4406001': 'URO21_11637',   # Peregu Mare
    'M4808005': 'URO21_156259',  # Cenad
    'M4813013': 'URO21_155724',  # Beba Veche
    'KHU333': None,              # Kiszombor
    'URS21_80276': 'URS21_80276',
    'URO21_155724': 'URO21_155724',
}

with sync_playwright() as pw:
    for width, height in [(1900, 967), (390, 844)]:
        mobile = width < 500
        p = atlas_page(pw, url, viewport={'width': width, 'height': height},
                             is_mobile=mobile, has_touch=mobile, reduced_motion='reduce')
        errors = []
        p.on('pageerror', lambda e: errors.append(str(e)))
        if url.startswith('file:'):
            p.context.set_offline(True)
        p.goto(url+'#turnu-1966-areas', timeout=150000)
        p.wait_for_selector('#loading', state='hidden', timeout=150000)
        ev = p.evaluate

        def sync():
            wait_for_map(p, '!drawId&&!dirty&&!motion&&!sliding', timeout=30000)
            assert not errors, errors

        def click(selector):
            (p.tap if mobile else p.click)(selector)
            sync()

        sync()
        assert ev("mapStyle==='area'&&!historicTiles&&periodTitle()==='1960–1970'&&selectedTile.r[3]===1370")
        assert ev("""locations=>{
          for(const [x,lat,id,t,total] of locations){
            const y=merc(lat),inside=f=>x>=f.a&&x<=f.c&&y>=f.b&&y<=f.d&&
              queryPath.isPointInPath(f.p,x,y,'evenodd');
            const hits=areaPaintOrder.filter(a=>a.outline.paths.some(inside));
            const a=hits[0];
            if(hits.length!==1||geometryID(a)!==id||a.r[0]!==t)
              throw Error('Wrong border at '+x+' '+lat+' '+hits.map(geometryID));
            if(total===null){
              if(!a.context||mapped.includes(a))throw Error('Counted historic shading');
            }else if(tileByID.get(id)!==a||a.r[3]!==total||surveyShape(id,a.r).paths.some(inside))
              throw Error('Changed reporting surface '+id);
          }
          return true
        }""", locations)
        if not mobile:
            assert ev("""()=>{
              const x=21.08792,y=merc(46.24969),v={l:x-.00002,r:x+.00002,t:y-.00002,b:y+.00002};
              censusCoverage(v);
              const dates=visibleYears.slice();
              coverageKey='';refreshCoverage();
              return dates.includes(1966)&&!dates.includes(1960)
            }""")
            # Hit restored land clear of the clickable Turnu label, with borders off.
            click('#layers')
            p.select_option('#borders','off')
            click('#layers')
            x,y = ev("""()=>{
              const b=$('symbols').getBoundingClientRect();
              const [x,y]=screen(21.071,merc(46.24692));
              return [b.left+x,b.top+y]
            }""")
            p.mouse.move(x,y)
            assert 'Pecica' in p.inner_text('#hint'), p.inner_text('#hint')
            p.mouse.click(x,y)
            sync()
            assert ev("selectedTile===tileByID.get('M4406007')&&selectedTile.r[3]===8289")
        click('#historic')
        assert ev("""([locations,owners])=>{
          if(!historicTiles||periodTitle()!=='1960–1970')return false;
          for(const [x,lat,id,t] of locations){
            const y=merc(lat),inside=f=>x>=f.a&&x<=f.c&&y>=f.b&&y<=f.d&&
              queryPath.isPointInPath(f.p,x,y,'evenodd');
            const hits=areaPaintOrder.filter(a=>a.outline.paths.some(inside));
            const owner=owners[id];
            if(owner===null){
              const town=id==='KHU332'?'UHU21_18102':'UHU21_26666';
              if(hits.length||tileByID.has(town)||!fixedOutlines.get(town).paths.some(inside))
                throw Error('County return assigned to a town at '+x+' '+lat);
            }else if(hits.length!==1||hits[0]!==tileByID.get(owner)||hits[0].r[0]!==t){
              throw Error('Wrong historic area at '+x+' '+lat+' '+hits.map(geometryID));
            }
          }
          return true
        }""", [locations, historic_owners])
        click('#areas')
        click('#pies')
        assert ev("selectedBoundary()===localTile(selected).outline")
        click('#areas')
        p.locator('#year').evaluate("""el=>{
          const i=steps.findIndex(t=>firstYear(t)===1910);
          if(i<0)throw Error('No 1910 step');
          el.value=i;el.dispatchEvent(new Event('input',{bubbles:true}))
        }""")
        sync()
        # The 1910 inventory predates this national border. Check the same
        # two patches as in 1960–70 with that earlier census on both sides.
        for historic in (False, True):
            if historic:
                click('#historic')
            assert ev("""historic=>{
              const inside=(x,y)=>areaPaintOrder.filter(a=>a.outline.paths.some(f=>
                queryPath.isPointInPath(f.p,x,merc(y),'evenodd')));
              const south=inside(21.08792,46.24969),north=inside(21.08396,46.25716);
              return south.length===1&&north.length===1&&south[0].r[0]===1910&&north[0].r[0]===1910&&
                geometryID(south[0])===(historic?'URO21_11584':'M4406007')&&
                geometryID(north[0])===(historic?'UHU21_18102':'M4501001')
            }""",historic)
        print(width, 'both sides, tripoint, historic shading, selection and modern cuts in 1910 passed', flush=True)
        p.context.close()
