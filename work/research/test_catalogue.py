"""Test the source guide and CSV in a fresh browser on a local build or production."""
import csv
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
            atlas.add_init_script("localStorage.setItem('peoples.showGuide','off')")
            atlas.set_default_timeout(120000)
            atlas.goto(url, timeout=120000)
            atlas.wait_for_selector('#loading', state='hidden', timeout=120000)
            if atlas.is_visible('#openMap'):
                atlas.click('#openMap')
            atlas.click('#data')
            for name in ('dataset-audit.csv', 'source-rows.csv', 'source-rows.zip'):
                path = (csv_path.parent/'extent' if name=='dataset-audit.csv' else csv_path.parent)/name
                assert atlas.locator(f'a[href="/{name}"]').is_visible()
                assert context.request.get(urljoin(url, name)).body()==path.read_bytes()
            with context.expect_page() as opened:
                atlas.get_by_role('link', name='Additional census datasets', exact=True).click()
            page = opened.value
            page.wait_for_load_state()
        else:
            page = context.new_page()
            page.goto(urljoin(url, 'additional-datasets.html'))
        assert page.url == urljoin(url, 'additional-datasets.html'), page.url
        assert page.inner_text('#count') == '59 tables · 25,391 records'
        assert page.locator('.record').count() == 59
        with (csv_path.parent/'extent/table-coverage.csv').open(encoding='utf-8-sig') as file:
            expected = {r['series'] for r in csv.DictReader(file) if r['series'].startswith('x')}
        targets = page.locator('.open-map').evaluate_all('(links)=>links.map(link=>link.hash)')
        assert sorted(targets) == sorted('#table-'+k for k in expected) and '#table-xRU1897L' in targets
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
        assert page.inner_text('#count') == '59 tables · 25,391 records'
        page.select_option('#region', 'Eastern Europe')
        assert page.inner_text('#count') == '16 tables · 4,185 records'
        page.select_option('#order', 'year')
        assert '1897' in page.locator('.record:visible summary').first.inner_text()
        page.fill('#search', 'Ukraine 1926')
        assert page.inner_text('#count') == '2 tables · 2,046 records'
        page.select_option('#check', 'Balanced')
        assert page.is_visible('#none')
        page.click('#clear')
        assert page.inner_text('#count') == '59 tables · 25,391 records'
        page.select_option('#check', 'Balanced')
        assert page.inner_text('#count') == '44 tables · 20,740 records'
        page.click('#clear')
        assert page.inner_text('#count') == '59 tables · 25,391 records'
        page.select_option('#publisher', 'Statistical office')
        assert page.inner_text('#count').startswith('6 tables')
        page.click('#clear')
        assert page.inner_text('#count') == '59 tables · 25,391 records'
        page.fill('#search', '1897')
        assert page.inner_text('#count') == '1 table · 764 records'
        page.locator('.record:visible summary').click()
        assert '589 European Russia and Vistula county populations agree' in page.locator('.record:visible').inner_text()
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
