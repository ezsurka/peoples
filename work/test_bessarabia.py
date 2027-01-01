"""Reconcile both window widths, exact-year links and every 1930 county count."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page, wait_for_map
from research.bessarabia import GROUPS, SERIES, counties
from research.countries import group_id
from research.integrate import unpack


def check(pw, url, mobile, folder=None):
    page = atlas_page(pw, url, viewport=dict(width=390 if mobile else 1440, height=920),
                      is_mobile=mobile, has_touch=mobile, reduced_motion='reduce')
    page.set_default_timeout(120000)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    width, start, view = (10,1930,'historic') if mobile else (20,1920,'area')
    keys = [group_id(name,{}) for name in GROUPS]
    expected = {f'D30MD{i}':{k:n for k,n in zip(keys,row) if n} for i,row in counties()[1].items()}

    centres = {'D30MD'+i:entry[1:3] for i,entry in unpack('bessarabia1930').items()}

    def verify(style):
        wait_for_map(page, "ready && $('loading').hidden && !motion && !drawId && !dirty && !timeTween && !sliding")
        assert not errors, errors
        assert page.evaluate('requestedStyle') == style
        rows = page.evaluate("""() => mapped.filter(a=>mapTerritory(a)==='MD').map(a=>[
            a.p[6],a.r[2],a.r[3],Object.fromEntries(pairs(a.r[4])),a.r[0],(a.parts||[a]).length,
            mapStyle==='pie'?null:geometryID(a),a.outline?.paths.length,a.p.slice(3,5)])""")
        assert len(rows)==9 and sum(r[2] for r in rows)==2864402
        assert {r[0]:r[8] for r in rows} == centres
        assert {r[0]:r[3] for r in rows} == expected
        assert all(r[1]==SERIES and r[4:6]==[1930,1] and (style=='pie' or r[0]==r[6] and r[7]) for r in rows)
        print(width,style,len(rows),sum(r[2] for r in rows),flush=True)

    page.goto(url+'#coverage')
    page.wait_for_selector('#coverageDetail')
    page.click(f'[data-width="{width}"]')
    page.select_option('#coverageScope', view)
    page.click(f'#coverageScroll [data-code="MD"] [data-start="{start}"]')
    suffix = 'areas' if view == 'area' else view
    link = f'local-MD-{start}-{width}-{suffix}'
    page.click(f'#coverageDetail [data-map="{link}"]')
    page.wait_for_function('hash=>ready && location.hash==="#"+hash && selected?.[6]?.startsWith("D30MD")',arg=link)
    verify(view)
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    if folder:
        page.screenshot(path=str(folder/f'bessarabia-{width}.png'))
    if mobile:
        page.click('#unpick')
        page.evaluate('window.scrollTo(0,0)')
        page.wait_for_function('window.scrollY===0')
        verify(view)
        assert page.evaluate("new Set(areaHits.filter(({a})=>mapTerritory(a)==='MD').map(({a})=>geometryID(a))).size")==9
        # These centres are in Ukraine. Inventory and hit-list counts can
        # both pass even when a final canvas mask erases the entire fill.
        checks = page.evaluate("""() => ['D30MD17','D30MD21'].map(id=>{
          const a=mapped.find(item=>item.p[6]===id);
          const x=W/2+(a.p[3]-cx)*z,y=H/2+(merc(a.p[4])-cy)*z;
          const rgb=blendChannels(a.r[4],a.r[1]);
          for(let dx=-3;dx<=3;dx++)for(let dy=-3;dy<=3;dy++){
            const data=bg.getImageData((x+dx)*dpr,(y+dy)*dpr,1,1).data;
            if(rgb.every((value,i)=>value===data[i])&&at(x+dx,y+dy)?.p[6]===id)return id
          }
          return [id,x,y,rgb,Array.from(bg.getImageData(x*dpr,y*dpr,1,1).data),at(x,y)?.p?.[6]]
        })""")
        assert checks==['D30MD17','D30MD21'], checks
        if folder:
            page.screenshot(path=str(folder/'bessarabia-mobile.png'))
    else:
        page.goto(url+'#local-MD-1930-1')
        page.wait_for_function("!grouped && year===1930 && requestedStyle==='pie'")
        verify('pie')
        for uid in ['D30MD17','D30MD21']:
            page.evaluate("id=>select(byID.get(id),false)",uid)
            page.wait_for_function("id=>selected?.[6]===id",arg=uid)
            for style in ('area','historic','pie'):
                page.click(f'#display [data-view="{style}"]')
                verify(style)
                assert page.evaluate('selected?.[6]')==uid
                assert 'whole' in page.inner_text('#detail') or 'entire' in page.inner_text('#detail')
    page.context.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        for mobile in (False,True):
            check(pw, sys.argv[1], mobile, Path(sys.argv[2]) if len(sys.argv)>2 else None)
