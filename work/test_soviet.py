"""Reconcile each displayed region against the archived source, including cold loads."""
from collections import defaultdict
import csv
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

from atlas_browser import atlas_page, wait_for_map
from research.countries import group_id
from research.integrate import MAP, unpack
from research.soviet_tables import records, CONTROLS


def controls():
    maps = unpack('soviet-territories')
    rows = {y:records(y) for y in CONTROLS}
    columns = defaultdict(dict)
    with (MAP/'soviet-columns.csv').open() as source:
        for r in csv.DictReader(source):
            columns[int(r['year'])][int(r['index'])] = group_id(r['label'],{})
    expected = defaultdict(dict)
    with (MAP.parent/'geometry/soviet-regions.csv').open() as source:
        for r in csv.DictReader(source):
            y,code,line = int(r['year']),r['republic'],int(r['row'])
            series = f'w{code}{y}N'
            uid = maps['editions'][series][r['unit']]
            i,kind,fields = rows[y][line-1]
            assert i==line and kind=='hp' and r['source']==fields[0]
            values = {k:int(fields[j]) for j,k in columns[y].items() if fields[j].isdecimal() and int(fields[j])}
            expected[y,code][uid] = [series,i,r['source'],int(fields[1]),values]
    assert len(expected)==50 and sum(map(len,expected.values()))==706
    return expected


def check(pw,url,expected,mobile,folder):
    page = atlas_page(pw,url,viewport=dict(width=390 if mobile else 1440,height=920),
                      is_mobile=mobile,has_touch=mobile,reduced_motion='reduce')
    page.set_default_timeout(120000)
    errors = []
    page.on('pageerror',lambda e: errors.append(str(e)))

    def verify(start,width,style):
        page.wait_for_function("""([t,w,s])=>ready&&requestedStyle===s&&
           (w===1?!grouped&&year===t:grouped&&windowSize===w&&firstYear(year)===t)""",arg=[start,width,style])
        wait_for_map(page,"$('loading').hidden && !motion && !drawId && !dirty && !timeTween && !sliding && !repeatPlan")
        assert not errors,errors
        # The competing local 1999 Belarus table is outside the public focus.
        chosen = {code:y for y,code in sorted(expected) if start<=y<start+width}
        wanted = {k:v for code,y in chosen.items() for k,v in expected[y,code].items()}
        actual = page.evaluate("""() => mapped.filter(a=>a.p[6].startsWith('DSV')).map(a=>{
          const {p,r,outline}=a;
          if((a.parts||[a]).length!==1||!sovietRegion(r[2])||mapTerritory(a)!==r[2].slice(1,3)||
             (mapStyle!=='pie'&&(geometryID(a)!==p[6]||!outline?.paths.length||
                !geometryNote(outline,r).includes('approximate'))))throw Error('Incorrect area '+p[6]);
          return [p[6],[r[2],r[5],r[6],r[3],Object.fromEntries(pairs(r[4]))]]
        })""")
        assert len(actual)==len(wanted),(start,width,style,len(actual),len(wanted))
        for uid,row in actual:
            assert wanted.pop(uid)==row,(start,width,style,uid)
        assert not wanted
        if 'UA' in chosen:
            assert page.evaluate("mapped.filter(a=>mapTerritory(a)==='UA').length") == 26
        print(start,width,style,len(actual),'source vectors',flush=True)

    def visit(code,y,width=1,style='area'):
        suffix = {'area':'-areas','historic':'-historic','pie':''}[style]
        page.goto(url+f'#local-{code}-{y}-{width}{suffix}')
        verify(y,width,style)
        page.wait_for_function('code=>selected?.[6]?.startsWith("DSV"+code)',arg=code)

    def hit(points):
        actual = page.evaluate("""points=>points.map(([lon,lat])=>{
          const [x,y]=screen(lon,merc(lat));
          return x>=0&&y>=0&&x<W&&y<H&&at(x,y)?.p?.[0]
        })""",points)
        assert actual==[v[2] for v in points],actual

    code,start,width,style = ('MD',1970,10,'historic') if mobile else ('UA',1940,20,'area')
    page.goto(url+'#coverage')
    page.wait_for_selector('#coverageDetail')
    page.click(f'[data-width="{width}"]')
    page.select_option('#coverageScope',style)
    page.click(f'#coverageScroll [data-code="{code}"] [data-start="{start}"]')
    link = f"local-{code}-{start}-{width}-{'areas' if style=='area' else style}"
    page.click(f'#coverageDetail [data-map="{link}"]')
    verify(start,width,style)
    assert page.evaluate('code=>selected[6].startsWith("DSV"+code)',code)
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    if mobile:
        page.click('#unpick')
        page.evaluate('window.scrollTo(0,0)')
        page.wait_for_function('window.scrollY===0')
        verify(start,width,style)
        hit([(28.83,47.02,'Chișinău'),(29.48,46.84,'Moldavian SSR remainder')])
    else:
        hit([(30.52,50.45,'Kyiv'),(33.55,44.58,'Crimea'),(22.32,48.61,'Zakarpattia')])
    if folder:
        page.screenshot(path=str(folder/f'{code}-{start}.png'))
    if not mobile:
        for year in CONTROLS:
            visit('UA',year,style='pie')
            for view in ('area','historic'):
                page.click(f'#display [data-view="{view}"]')
                verify(year,1,view)
        for t,w in [(1950,10),(1970,10),(1980,10),(1960,20),(1980,20)]:
            visit('UA',t,w,'historic')
        visit('KZ',1970,style='historic')
        hit([(76.92,43.25,'Alma-Ata')])
        visit('RU',1989,style='historic')
        hit([(158.6,54.1,'Kamchatka'),(185.6,66.1,'Chukotka')])
        if folder:
            page.screenshot(path=str(folder/'RU-1989.png'))
    assert not errors,errors
    page.context.close()


if __name__=='__main__':
    expected = controls()
    with sync_playwright() as pw:
        for mobile in (False,True):
            check(pw,sys.argv[1],expected,mobile,Path(sys.argv[2]) if len(sys.argv)>2 else None)
