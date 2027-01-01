"""Check the Data dialog against the public inventories and exercise its links."""
import csv
from pathlib import Path
import sys
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright
from atlas_browser import atlas_page
from test_delivery import serve
import updates


def inventory(name):
    with (Path('../public') / name).open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def check_grid(page, national, width):
    name = 'national-windows.csv' if national else 'country-decades.csv' if width == 10 else 'country-windows.csv'
    assert page.get_attribute('#coverageDownload', 'href') == '/' + name
    # Compare every source count. For the review also open every cell and
    # compare the displayed evidence, including parallel census questions.
    cells = page.eval_on_selector_all('#coverageScroll td button', """(buttons, review)=>buttons.map(b=>{
        if(review)b.click();
        return [b.closest('tr').dataset.code, b.dataset.start,
            parseInt(b.querySelector('span').textContent)||0,
            review?[...document.querySelectorAll('.evidenceMap')].map(a=>a.hash.slice(1)).sort():[]]
    })""", national)
    found = {(code, start): (n, links) for code, start, n, links in cells}
    rows = [r for r in inventory(name) if int(r['end_exclusive'])-int(r['start']) == width]
    assert len(rows) == len(found) == len(cells)
    for r in rows:
        key = r['series'], r['start']
        if national:
            links = sorted(urlsplit(s).fragment for s in r['map_links'].split(' | ') if s)
            n = len(links)
        else:
            links = []
            n = sum(int(r[k]) for k in ('records', 'survey_records', 'rate_records'))
        assert found[key] == (n, links), (key, width, found[key], n, links)
    print(name, width, len(rows), 'periods verified', flush=True)


def check(url):
    with sync_playwright() as pw:
        for w, h in [(1400, 950), (390, 844)]:
            touch = w < 500
            page = atlas_page(pw, url, viewport=dict(width=w, height=h), reduced_motion='reduce',
                              is_mobile=touch, has_touch=touch)
            page.set_default_timeout(45000)
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            click = page.tap if touch else page.click
            ev = page.evaluate

            def fits():
                assert ev("['dialog','modalContent','modalHead'].every(id=>$(id).scrollWidth<=$(id).clientWidth+1)")
                assert not errors, errors

            assert page.goto(url + ('#coverage' if not touch else '#update-log')).ok
            if touch:
                assert ev('!atlasLoaded && !bytesLoaded')
                click('#coverageTab')
            page.wait_for_selector('#coverageDetail')
            assert ev('!atlasLoaded && bytesLoaded<500000')
            assert page.inner_text('#coverageStats') == '29 → 36 of 40 · 90.0%'
            assert page.locator('#coverageScroll .fresh').count() == 7
            assert page.inner_text('#coverageDetail h3') == 'Austria · 1900–1919'
            assert page.get_attribute('.evidenceMap', 'href') == '#rate-AT-EST-1910'
            assert 'Burgenland' in page.inner_text('#coverageDetail')
            assert page.get_attribute('.evidenceCitation a', 'href').startswith('https://')
            fits()
            page.press('[aria-current=true][data-start]', 'ArrowLeft')
            assert 'No qualifying nationwide' in page.inner_text('#coverageDetail')
            page.press('[aria-current=true][data-start]', 'ArrowRight')
            click('[data-width="10"]')
            assert page.inner_text('#coverageStats') == '49 → 62 of 75 · 82.7%'
            assert page.locator('#coverageScroll .fresh').count() == 13
            assert page.inner_text('#coverageDetail h3') == 'Austria · 1910–1919'
            fits()
            if not touch:
                check_grid(page, True, 10)
                click('[data-width="20"]')
                check_grid(page, True, 20)
            page.select_option('#coverageScope', 'all')
            fits()
            if not touch:
                check_grid(page, False, 20)
                click('[data-width="10"]')
                check_grid(page, False, 10)
            page.press('#coverageTab', 'Home')
            page.wait_for_selector('.sourceSections')
            assert page.get_attribute('#sources', 'aria-selected') == 'true'
            click('[data-section=limits]')
            page.wait_for_selector('[data-goto]')
            years = {r['year'] for r in inventory('dataset-audit.csv')
                     if r['layer']=='local' and int(r['selected'])}
            assert set(page.eval_on_selector_all('[data-goto]', 'els=>els.map(e=>e.dataset.goto)')) == years
            click('[data-section=map]')
            page.wait_for_selector('#modalContent:has-text("CShapes")')
            fits()
            assert ev('!atlasLoaded && bytesLoaded<500000')
            page.press('#sources', 'ArrowRight')
            assert page.is_visible('.release')
            click('.releaseRunTime')
            snapshot = updates.runtime()
            assert page.get_attribute('#runtimeBreakdown time', 'datetime') == snapshot['through']
            assert f"{sum(snapshot['daily_ms'].values())/3600000:.1f}h" in page.inner_text('.releaseRunTime')
            assert page.locator('#runtimeBreakdown dd').count() == len(snapshot['daily_ms'])
            fits()
            click('#coverageTab')
            click('.evidenceMap')
            page.wait_for_function("initialPaint && $('loading').hidden && location.hash==='#rate-AT-EST-1910'", timeout=120000)
            assert 'Austria' in page.inner_text('#detail') and ev('year===1910 && !db.census')
            assert not page.is_visible('#dialog')
            click('#contact')
            assert page.is_visible('#contactPanel') and not page.is_visible('#dialog')
            assert ev("""()=>{
                const a=$('contact').getBoundingClientRect(),b=$('contactPanel').getBoundingClientRect();
                return b.top>=a.bottom && b.top<a.bottom+20 && b.left>=0 && b.right<=innerWidth && b.width<350
            }""")
            assert page.get_attribute('#contactEmail', 'href') == 'mailto:' + updates.REPLY_EMAIL
            click('#contact')
            assert not page.is_visible('#contactPanel')
            click('#contact')
            click('#data')
            assert not page.is_visible('#contactPanel')
            assert page.get_attribute('#sources', 'aria-selected') == 'true'
            click('#updates')
            click('#dismiss')
            click('#data')
            assert page.get_attribute('#sources', 'aria-selected') == 'true'
            click('#coverageTab')
            assert ev('!db.census')
            if not touch:
                # Check that all country, survey and rate links refer to published
                # observations. A rate with multiple answers still has one link.
                links = {urlsplit(r['map']).fragment for kind in ('returns', 'surveys', 'rates')
                         for r in inventory(f'country-{kind}.csv')}
                actual = ev("coverageRecords(db).map(record=>record.hash)")
                assert len(actual) == len(links) and set(actual) == links
                print(len(links), 'distinct map records verified', flush=True)
            fits()
            print(w, 'Data, coverage, Austrian map and Contact passed', flush=True)
            page.context.close()


if __name__ == '__main__':
    if len(sys.argv) > 1:
        check(sys.argv[1])
    else:
        with serve() as target:
            check(target)
