"""Exercise the static site and temporary published-round fixtures in local Edge."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import shutil
import sys
import tempfile
from threading import Thread

from playwright.sync_api import sync_playwright
from build_site import ROOT, build

sys.path.insert(0, str(ROOT / 'tests'))
from test_static_site import make_fixture


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main():
    screenshots = ROOT / 'test-results'
    screenshots.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        fixture = root / 'fixture'
        make_fixture(fixture)
        published = build(fixture, '/trading-comp-website')
        web = root / 'web'
        shutil.copytree(build(), web)
        shutil.copytree(published, web / 'trading-comp-website')
        server = ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=str(web)))
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f'http://127.0.0.1:{server.server_port}'
        errors = []
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(channel='msedge', headless=True)
                context = browser.new_context(java_script_enabled=False, accept_downloads=True)
                page = context.new_page()
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.on('response', lambda response: errors.append(f'{response.status} {response.url}') if response.status >= 400 else None)
                for width in (1440, 390):
                    page.set_viewport_size({'width': width, 'height': 900})
                    for path, name in (('/', 'home'), ('/documentation/', 'documentation'), ('/rounds/', 'rounds')):
                        response = page.goto(base + path)
                        assert response.status == 200
                        assert page.locator('h1').count() == 1
                        assert page.locator('form').count() == 0
                        assert page.locator('body').evaluate('(el) => el.scrollWidth <= window.innerWidth'), path
                        page.screenshot(path=str(screenshots / f'static-{name}-{width}.png'), full_page=True)

                site = base + '/trading-comp-website'
                page.goto(site + '/')
                assert page.locator('.rank').all_text_contents() == ['01', '01', '03']
                assert page.locator('script').count() == 0
                page.get_by_role('link', name='Alpha', exact=True).click()
                assert 'Joint #1' in page.locator('.performance-summary').inner_text()
                page.get_by_role('navigation', name='Main navigation').get_by_role('link', name='Leaderboard', exact=True).click()
                page.get_by_role('navigation', name='Leaderboard standings').get_by_role('link', name='Round 1', exact=True).click()
                assert page.locator('h2').inner_text() == 'Round 1 leaderboard'
                assert page.locator('.score').first.inner_text() == '30.0000000001'
                page.get_by_role('link', name='Current round', exact=True).click()
                assert page.url == site + '/rounds/round-1/'
                page.get_by_text('Which data?', exact=True).click()
                assert page.get_by_text('Use the released dataset.', exact=True).is_visible()
                with page.expect_download() as download:
                    page.get_by_role('link', name='Download', exact=True).click()
                assert Path(download.value.path()).read_bytes() == (fixture / 'content/downloads/prices.csv').read_bytes()
                assert page.locator('body').evaluate('(el) => el.scrollWidth <= window.innerWidth')
                page.screenshot(path=str(screenshots / 'static-round-mobile.png'), full_page=True)
                page.set_viewport_size({'width': 1440, 'height': 1000})
                page.screenshot(path=str(screenshots / 'static-round-desktop.png'), full_page=True)
                page.goto(site + '/rounds/round-2/')
                assert page.get_by_text('This round hasn’t opened yet', exact=True).is_visible()
                assert page.get_by_role('link', name='Download', exact=True).count() == 0
                page.goto(site + '/rounds/round-3/')
                assert page.get_by_role('link', name='Download', exact=True).count() == 1
                page.goto(site + '/documentation/')
                page.get_by_text('Optional starter and ZIP helper', exact=True).click()
                with page.expect_download() as download:
                    page.get_by_role('link', name='Download boilerplate', exact=True).click()
                assert Path(download.value.path()).read_bytes()[:2] == b'PK'

                # Cards show only the countdown; individual pages keep the full timetable.
                page.goto(base + '/rounds/')
                assert page.locator('.round-card').count() == 4
                assert page.locator('.page-heading').count() == 0
                assert page.locator('time').count() == 0
                assert page.locator('.round-title').first.inner_text() == 'Market Making'
                assert page.locator('.concealed-title').count() == 3
                assert page.locator('.concealed-title').first.evaluate('(el) => getComputedStyle(el).filter') == 'blur(6px)'
                assert page.locator('.round-countdown:visible').count() == 0
                page.goto(base + '/rounds/round-1/')
                assert page.locator('time').count() == 2
                assert 'Wed 2 Dec 2026, 6pm GMT' in page.locator('body').inner_text()
                page.goto(base + '/rounds/round-4/')
                assert 'Thu 10 Dec 2026, 5pm GMT' in page.locator('body').inner_text()
                page.goto(base + '/')
                assert page.get_by_alt_text('Jane Street', exact=True).is_visible()
                assert page.locator('.sponsor img').evaluate('(img) => img.complete && img.naturalWidth > 0')
                assert page.locator('.sponsor-logo').evaluate('(el) => getComputedStyle(el).backgroundColor') == 'rgba(0, 0, 0, 0)'
                assert page.locator('.stats').count() == 0
                assert 'The organisers have not published results for these standings yet.' not in page.locator('body').inner_text()

                live = browser.new_context(timezone_id='America/New_York')
                live.add_init_script("window.testClock = Date.parse('2026-11-29T12:00:00Z'); Date.now = () => window.testClock;")
                timers = live.new_page()
                timers.on('pageerror', lambda error: errors.append(str(error)))
                timers.on('response', lambda response: errors.append(f'{response.status} {response.url}') if response.status >= 400 else None)
                timers.goto(base + '/rounds/')
                assert timers.locator('.round-countdown').first.inner_text() == 'Opens in 3d 6h 00m 00s'
                assert timers.locator('.round-countdown').last.inner_text() == 'Opens in 9d 5h 00m 00s'
                assert timers.locator('.round-card-open').count() == 0
                for width in (1440, 390):
                    timers.set_viewport_size({'width': width, 'height': 900})
                    assert timers.locator('body').evaluate('(el) => el.scrollWidth <= window.innerWidth')
                    timers.screenshot(path=str(screenshots / f'static-rounds-{width}.png'), full_page=True)
                # Advance the clock and let the actual interval update the display.
                timers.evaluate("window.testClock = Date.parse('2026-12-02T17:59:59Z')")
                timers.wait_for_function("document.querySelector('.round-countdown').textContent === 'Opens in 0h 00m 01s'")
                timers.evaluate("window.testClock += 1000; document.dispatchEvent(new Event('visibilitychange'))")
                assert timers.locator('.round-countdown').first.inner_text() == 'Closes in 1d 23h 00m 00s'
                assert timers.locator('.round-card-open').count() == 1
                assert timers.locator('.round-card-open .round-title').inner_text() == 'Market Making'
                assert timers.locator('.round-card-open .badge').inner_text() == 'Open'
                assert timers.locator('.round-card-open .badge').evaluate('(el) => getComputedStyle(el).color') == 'rgb(255, 255, 255)'
                assert timers.locator('.round-card-open').evaluate('(el) => getComputedStyle(el).backgroundColor') == 'rgb(21, 45, 80)'
                assert timers.locator('.round-card-open .round-title a').evaluate('(el) => getComputedStyle(el).color') == 'rgb(255, 255, 255)'
                for width in (1440, 390):
                    timers.set_viewport_size({'width': width, 'height': 900})
                    assert timers.locator('body').evaluate('(el) => el.scrollWidth <= window.innerWidth')
                    timers.screenshot(path=str(screenshots / f'static-rounds-open-{width}.png'), full_page=True)
                timers.evaluate("window.testClock = Date.parse('2026-12-04T16:59:59Z'); document.dispatchEvent(new Event('visibilitychange'))")
                assert timers.locator('.round-countdown').first.inner_text() == 'Closes in 0h 00m 01s'
                assert timers.locator('.round-countdown').nth(1).inner_text() == 'Opens in 0h 00m 01s'
                timers.evaluate("window.testClock += 1000; document.dispatchEvent(new Event('visibilitychange'))")
                assert timers.locator('.round-countdown').first.inner_text() == 'Round ended'
                assert timers.locator('.round-countdown').nth(1).inner_text() == 'Closes in 2d 0h 00m 00s'
                assert timers.locator('.round-card-open').count() == 1
                assert timers.locator('.round-card').nth(1).evaluate("(el) => el.classList.contains('round-card-open')")
                timers.goto(base + '/rounds/round-1/')
                assert timers.locator('.round-countdown').inner_text() == 'Opens in 3d 6h 00m 00s'
                timers.evaluate("window.testClock = Date.parse('2026-12-02T18:00:00Z'); document.dispatchEvent(new Event('visibilitychange'))")
                assert timers.locator('.round-countdown').inner_text() == 'Closes in 1d 23h 00m 00s'
                timers.goto(base + '/rounds/')
                timers.evaluate("window.testClock = Date.parse('2026-12-10T17:00:00Z'); document.dispatchEvent(new Event('visibilitychange'))")
                assert timers.locator('.round-countdown').all_text_contents() == ['Round ended'] * 4
                assert timers.locator('.round-card-open').count() == 0
                browser.close()
        finally:
            server.shutdown()
            server.server_close()
            thread.join()
        assert not errors, '\n'.join(errors)
    print('Browser checks passed: desktop/mobile, sponsor, four rounds, countdown boundaries, no-JS timetable, standings, FAQs, downloads, and project paths.')


if __name__ == '__main__':
    main()
