"""Verify the stored reference geometry and rendered historic series."""
import csv
from pathlib import Path
import sys
import shapely as geo
from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page, wait_for_map
from fixed_areas import read, geometry, unpack, source_shapes, verify


def check_exported_geometry():
    raw=source_shapes()
    for layer in ('regional','new_tables'):
        raw.update({k:v[-1] for k,v in read(layer)['tiles'].items()})
    data=read('fixed')
    raw.update({k:v[-1] for k,v in data['extra'].items()})
    current=read('frontiers')['edits']
    shapes={}
    for k in data['units']:
        parts=data['edits'].get(k)
        if parts is None:
            parts=unpack(current[k]) if k in current else raw[k]
        shapes[k]=geometry(parts)
    west=read('west')
    for k in west['fixed']['units']:
        shapes[k]=geometry(west['tiles'][k][-1])
    verify(shapes)
    # The census-specific grids replace their predecessors in the same
    # territory. Verify them independently from the base inventory.
    from research.integrate import unpack as census_data
    states={'D'+k:geometry(v[-1]) for k,v in census_data('austria').items()}
    assert len(states)==9 and not states.keys() & shapes.keys()
    verify(states)
    tables=census_data('outlines')
    more={k:geometry(v[-1]) for k,v in tables.items()}
    assert len(more)==9379 and not more.keys() & shapes.keys()
    verify(more)
    # A new country inventory may overlap the earlier one for that
    # country, which it replaces. Adjacent countries may be visible together.
    countries={k:v[4] for k,v in data['extra'].items()}
    for layer in ('official','new_tables','regional'):
        countries.update({k:v[4] for k,v in read(layer)['tiles'].items()})
    countries.update({k:v[4] for k,v in west['tiles'].items()})
    ids=list(shapes)
    tree=geo.STRtree(list(shapes.values()))
    for key,g in more.items():
        co=tables[key][4]
        for j in tree.query(g,predicate='intersects'):
            old=ids[j]
            if countries.get(old)==co or co=='GR' and countries.get(old)=='EL':
                continue
            assert not g.relate_pattern(shapes[old],'2********'),(key,old)
    print(len(more),'additional outlines checked against neighbouring countries',flush=True)
    # Independent reference perimeters are available on a raw-data build.
    from modern import gpkg
    if gpkg.exists():
        from tile_frontiers import state_polygons
        for co,land in state_polygons({'HU','RO'}).items():
            region=[shapes[k] for k,parts in data['units'].items() if parts[0].startswith('U'+co+'21_')]
            surface=geo.transform(geo.union_all(region),lambda a:a*10)
            error=surface.symmetric_difference(land).area/land.area
            print(co,len(region),'fraction of area unmatched',error,flush=True)
            assert error<1e-10
    print(len(shapes),'fixed reference areas verified',flush=True)


def check_browser(url):
    with sync_playwright() as pw:
        for w,h in [(1460,950),(390,844)]:
            mobile=w<500
            p=atlas_page(pw, url, viewport={'width':w,'height':h},is_mobile=mobile,has_touch=mobile)
            errors=[]
            p.on('pageerror',lambda e: errors.append(str(e)))
            if url.startswith('file:'):
                p.context.set_offline(True)
            p.goto(url+'#sinteu-1977-historic',timeout=90000)
            p.wait_for_selector('#loading',state='hidden',timeout=90000)
            ev=p.evaluate

            def sync():
                wait_for_map(p, '!drawId&&!dirty&&!motion&&!sliding',timeout=15000)
                assert not errors,errors

            def click(selector):
                (p.tap if mobile else p.click)(selector,timeout=5000)
                sync()

            def check(t,total):
                sync()
                result=ev("""t=>[comparison.id,selectedTile?.r[0],selectedTile?.r[3],
                  comparison.outline===selectedTile?.outline,selectedTile===visibleTile,
                  comparison.outline===historicOutline('URO21_31379',t),
                  [...comparison.profile.areas.values()].every(a=>a.outline===historicOutline(comparison.id,a.r[0]))]""",t)
                assert result==['URO21_31379',t,total,True,True,True,True],result
                assert 'Fixed 2021 GISCO outline' in p.inner_text('#detail')
                assert f'{total:,}' in p.inner_text('#detail')

            click('#layers');p.select_option('#finer','fixed');click('#layers')
            check(1977,1868)
            assert ev("selectedTile.parts.map(a=>a.p[0]).sort()")==sorted(['Socet','Valea Târnei','Huta Voivozi','Șinteu'])
            assert ev("Object.fromEntries(pairs(selectedTile.r[4])).sk===1841")
            if not mobile:
                click('#download')
                with p.expect_download() as save:
                    click('#saveHistory')
                with open(save.value.path(),encoding='utf-8-sig') as file:
                    rows=list(csv.DictReader(file))
                assert {r['fixed_area_id'] for r in rows}=={'URO21_31379'}
                assert {r['outline_tiles'] for r in rows}=={'URO21_31379'}
                assert all(row['outline_source']=='GISCO' and row['outline_year']=='2021' for row in rows)
                assert sum(int(r['count']) for r in rows if r['year']=='1977')==1868
                assert min(int(r['year']) for r in rows)==1850 and all(float(r['historic_coverage_percent'])>=20 for r in rows)
            assert ev("fullHistory(comparison.profile)[0][0]===1850&&[...comparison.profile.areas.values()].every(a=>meetsLandMinimum(a.landShare))")
            assert p.locator('#plot [aria-label^="1850 "][data-partial]').count()==1
            for t,n in [(1900,1822),(1930,3171),(1941,4283),(1956,2112),
                        (1966,2072),(1992,1537),(2002,1287),(2011,1021),(2021,996),(1977,1868)]:
                click(f'#plot [aria-label^="{t} "]')
                check(t,n)
            click('#areas')
            assert ev('!historicTiles&&!selectedTile?.outline.fixedID')
            click('#historic')
            check(1977,1868)
            if not mobile:
                # Click the merged outline beyond the original seat polygon.
                xy=ev("""()=>{const b=$('symbols').getBoundingClientRect(),g=selectedTile.outline;
                    const inside=(f,x,y)=>queryPath.isPointInPath(f.p,x,y,'evenodd');
                    const early=comparisonOutline('M3711003').paths;
                    for(const f of g.paths)for(let y=f.b+.01;y<f.d;y+=.006)
                      for(let x=f.a+.01;x<f.c;x+=.006)if(inside(f,x,y)&&!early.some(q=>inside(q,x,y))){
                        const [u,v]=screen(x,y);
                        if(u>80&&u<W-80&&v>90&&v<H-100&&at(u,v)===selectedTile)return [u+b.left,v+b.top]
                      }
                }""")
                assert xy
                p.mouse.click(*xy)
                check(1977,1868)
                # A blank unit stays selectable and retains its real series.
                p.select_option('#jump','giris-1977')
                sync()
                item=ev("""()=>{const b=$('symbols').getBoundingClientRect();
                  for(let x=80;x<W-80;x+=21)for(let y=90;y<H-100;y+=21){
                    const a=at(x,y);
                    if(a?.empty&&a.outline.co==='HU')return [x+b.left,y+b.top,a.outline.fixedID]
                  }}""")
                assert item
                p.mouse.click(*item[:2])
                sync()
                assert ev("comparison.id")==item[2]
                assert ev("!selectedTile && comparison.profile[5].length>0")
                assert 'No matching record' in p.inner_text('#detail')
                click('#detail button.switch[data-y]')
                assert ev('selectedTile.outline===comparison.outline')
                # Exercise every year. Compare object identity, not just
                # matching names, group counts or reference dates.
                seen=ev("""()=>{
                  const feature=new Map();let n=0;
                  basis='auto';grouped=false;
                  for(const t of years){
                    const rows=byYear[t].map(p=>{const r=choose(p,t,false);
                      return r?{p,r,outline:boundaryFor(p,r)}:null}).filter(Boolean);
                    const used=new Set(),people=new Set();
                    for(const a of poolHistoric(areaPlan(rows,true))){
                      const id=geometryID(a);
                      const base=a.outline.base||a.outline;
                      if(used.has(id)||a.outline!==historicOutline(id,t)||base!==fixedOutlines.get(id)||
                        feature.has(id)&&feature.get(id)!==base)throw Error('Changing tile '+id);
                      used.add(id);feature.set(id,base);n++;
                      for(const q of a.parts||[a]){
                        if(people.has(q.p))throw Error('Double count '+q.p[0]);
                        people.add(q.p)
                      }
                    }
                  }
                  return [years.length,feature.size,n]
                }""")
                directory=Path(__file__).parent/'research'
                if ev('!!db.modernInfo.scoped'):
                    directory=directory/'extent'
                with (directory/'map-coverage.csv').open(encoding='utf-8-sig') as file:
                    reports=[r for r in csv.DictReader(file) if r['width']=='1' and int(r['historic'])]
                assert seen[0]==len({r['start'] for r in reports}) and seen[1]>0 and seen[2]==sum(int(r['historic']) for r in reports),seen
                print('Years, fixed units with returns, area-years',seen,flush=True)
            assert not errors,errors
            print(w,'Șinteu and fixed history passed',flush=True)
            p.context.close()


if __name__=='__main__':
    target=sys.argv[1] if len(sys.argv)>1 else '../index.html'
    if not target.startswith('http'):
        check_exported_geometry()
    check_browser(target if target.startswith('http') else Path(target).resolve().as_uri())
