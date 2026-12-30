"""Test the source guide and CSV in a fresh browser on a local build or production."""
from pathlib import Path
import sys
from urllib.parse import urljoin

from playwright.sync_api import sync_playwright

url = sys.argv[1]
csv_path = Path(__file__).with_name('additional-datasets.csv')
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    errors = []
    for width in (1340, 360):
        context = browser.new_context(viewport={'width': width, 'height': 820}, reduced_motion='reduce')
        context.on('page', lambda page: page.on('pageerror', lambda e: errors.append(str(e))))
        if width > 500:
            atlas = context.new_page()
            atlas.goto(url, timeout=120000)
            atlas.wait_for_selector('#loading', state='hidden', timeout=120000)
            if atlas.is_visible('#atlasGuide'):
                atlas.click('#dismiss')
            atlas.click('#data')
            atlas.click('#sources')
            with context.expect_page() as opened:
                atlas.get_by_role('link', name='Additional census datasets', exact=True).click()
            page = opened.value
            page.wait_for_load_state()
        else:
            page = context.new_page()
            page.goto(urljoin(url, 'additional-datasets.html'))
        assert page.url == urljoin(url, 'additional-datasets.html'), page.url
        assert page.inner_text('#count') == '59 tables · 25,216 records'
        assert page.locator('.record').count() == 59
        assert page.locator('.record[data-check="Balanced"] .open-map').count() == 44
        targets = page.locator('.open-map').evaluate_all('(links)=>links.map(link=>link.hash)')
        assert len(set(targets)) == len(targets) == 44 and '#table-xRU1897L' in targets
        assert page.inner_text('.eyebrow').endswith('1880–2023')
        page.select_option('#region', 'Balkans')
        assert page.inner_text('#count') == '18 tables · 5,117 records'
        page.select_option('#question', 'Mother tongue')
        page.fill('#search', 'Croatia 2021')
        assert page.inner_text('#count') == '1 table · 556 records'
        page.locator('.record:visible summary').click()
        row = page.locator('.record[open]')
        assert '556 of 556 places' in row.inner_text()
        assert '3,871,833' in row.inner_text()
        assert row.locator('.open-map').get_attribute('href') == '/#table-xHR2021L'
        assert row.locator('a[href^="https://podaci.dzs.hr/"]').count() >= 1
        page.click('#clear')
        assert page.inner_text('#count') == '59 tables · 25,216 records'
        page.select_option('#region', 'Eastern Europe')
        assert page.inner_text('#count') == '16 tables · 4,010 records'
        page.select_option('#order', 'year')
        assert '1897' in page.locator('.record:visible summary').first.inner_text()
        page.fill('#search', 'Ukraine 1926')
        assert page.inner_text('#count') == '2 tables · 2,046 records'
        page.select_option('#check', 'Balanced')
        assert page.is_visible('#none')
        page.click('#clear')
        assert page.inner_text('#count') == '59 tables · 25,216 records'
        page.select_option('#check', 'Balanced')
        assert page.inner_text('#count') == '44 tables · 20,565 records'
        page.click('#clear')
        assert page.inner_text('#count') == '59 tables · 25,216 records'
        page.select_option('#publisher', 'Statistical office')
        assert page.inner_text('#count').startswith('6 tables')
        page.click('#clear')
        assert page.inner_text('#count') == '59 tables · 25,216 records'
        page.fill('#search', '1897')
        assert page.inner_text('#count') == '1 table · 589 records'
        page.locator('.record:visible summary').click()
        assert 'All 589 county populations agree' in page.locator('.record:visible').inner_text()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        links = page.locator('a[download]')
        assert links.count() == 3
        for link in links.all():
            filename = link.get_attribute('href')
            with page.expect_download() as downloading:
                link.click()
            assert downloading.value.path().read_bytes() == csv_path.with_name(filename).read_bytes()
        page.click('#clear')
        page.evaluate("document.querySelectorAll('details').forEach(el=>el.open=true)")
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        assert not errors, errors
        print(width, page.url, 'Catalogue and both 1897 checks match the release')
        context.close()
    browser.close()
