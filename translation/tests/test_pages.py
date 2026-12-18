"""The hub's pages in a browser, without any game: no error, no text missing, nothing asked of another site, the keyboard in the lists.
Skipped without playwright or Chrome."""
import json, re, tempfile, unittest
from pathlib import Path
from unittest import mock

from hub import edition as E
from translation import sources

try:
    from playwright.sync_api import Error, sync_playwright
except ImportError:
    sync_playwright = None

PAGES = ["#/library", "#/welcome", "#/library/nes/dq1", "#/library/mobile/dq4/settings", "#/library/mobile/dq5", "#/library/snes/dq3", "#/studio", "#/studio/mobile/dq4", "#/translation",
         "#/settings", "#/settings/appearance", "#/settings/access", "#/settings/controls", "#/settings/files", "#/settings/programs"]
KEY = re.compile(r"^[a-z][a-z0-9]*(\.[a-z0-9_]+)+$")             # (a text of the hub's packs not found: its key shown)


@unittest.skipUnless(sync_playwright, "playwright is not installed")
class PagesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        for name, folder in (("DATA", "data"), ("CACHE", "data/cache")):
            patch = mock.patch.object(sources, name, Path(self.tmp.name) / folder)
            patch.start()
            self.addCleanup(patch.stop)
        for name in ("EDITION", "PRD"):
            patch = mock.patch.object(E, name, getattr(E, name))
            patch.start()
            self.addCleanup(patch.stop)
        self.play = sync_playwright().start()
        self.addCleanup(self.play.stop)
        try:
            self.browser = self.play.chromium.launch(channel="chrome")
        except Error:
            self.skipTest("Chrome is not installed")
        self.addCleanup(self.browser.close)

    def open(self, edition="dev"):
        from hub.server import serve
        E.EDITION, E.PRD = edition, edition == "prd"
        server, url, _ = serve(warm=False)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        page, self.wrong = self.browser.new_page(viewport={"width": 1280, "height": 800}), []
        page.on("pageerror", lambda e: self.wrong.append(f"{page.url}: {e}"))
        page.on("request", lambda r: None if r.url.startswith((url, "data:", "blob:")) else self.wrong.append("asked of another site: " + r.url))
        page.goto(url)
        page.wait_for_selector("#hub-boot", state="detached")
        self.assertEqual(page.evaluate("window.EDITION"), edition)
        return page

    def go(self, page, hash):
        page.evaluate("(h) => { location.hash = h; }", hash)
        page.wait_for_function("() => !document.querySelector('#view.holding') && document.querySelector('#view h1')")

    def test_every_page(self):
        for edition in ("dev", "prd"):
            page = self.open(edition)
            self.assertEqual(page.evaluate("document.querySelectorAll('.welcome.first').length"), 1, "no game yet: the page that adds them")
            for hash in PAGES:
                with self.subTest(edition=edition, page=hash):
                    self.go(page, hash)
                    texts = page.evaluate("""() => [...document.querySelectorAll('#app *')].flatMap((e) => [...[...e.childNodes].filter((n) => n.nodeType === 3).map((n) => n.data.trim()), e.title || '', e.getAttribute('aria-label') || ''])""")
                    self.assertEqual([x for x in texts if KEY.match(x) and not x.endswith(".apk")], [])
            self.assertEqual(self.wrong, [])
        self.assertEqual(sources.catalog(), json.loads(sources.CATALOG.read_text("utf-8")), "the catalogue is shared: nothing changes it")

    def test_the_search_and_the_lists(self):
        rom = sources.DATA / "games" / "nes" / "dq1" / "made up.nes"
        rom.parent.mkdir(parents=True)
        rom.write_bytes(b"NES\x1a" + bytes(16))
        page = self.open("prd")
        self.assertEqual(page.locator("#side-games .sgame").count(), 1, "the menu: the player's games alone")
        self.assertEqual(page.locator(".hcard").count(), 5)
        page.keyboard.press("Control+k")
        page.keyboard.type("joker 3")
        page.keyboard.press("Enter")
        page.wait_for_function("() => location.hash.startsWith('#/library/3ds/dqm-joker3')")
        self.go(page, "#/settings/access")
        page.locator("[data-set=scale]").first.focus()
        page.keyboard.press("ArrowRight")
        self.assertEqual(page.evaluate("document.activeElement.dataset.value"), "l", "the arrows in a group of choices")
        self.go(page, "#/library")
        page.wait_for_function("() => document.activeElement.tagName === 'H1'")     # (the keyboard goes on from the page's title)
        self.assertEqual(self.wrong, [])


if __name__ == "__main__":
    unittest.main()
