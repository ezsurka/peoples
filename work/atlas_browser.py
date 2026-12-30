"""Browser sessions for checking local builds and the public atlas."""
import os
from pathlib import Path
from urllib.parse import urlsplit


def atlas_page(playwright, url, **options):
    # Playwright creates a temporary profile when given an empty path. Close
    # page.context after the check. Cookies, storage and permissions are fresh.
    args = []
    if urlsplit(url).hostname == 'peoples-of-europe.vercel.app':
        # Leave caching to the browser. The HTML, redirects, headers, new
        # fingerprints and network failures all go through the real site.
        cache = Path(os.environ.get('XDG_CACHE_HOME', Path.home()/'.cache'))/'peoples-release'
        cache.mkdir(parents=True, mode=0o700, exist_ok=True)
        args = [f'--disk-cache-dir={cache}', '--disk-cache-size=536870912']
    context = playwright.chromium.launch_persistent_context('', args=args, **options)
    return context.pages[0]


def wait_for_map(page, condition, **options):
    """Wait for requested data and the frame or interaction under test."""
    ready = "!loadingSeries && !loadingTiles && !addingSettlements && !geometryJob"
    page.wait_for_function(ready+' && ('+condition+')', **options)
