"""Check navigation, images, score controls, deep links and zoom in Chromium."""
import argparse
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@contextmanager
def serve(path):
    if path.startswith(("https://", "http://")):
        yield path.rstrip("/") + "/"
        return
    handler = partial(QuietHandler, directory=str(Path(path).resolve()))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/"
        finally:
            server.shutdown()
            thread.join()


def check(browser, url, width, screenshots):
    page = browser.new_page(viewport={"width": width, "height": 900})
    page.set_default_timeout(30000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("response", lambda r: errors.append((r.status, r.url)) if r.status >= 400 and "favicon" not in r.url else None)

    def images(css, n):
        page.locator(css).first.scroll_into_view_if_needed()
        page.eval_on_selector_all(css, "imgs => imgs.forEach(im => im.loading='eager')")
        page.wait_for_function("""([css,n]) => {
          const imgs = Array.from(document.querySelectorAll(css));
          return imgs.length===n && imgs.every(im => im.complete && im.naturalWidth>0);
        }""", arg=[css, n])

    def section(i, label):
        tabs = page.locator("#gc-suite .gc-tabs a")
        tabs.nth(i).wait_for()
        assert tabs.count() == 3 and tabs.nth(i).get_attribute("aria-current") == "page"
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        print(width, label, page.locator("h1").first.inner_text(), flush=True)
        if screenshots:
            page.screenshot(path=screenshots / f"{label}-{width}.png")

    page.goto(url, wait_until="domcontentloaded")
    section(0, "edit")
    assert page.locator("article").count() == 60
    images("article:first-of-type figure:first-of-type img", 1)
    page.locator(".gc-tabs a").nth(1).click()
    section(1, "gen")
    page.locator("#dailyToggle").click()
    assert "14" in page.locator("#hit").inner_text()
    page.goto(url + "geneval/#ge-044", wait_until="domcontentloaded")
    page.reload(wait_until="domcontentloaded")
    images("#ge-044 img", 6)
    page.locator('#ge-044 [data-zoom="A"]').click()
    images("#zoom img", 1)
    assert page.locator("#zoom img").get_attribute("src").endswith(".webp")
    page.keyboard.press("Escape")
    page.locator(".gc-tabs a").nth(2).click()
    section(2, "map")
    page.goto(url + "mindbench/#m24", wait_until="domcontentloaded")
    page.reload(wait_until="domcontentloaded")
    images("#item img", 3)
    assert page.locator("#item .id").inner_text().lower() == "m24"
    assert page.locator("#item .check").count() == 3
    page.locator('#item [data-photo="2"]').click()
    images("dialog[open] img", 1)
    page.keyboard.press("Escape")
    page.locator(".gc-tabs a").nth(0).click()
    section(0, "return")
    page.close()
    assert not errors, errors[:3]


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("site", help="Local Pages checkout or https://.../-GenClaw/")
    ap.add_argument("--widths", nargs="+", type=int, default=[1366, 375])
    ap.add_argument("--screenshots", type=Path)
    args = ap.parse_args()
    with serve(args.site) as base, sync_playwright() as pw:
        browser = pw.chromium.launch()
        for width in args.widths:
            check(browser, base, width, args.screenshots)
        browser.close()
    print("PASS")
