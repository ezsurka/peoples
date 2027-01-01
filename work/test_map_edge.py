"""Check the displayed geography in a fresh atlas, its previews and exports."""
import csv
from pathlib import Path
import sys

from PIL import Image
from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page, wait_for_map

target = sys.argv[1] if len(sys.argv) > 1 else '../index.html'
url = target if target.startswith('http') else Path(target).resolve().as_uri()
sea, land, caspian = [206, 225, 226], [240, 239, 228], [186, 217, 222]
islands = {
    'Mallorca': [2.98, 39.6], 'Corsica': [9.2, 42.4], 'Sardinia': [9, 40],
    'Sicily': [15, 37.5], 'Malta': [14.43, 35.88], 'Lampedusa': [12.596, 35.501],
    'Djerba': [10.78, 33.8], 'Crete': [25, 35.2], 'Cyprus': [33.2, 35],
}
excluded = [[-18, 65], [-25, 73], [-6, 34], [3.1, 36.7], [10, 36], [23, 31.8], [31, 31]]

with sync_playwright() as pw:
    p = atlas_page(pw, url, viewport={'width': 1460, 'height': 990}, reduced_motion='reduce')
    p.set_default_timeout(120000)
    errors = []
    p.on('pageerror', lambda e: errors.append(str(e)))
    if url.startswith('file:'):
        p.context.set_offline(True)
    p.goto(url + '#countries-2000')
    p.wait_for_selector('#loading', state='hidden')
    ev = p.evaluate

    def sync():
        wait_for_map(p, 'ready&&!dirty&&!motion&&!drawId&&!sliding&&!timeTween')
        assert not errors, errors

    def view(x, lat, zoom):
        ev('([x,y,s])=>{free();cx=x;cy=merc(y);z=s;requestMap(true)}', [x, lat, zoom])
        sync()

    def pixel(x, lat):
        return ev("""([x,lat])=>{
          const [i,j]=screen(x,merc(lat));
          return [...bg.getImageData(i*dpr,j*dpr,1,1).data].slice(0,3)
        }""", [x, lat])

    def download(button):
        p.click('#download')
        with p.expect_download() as save:
            p.click('#' + button)
        sync()
        return save.value.path()

    sync()
    p.select_option('#jump', label='Europe')
    sync()
    assert ev("activeArea==='continent'&&mapArea.r>=65&&mapArea.b>=merc(34)&&mapArea.t<=merc(71)")
    assert ev("hit.length>0&&!hit.some(a=>a.p.region.startsWith('IS'))")
    assert ev("!db.cities.some(p=>['Reykjavík','Cairo','Tunis','Algiers','Casablanca'].includes(p[0]))")
    with open(download('saveView'), encoding='utf-8-sig') as file:
        ids = {row['atlas_id'] for row in csv.DictReader(file)}
        assert 'country-RO' in ids and not any(i.startswith('country-IS') for i in ids), ids

    # Limit the path to the rings under the point, just as at high zoom.
    def is_land(pt):
        return ev("""([x,lat])=>{
          const y=merc(lat),near=f=>x>=f.a&&x<=f.c&&y>=f.b&&y<=f.d;
          const {land,water}=coastPaths(near,0);
          return queryPath.isPointInPath(land,x,y,'evenodd')&&!queryPath.isPointInPath(water,x,y,'evenodd')
        }""", pt)
    for name, pt in islands.items():
        assert is_land(pt), name
    for pt in excluded:
        assert not is_land(pt), pt
    assert is_land([45, 42]) and not is_land([51, 42])
    assert is_land([52.6234, 45.46735])  # island in the northern Caspian
    assert ev("coastRings.filter(r=>r.rank===5).length===12")
    print('Nine Mediterranean islands retained, African mainland and northern Atlantic islands omitted')

    view(51, 42, 42)
    assert pixel(51, 42) == caspian
    p.click('#layers')
    p.uncheck('#rivers')
    p.click('#layers')
    sync()
    assert pixel(51, 42) == caspian
    assert ev("""()=>{
        makeContext(viewNow());
        const c=contextCanvas.getContext('2d');
        return [...c.getImageData(contextCanvas.width/2,contextCanvas.height/2,1,1).data].slice(0,3)
    }""") == caspian
    width, height = ev("[W,H]")
    with Image.open(download('saveMap')) as img:
        assert list(img.getpixel((img.width//2, round(height*img.width/width/2))))[:3] == caspian
    view(63, 58, 60)
    ramp = [pixel(lon, 58)[0] for lon in (60, 62, 63, 64, 66)]
    assert ramp[0] == land[0] and ramp[-1] == sea[0] and ramp == sorted(set(ramp), reverse=True), ramp
    print('Caspian visible without optional water, in pan preview and PNG. Ural fade', ramp)

    # Eastern Ukraine is now visible at the left of the wider Caspian view.
    # Its reporting units may be selected, but the water must still be blank.
    for button in ['areas', 'pies', 'historic']:
        p.click('#' + button)
        sync()
        assert ev("button=>$(button).getAttribute('aria-pressed')==='true'", button)
        view(51, 42.4, 42)
        assert pixel(51, 42) == caspian and ev('!at(W/2,H/2)')
        assert ev("hit.some(a=>a.r[2]==='wUA01'&&a.p[3]>37)")
        view(10, 36, 110)
        assert pixel(10, 36) == sea
        assert ev('!at(W/2,H/2)&&!hit.length')
    view(14.43, 35.88, 380)
    assert pixel(14.43, 35.88) == land and ev('!at(W/2,H/2)')
    for size in [p.viewport_size, {'width': 390, 'height': 844}]:
        p.set_viewport_size(size)
        view(50.85, 42.4, 72)
        assert ev('!at(W/2,H/2)&&!hit.length')
        assert ev("""()=>{
            const b=$('noData').getBoundingClientRect(),m=$('map').getBoundingClientRect();
            const x=m.left+W/2,y=m.top+H/2;
            const ink=fg.getImageData((W/2-43)*dpr,(H/2-9)*dpr,86*dpr,18*dpr).data;
            return ink.some((v,i)=>i%4===3&&v>0)&&!$('noData').hidden&&
              (b.top>y+10||b.bottom<y-10||b.left>x+45||b.right<x-45)
        }"""), size
    # The 1977 Arad view carries long boundary credits above the legend.
    p.goto(url + '#arad-1977-areas')
    wait_for_map(p, "selectedTile?.r[0]===1977&&mapStyle==='area'&&!dirty&&!drawId")
    for width, height in [(1460, 990), (1024, 742), (390, 844), (360, 780), (393, 700)]:
        p.set_viewport_size({'width':width, 'height':height})
        p.select_option('#jump', label='Europe')
        sync()
        blocked = ev("""islands=>{
            const map=$('map').getBoundingClientRect();
            const bottom=Math.min(...['legend','lauCredit','carto'].map($).filter(el=>!el.hidden)
              .map(el=>el.getBoundingClientRect().top))-map.top;
            return Object.keys(islands).filter(name=>{
                const [x,y]=islands[name];
                return screen(x,merc(y))[1]+3>=bottom
            })
        }""", islands)
        assert not blocked, (width, height, blocked)
        if width<=450:
            assert ev("""()=>{
                const bounds=id=>$(id).getBoundingClientRect();
                const key=bounds('legend'), credit=bounds('lauCredit'), outline=bounds('carto');
                return credit.bottom<=key.top && key.bottom<=outline.top &&
                       bounds('scale').right<=outline.left
            }"""), (width, height)
    print('Arad 1977: Mediterranean islands clear of the legend at five sizes')
    assert not errors, errors
    print('All four views keep the census scope. No-data notice clears the Caspian on desktop and phone.')
    p.context.close()
