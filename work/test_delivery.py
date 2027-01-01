"""Verify the hosted atlas in one real browser. Defaults to the local web build."""
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
import tempfile
import threading

from playwright.sync_api import sync_playwright
from publish_assets import inventory, prepare
from atlas_browser import atlas_page


class Static(SimpleHTTPRequestHandler):
    def end_headers(self):
        if self.path.startswith('/assets/'):
            self.send_header('Cache-Control', 'public, max-age=31536000, immutable')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Timing-Allow-Origin', '*')
        super().end_headers()

    def log_message(self, *args):
        pass


@contextmanager
def serve(root='../public', handler=Static):
    class Server(ThreadingHTTPServer):
        request_queue_size = 64
    with Server(('127.0.0.1', 0), partial(handler, directory=root)) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            yield f'http://127.0.0.1:{server.server_port}/'
        finally:
            server.shutdown()


def check(url):
    with sync_playwright() as pw:
        page = atlas_page(pw, url, reduced_motion='reduce', viewport=dict(width=1450, height=912))
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.add_init_script('performance.setResourceTimingBufferSize(1500)')
        page.set_default_timeout(150000)
        ev = page.evaluate

        def city_labels():
            return ev("""()=>db.cities.map(city=>{
                const p=city.labelPlace;
                return p?[p[6],presentCountry(p),placeInfo(p)]:null
            })""")

        def settled():
            page.wait_for_function("""initialPaint && $('loading').hidden && !drawId && !dirty &&
                !loadingTiles && !addingSettlements && !loadingSeries && !geometryJob && !motion && !sliding""")
            assert not errors, errors

        def report(stage):
            result = ev("""()=>{
              const entries=performance.getEntriesByType('resource').filter(e=>e.name.includes('/assets/'));
              const network=entries.filter(e=>e.transferSize>0).reduce((n,e)=>n+e.encodedBodySize,0);
              return [bytesLoaded,network,entries.length]
            }""")
            print(stage, 'data bytes, network body bytes, requests', *result, flush=True)
            return result

        for link in ('', '#subscribe', '#update-log'):
            assert page.goto(url+link).ok
            page.wait_for_selector('#dialog[open]')
            assert ev('!atlasLoaded && !ready')
            assert report(link or 'Guide') == [0, 0, 0]
            # Leave the dialog open when navigating away.
            if link != '#update-log':
                page.goto('about:blank')
        page.goto('about:blank')
        assert page.goto(url+'#country-BG-1887-L').ok
        settled()
        assert ev("""!('$relief' in assetIndex.fields) && !$('relief') &&
                     $('rivers').checked && hydroPaths.length && modernPaths.length && cPaths.length""")
        assert ev("regionalView() && !db.census && selected[6]==='country-BG'")
        assert ev("railwayBlocks.length && railwayCutoff()===1887")
        country = report('Country')[0]
        labels = city_labels()
        assert ev("!$('est') && !('$estimates' in assetIndex.fields) && !('heg' in assetIndex.fields)")
        page.goto('about:blank')
        assert page.goto(url).ok
        page.click('#loadMap')
        page.wait_for_selector('#openMap')
        settled()
        page.click('#openMap')
        start = report('Default map')[0]
        assert ev("places.length && !historicTiles && mapStyle==='area' && choose(selected,year)?.[3]>0 && all.length")
        assert ev("packetData.size<assetIndex.packets.length && !regionPoints.length && !db.regions && !db.countryReturns")
        complete = city_labels()
        assert labels == complete, [(i, a and a[:2], b and b[:2])
                                     for i, (a, b) in enumerate(zip(labels, complete)) if a != b][:10]
        for control in ('next', 'prev', 'historic', 'areas', 'pies', 'regional', 'areas'):
            page.click('#'+control)
            settled()
            size = report(control)[0]
            if control == 'next':
                after_next = size
            if control == 'prev':
                assert size == after_next
            if control == 'historic':
                assert ev('historicTiles && selectedTile?.r[3]>0')
            if control == 'areas':
                assert ev("!historicTiles && mapStyle==='area' && selectedTile?.r[3]>0")
        assert 0 < country < start < size
        # A normal navigation in the same browser should reuse unchanged parts.
        page.goto('about:blank')
        assert page.goto(url+'#agas-1930-historic').ok
        settled()
        assert ev("historicTiles && selectedTile.r[3]===3573 && selectedTile.r[4][1]===3248")
        first = report('Historic')[0]
        page.goto('about:blank')
        assert page.goto(url+'#agas-1930-historic').ok
        settled()
        used, transferred, count = report('Historic on repeat visit')
        assert count and used == first and transferred == 0
        page.goto('about:blank')
        assert page.goto(url+'#moldova-2024-areas').ok
        settled()
        assert ev("""year===2024 && mapStyle==='area' && !historicTiles && selected[6]==='MD618426' &&
                  mapped.filter(a=>mapTerritory(a)==='MD').length===35 &&
                  byID.has('PL7531926') && byID.has('UA703448') && !byID.has('PGB21_E02000883')""")
        for control, n in [('historic', 26), ('pies', 858)]:
            page.click('#'+control)
            settled()
            assert ev("mapped.filter(a=>mapTerritory(a)==='MD').length") == n
        print('Moldova 2024 verified in all three views')
        assert not errors, errors
        page.context.close()


def check_mirror():
    # The temporary server is a separate origin. Keep the application and
    # every fallback file on the original server, just like production.
    root = Path('../public')
    index = inventory(root)
    missing, damaged = [index['fields'][name][0] for name in ('admin', 'hydro')]
    with tempfile.TemporaryDirectory() as folder:
        mirror = Path(folder)
        prepare(root, mirror)
        (mirror/'assets'/(missing+'.bin')).unlink()
        corrupt = mirror/'assets'/(damaged+'.bin')
        data = bytearray(corrupt.read_bytes())
        data[1] ^= 1
        corrupt.write_bytes(data)
        with serve() as url, serve(mirror) as remote, sync_playwright() as pw:
            app = pw.chromium.launch()
            page = app.new_page()
            errors, requests = [], []
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.on('request', lambda r: requests.append(r.url) if '/assets/' in r.url else None)
            page.goto(url)
            page.evaluate("origin=>assetIndex.origin=origin", remote.rstrip('/'))
            page.click('[data-tool=regional]')
            page.wait_for_function("initialPaint && regionalView() && !$('dialog').open", timeout=90000)
            local = [r for r in requests if r.startswith(url) and '/'+r[len(url):] not in index['decoder']]
            assert sorted(local) == sorted(url+'assets/'+k+'.bin' for k in (missing, damaged)), local
            assert len(requests) > len(local)+2 and not errors, errors
            print('Separate host verified. Only the missing and corrupt files required fallback.')
            app.close()


if __name__ == '__main__':
    if len(sys.argv) > 1:
        check(sys.argv[1])
    else:
        with serve() as url:
            check(url)
        check_mirror()
