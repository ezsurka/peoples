"""Reconcile Turkish province populations, languages, outlines and eastern hit targets."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

from atlas_browser import atlas_page, wait_for_map
from research.countries import group_id
from research.integrate import unpack
from research.turkey import GRIDS, read_provinces


def check(pw,url,mobile,folder=None):
    page = atlas_page(pw,url,viewport=dict(width=390 if mobile else 1440,height=920),
                      is_mobile=mobile,has_touch=mobile,reduced_motion='reduce')
    page.set_default_timeout(160000)
    errors = []
    page.on('pageerror',lambda e: errors.append(str(e)))
    maps = unpack('turkish-provinces')
    width,start,view,year = (10,1960,'historic',1965) if mobile else (20,1940,'area',1955)

    def verify(year,style):
        wait_for_map(page, "ready && $('loading').hidden && !motion && !drawId && !dirty && !timeTween && !sliding")
        assert not errors,errors
        assert page.evaluate('requestedStyle')==style
        national,provinces = read_provinces(year)
        keys = [group_id(name,{}) for name in national]
        grid = maps['editions'][str(GRIDS[year])]
        expected = {'DTP'+grid[name]:[n,line,{k:v for k,v in zip(keys,counts) if v}]
                    for name,n,line,counts in provinces}
        rows = page.evaluate("""() => mapped.filter(a=>mapTerritory(a)==='TR').map(a=>[
            a.p[6],a.r[2],a.r[3],a.r[0],(a.parts||[a]).length,a.r[6],a.r[5],Object.fromEntries(pairs(a.r[4])),
            mapStyle==='pie'?null:geometryID(a),a.outline?.paths.length])""")
        assert len(rows)==len(provinces)
        assert sum(r[2] for r in rows)==sum(national.values())
        assert all(r[1]==f'wTR{year}L' and r[3:5]==[year,1] and
                   (style=='pie' or r[8]==r[0] and r[9]) for r in rows)
        assert {r[0]:r[5:8] for r in rows}==expected
        print(year,style,len(rows),sum(national.values()),flush=True)

    page.goto(url+'#coverage')
    page.wait_for_selector('#coverageDetail')
    page.click(f'[data-width="{width}"]')
    page.select_option('#coverageScope',view)
    page.click(f'#coverageScroll [data-code="TR"] [data-start="{start}"]')
    link = f"local-TR-{start}-{width}-{'areas' if view=='area' else view}"
    page.click(f'#coverageDetail [data-map="{link}"]')
    page.wait_for_function('hash=>ready && location.hash==="#"+hash && selected?.[6]?.startsWith("DTP")',arg=link)
    verify(year,view)
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    if mobile:
        page.click('#unpick')
        page.evaluate('window.scrollTo(0,0)')
        page.wait_for_function('window.scrollY===0')
        verify(year,view)
    if folder:
        page.screenshot(path=str(folder/f'turkey-{width}.png'))
    # The old research perimeter stopped at 43E. The east side of Lake
    # Van and the mountain districts on the border must remain selectable.
    observed = page.evaluate("""() => [[43.5,38.5],[44.25,37.57]].map(([lon,lat])=>{
      const [x,y]=screen(lon,merc(lat));
      const picked=at(x,y);
      return [picked?.p?.[0],x>=0&&y>=0&&x<W&&y<H]
    })""")
    assert observed==[['Van',True],['Hakkâri',True]],observed
    if not mobile:
        for year in GRIDS:
            page.goto(url+f'#local-TR-{year}-1')
            page.wait_for_function("y=>!grouped && year===y && requestedStyle==='pie'",arg=year)
            verify(year,'pie')
            for style in ('area','historic'):
                page.click(f'#display [data-view="{style}"]')
                verify(year,style)
        for start,width,year in ((1940,10,1945),(1950,10,1955),(1960,20,1965)):
            page.goto(url+f'#local-TR-{start}-{width}-areas')
            page.wait_for_function("y=>grouped && firstYear(year)===y && requestedStyle==='area'",arg=start)
            verify(year,'area')
    page.context.close()


if __name__=='__main__':
    with sync_playwright() as pw:
        for mobile in (False,True):
            check(pw,sys.argv[1],mobile,Path(sys.argv[2]) if len(sys.argv)>2 else None)
