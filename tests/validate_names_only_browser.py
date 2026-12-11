#!/usr/bin/env python3
"""Check public and offline Atlas without requiring any roadmap prose."""
import os
import re
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

ROUTES = ("index.html", "tauceti/index.html")
FORBIDDEN = {
    "readme", "readmeUrl", "readmeCitations", "summary", "description",
    "statusMarkdown", "progressMarkdown", "markdown", "statement", "evidence",
    "remaining", "frontier", "documents", "sections",
}
ROOT = Path(sys.argv[1]).resolve()
FIXTURE = sys.argv[2] if len(sys.argv) > 2 else "ArithmeticKTheory"


def inspect(page):
    page.wait_for_function("window.TauExplorer?.data?.namesOnly === true")
    entries = page.evaluate("""name => {
        const d = TauExplorer.data, keys = new Set();
        const visit = x => {if (!x || typeof x !== 'object') return;
            for (const [k,v] of Object.entries(x)) {keys.add(k); visit(v);}
        }; visit(d);
        return {keys: [...keys], fixture: d.roadmaps.find(r =>
                r.id.endsWith('/'+name)),
                roadmaps: d.roadmaps.length, stages: d.stages.length};
    }""", FIXTURE)
    assert not FORBIDDEN.intersection(entries["keys"]), FORBIDDEN.intersection(entries["keys"])
    fixture = entries["fixture"]
    assert fixture and fixture["sourcePath"] == (
        "https://github.com/TauCetiProject/TauCetiRoadmap/blob/main/"
        + fixture["id"].removeprefix("tauceti:") + "/README.md"
    ), fixture
    sid = fixture["stages"][0]
    assert re.fullmatch(r".+#layer-[0-9a-f]{20}", sid)
    page.evaluate("id => TauExplorer.openItem(id)", fixture["id"])
    box = page.locator("#inspector-content")
    link = box.get_by_role("link", name="Open source roadmap ↗")
    assert link.get_attribute("href") == fixture["sourcePath"]
    assert box.locator(".progress-caption").count() == 1
    page.evaluate("id => TauExplorer.openStage(id)", sid)
    assert "Layer 1" in box.inner_text()
    assert not box.locator(".source-layer,.source-stage-description,.stage-description").count()
    assert box.get_by_role("link", name="Open source roadmap ↗").get_attribute("href") == fixture["sourcePath"]
    return (entries["roadmaps"], entries["stages"])


with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.getenv("ATLAS_CHROME"))
    for name in ROUTES:
        for width in (1440, 390):
            context = browser.new_context(viewport={"width": width, "height": 850},
                                          has_touch=width < 500, accept_downloads=True)
            context.route("https://**/*", lambda route: route.abort())
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto((ROOT / name).as_uri())
            sizes = inspect(page)
            if width == 1440:
                with page.expect_download() as download:
                    page.locator("#download-offline").evaluate("el => el.click()")
                with tempfile.TemporaryDirectory() as tmp:
                    path = Path(tmp) / "offline.html"
                    download.value.save_as(str(path))
                    page.goto(path.as_uri())
                    assert inspect(page) == sizes
            assert not errors, errors
            print(name, width, *sizes, "passed", flush=True)
            context.close()
    browser.close()
