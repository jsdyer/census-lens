"""Run after the offline build. Check chart column alignment and source links."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import tempfile
import threading
from playwright.sync_api import sync_playwright


def main():
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        (Path(tmp)/'census-lens').symlink_to(root/'dist', target_is_directory=True)
        server = ThreadingHTTPServer(('127.0.0.1', 0), partial(SimpleHTTPRequestHandler, directory=tmp))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            browser = pw.chromium.launch(executable_path=os.environ.get('PLAYWRIGHT_CHROMIUM_EXECUTABLE'))
            for width, scripts in [(320, True), (390, False), (1100, True)]:
                page = browser.new_page(viewport=dict(width=width, height=900), java_script_enabled=scripts)
                page.goto(f'http://127.0.0.1:{server.server_port}/census-lens/ages/')
                if scripts:
                    page.fill('#find-area', 'quebec rouyn')
                    assert page.locator('li:visible').count() == 1
                page.locator('[href="2021s0504485/"]').click()
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                if scripts:
                    page.select_option('#measure', 'count')
                    assert page.locator('.number').first.is_visible()
                row = page.locator('a.pair').first
                for i, selector in enumerate(['b', '.children', '.seniors']):
                    heading = page.locator('.key b').nth(i).bounding_box()
                    assert abs(heading['x'] - row.locator(selector).bounding_box()['x']) < 1
                year = row.locator('b').inner_text()
                row.click()
                assert page.url.endswith('#y' + year)
                with page.expect_download() as download:
                    page.locator('[download]').click()
                assert 'Rouyn-Noranda' in download.value.path().read_text()
                page.close()
            browser.close()
        finally:
            server.shutdown()
            server.server_close()


if __name__ == '__main__':
    main()
