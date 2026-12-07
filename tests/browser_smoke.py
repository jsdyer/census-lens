"""Exercise the published tool at a project subpath in Chromium."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os, shutil
import tempfile
import threading
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main():
    screenshots = ROOT / "browser-checks"
    screenshots.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as temporary:
        shutil.copytree(ROOT / "dist", Path(temporary) / "example-tool")
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=temporary))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path=os.environ.get('PLAYWRIGHT_CHROMIUM_EXECUTABLE'))
                page = browser.new_page(viewport={"width": 1280, "height": 1000})
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.set_viewport_size({"width": 320, "height": 740})
                page.goto(f"http://127.0.0.1:{server.server_port}/example-tool/2026-release-calendar.html")
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                with page.expect_download() as event:
                    page.locator(".save[download]").click()
                assert event.value.path().read_text().count("BEGIN:VEVENT") == 7
                page.fill("#topic-search", "housing")
                assert page.locator(".dates li:visible").count() == 1
                with page.expect_download() as single:
                    page.locator("#housing a[download]").click()
                saved = single.value.path().read_text()
                assert saved.count("BEGIN:VEVENT") == 1 and "20270908" in saved
                page.fill("#topic-search", "salaries")
                assert page.locator(".dates li:visible").get_attribute("id") == "income"
                page.locator('.shortcuts a[href="#age"]').click()
                assert page.url.endswith("#age") and page.locator("#age").is_visible()
                assert page.locator("#age .date-link").get_attribute("href") == "#age"
                assert page.locator("#age small").inner_text()
                page.fill("#topic-search", "nonexistent")
                assert "No matching" in page.locator("#match").inner_text()
                page.click("#show-all")
                assert page.locator(".dates li:visible").count() == 7
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.set_viewport_size({"width": 1280, "height": 1000})
                page.goto(f"http://127.0.0.1:{server.server_port}/example-tool/")
                page.wait_for_selector("#content:visible")
                assert "132,603" in page.locator(".big").first.inner_text()
                page.select_option("#left","2021A00055915002")
                assert "28,963" in page.locator(".big").first.inner_text()
                page.select_option("#topic","Housing")
                assert page.locator("#table tbody tr").count()>=4
                page.select_option("#feature","11")
                page.context.grant_permissions(["clipboard-read","clipboard-write"])
                page.click("#copy")
                page.wait_for_function("document.querySelector('#copy-status').textContent.includes('copied')")
                link=page.evaluate("navigator.clipboard.readText()")
                assert 'indicator=1416' in link and 'Langley' not in link
                page.goto(link)
                page.wait_for_selector("#content:visible")
                assert page.input_value("#left")=="2021A00055915002"
                assert page.input_value("#topic")=="Housing" and page.input_value("#feature")=="11"
                assert "percentage points" in page.inner_text("#summary")
                page.fill("#find1","an unmatched place name")
                assert page.locator("#copy").is_disabled()
                assert page.locator("#download").is_disabled()
                page.fill("#find1","Langley")
                page.select_option("#left","2021A00055915001")
                assert not page.locator("#download").is_disabled()
                with page.expect_download():
                    page.click("#download")
                page.screenshot(path=str(screenshots / "desktop.png"), full_page=True)
                page.set_viewport_size({"width": 390, "height": 844})
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                page.screenshot(path=str(screenshots / "mobile.png"), full_page=True)
                assert not errors, errors
                browser.close()
            print("Browser checks passed: project subpath, published values, filters and mobile layout")
        finally:
            server.shutdown()


if __name__ == "__main__":
    main()
