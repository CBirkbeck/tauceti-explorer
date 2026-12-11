#!/usr/bin/env python3
"""Verify the packaged public routes under the GitHub Pages project path."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import sys

from playwright.sync_api import sync_playwright

PREFIX = "/tauceti-explorer"
ROOT = Path(sys.argv[1]).resolve()


class Pages(SimpleHTTPRequestHandler):
    def translate_path(self, path):
        if not path.startswith(PREFIX + "/"):
            return str(ROOT / "__missing__")
        return super().translate_path(path[len(PREFIX):])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def log_message(self, *args):
        pass


with ThreadingHTTPServer(("127.0.0.1", 0), Pages) as server:
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}{PREFIX}/"
    for route in ("", "tauceti/", "definitions.html", "items.html", "data/items/index.json"):
        with urlopen(Request(base + route, method="HEAD")) as response:
            assert response.status == 200, route
    for route in ("data/atlas.json", "data/tauceti-progress.json", "data/tauceti-readmes.json",
                  "data/tauceti-prs-readmes.json", "content/campaign/ArithmeticKTheory/README.md"):
        try:
            with urlopen(Request(base + route, method="HEAD")):
                raise AssertionError(f"Raw sources still served: {route}")
        except HTTPError as e:
            assert e.code == 404, (route, e.code)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv("ATLAS_CHROME"))
        page = browser.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "definitions.html")
        assert "Key definitions" in page.title()
        assert page.locator("article.entry").count() > 0
        assert not page.locator('a[href^="index.html#"][href*="layer="]').count()
        page.goto(base + "items.html")
        page.wait_for_function("window.TauItems?.ready && TauItems.results() > 0")
        page.locator(".item").first.click()
        page.locator("#panel .where").first.wait_for()
        assert not errors, errors
        browser.close()
    server.shutdown()
print("Public Pages routes, both catalogues, and absence of legacy roadmap sources verified")
