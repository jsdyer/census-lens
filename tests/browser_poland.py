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
    source = json.loads((ROOT / "dist/data/poland.json").read_text())
    local = base.startswith("http://127.0.0.1")
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE"))
        page = browser.new_page(viewport={"width": 1280, "height": 950})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(base, wait_until="domcontentloaded")
        page.locator('a[href="./poland/"]').click()
        page.locator("#comparison").wait_for()
        assert len(source["years"]) == page.locator("#series tr").count()
        assert page.locator("#a option").count() == len(source["places"])
        assert page.input_value("#a") == "011212001011" and page.input_value("#b") == "011212001022"
        page.select_option("#year", "2025")
        page.select_option("#metric", "older")
        assert not page.locator("#manual-link").is_visible()
        by_id = {row["id"]: row for row in source["places"]}
        for i, row in enumerate([by_id["011212001011"], by_id["011212001022"]]):
            n = source["years"].index("2025")
            total = row["counts"][0][n]
            assert f"{total:,}" == page.locator("#cards .big").nth(i).inner_text()
            assert str(row["id"]) in page.locator("#cards a").nth(i).get_attribute("href")
            assert f"{row['counts'][2][n]/total:.1%}" == page.locator("tr.selected td").nth(i).inner_text().strip()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.screenshot(path=shots / "poland.png", full_page=True)
        page.set_viewport_size({"width": 320, "height": 740})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.screenshot(path=shots / "poland-mobile.png", full_page=True)
        page.fill("#find-a", "Bochnia rural")
        assert page.input_value("#a") == "011212001022"
        assert "same municipality" in page.inner_text("#notice")
        page.fill("#find-a", "no such place here")
        assert not page.locator("#results").is_visible()
        page.fill("#find-a", "Ksiaz Wielki")
        assert page.locator("#a option").count() >= 2
        page.select_option("#a", "011212008042")
        assert "No record" in page.inner_text("#cards")
        page.select_option("#year", "2020")
        assert "No record" not in page.inner_text("#cards")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert "Ksiaz" not in page.url
        page.reload(wait_until="domcontentloaded")
        page.locator("#comparison").wait_for()
        assert page.input_value("#a") == "011212008042" and page.input_value("#year") == "2020"
        assert page.input_value("#metric") == "older"
        with page.expect_download() as event:
            page.click("#download")
        csv = event.value.path().read_text()
        assert len(csv.splitlines()) == 2 * len(source["years"]) + 1
        assert "011212008042" in csv and "Statistics Poland" in csv
        if local:
            page.route("**/api-health.json", lambda r: r.fulfill(json=[{
                "key": "PL_BDL_CLIENT_ID", "status": "rejected", "checkedAt": source["checkedAt"]
            }]))
            page.reload(wait_until="domcontentloaded")
            page.locator("#warning").wait_for()
            assert "failed" in page.inner_text("#warning") and page.locator("#results").is_visible()
            page.route("**/data/poland.json", lambda r: r.fulfill(status=503))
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
