"""Check Census Lens at its normal project subpath on narrow and wide screens."""
from functools import partial
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import tempfile
import threading
from playwright.sync_api import sync_playwright

from browser_smoke import QuietHandler, ROOT


def check(base):
    shots = ROOT / "browser-checks"
    shots.mkdir(exist_ok=True)
    source = json.loads((ROOT / "dist/data/japan.json").read_text())
    local = base.startswith("http://127.0.0.1")
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE"))
        page = browser.new_page(viewport={"width": 1280, "height": 950})
        errors, requests = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda req: requests.append(req.url))
        page.goto(base, wait_until="domcontentloaded")
        page.locator('a[href="./japan/"]').click()
        page.locator("#comparison").wait_for()
        assert page.locator("#a option").count() == source["count"]
        assert page.input_value("#a") == "40130" and page.input_value("#b") == "40100"
        assert "1,662,793" in page.inner_text("#cards") and "903,592" in page.inner_text("#cards")
        assert "637" in page.inner_text("#pattern")
        assert page.locator("#changes .change").count() == 4
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.screenshot(path=shots / "japan.png", full_page=True)
        page.fill("#find-a", "14100")
        assert "3,750,952" in page.inner_text("#cards") and "Yokohama-shi" in page.inner_text("#cards")
        assert page.locator("#changes .change").count() == 5
        assert "a=14100" in page.url
        page.reload(wait_until="domcontentloaded")
        page.locator("#comparison").wait_for()
        assert page.input_value("#a") == "14100"
        page.set_viewport_size({"width": 320, "height": 740})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.screenshot(path=shots / "japan-mobile.png", full_page=True)
        page.check("#opposite")
        assert page.locator("#a option").count() == 637
        page.fill("#find-a", "no such place here")
        assert not page.locator("#results").is_visible()
        page.uncheck("#opposite")
        page.fill("#find-a", "北九州市")
        assert "same municipality" in page.inner_text("#notice")
        page.fill("#find-a", "Futaba-machi")
        assert page.input_value("#a") == "07546" and "Futaba" not in page.url
        assert "2020 count unavailable" in page.inner_text("#cards") and "211" in page.inner_text("#cards")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        with page.expect_download() as event:
            page.locator("#download").click()
        csv = event.value.path().read_text()
        assert len(csv.splitlines()) == 5 and "07546" in csv and "e-Stat" in csv
        assert not any("api.e-stat.go.jp" in url or "Futaba" in url for url in requests)
        if local:
            page.route("**/api-health.json", lambda r: r.fulfill(json=[{
                "key": "ESTAT_APP_ID", "status": "rejected", "checkedAt": source["checkedAt"]
            }]))
            page.reload(wait_until="domcontentloaded")
            page.locator("#warning").wait_for()
            assert "failed" in page.inner_text("#warning") and page.locator("#results").is_visible()
            page.route("**/data/japan.json", lambda r: r.fulfill(status=503))
            page.reload(wait_until="domcontentloaded")
            page.locator("#warning").wait_for()
            assert "could not be loaded" in page.inner_text("#warning")
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    if os.getenv("CENSUS_LIVE"):
        check("https://coolcode.ca/census-lens/")
    else:
        with tempfile.TemporaryDirectory() as temporary:
            shutil.copytree(ROOT / "dist", Path(temporary) / "census-lens")
            server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=temporary))
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                check(f"http://127.0.0.1:{server.server_port}/census-lens/")
            finally:
                server.shutdown()
