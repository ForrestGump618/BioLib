"""Run after build_site.py with Playwright installed. Optional URL checks the deployed bundle."""
from __future__ import annotations

import json
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def verify(browser, base: str, width: int, local: bool):
    page = browser.new_page(viewport={"width": width, "height": 900})
    page.set_default_timeout(15000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(base, wait_until="networkidle", timeout=60000)
    expect(page.locator(".hero")).to_be_visible()
    assert not page.evaluate('performance.getEntriesByType("resource").some(r=>r.name.includes("snapshot.json")||r.name.includes("authority-"))')
    assert page.evaluate("""performance.getEntriesByType("resource").filter(r=>r.name.includes("/data/")).length""") == 1
    page.locator("[data-action=theme]").click()
    assert page.evaluate('localStorage.getItem("shokax-color-scheme")') in ("dark", "light")
    page.locator("#network summary").click()
    expect(page.locator("#network a")).to_have_count(4)
    page.keyboard.press("Escape")
    assert not page.locator("#network").evaluate("n=>n.open")
    for key in ("overview", "graph", "candidates", "theorems", "authority", "evidence", "axioms", "activity"):
        page.locator(f'#tabs [href="#/{key}"]').click()
        expect(page.locator("#view h1")).to_be_visible()
        expect(page.locator(".error")).to_have_count(0)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), key
        assert page.locator("#tabs").evaluate("nav => nav.scrollWidth <= nav.clientWidth"), key
        assert page.locator("#tabs [aria-current]").evaluate(
            "tab => parseFloat(getComputedStyle(tab, '::after').bottom) >= 4"), key
        if key == "evidence" and page.locator("#view > details").count():
            for _ in range(2):
                assert page.evaluate("""() => document.querySelector('#filters').getBoundingClientRect().top -
                    document.querySelector('#view > details').getBoundingClientRect().bottom >= 14""")
                page.locator("#view > details summary").click()
        if key == "candidates" and width <= 610:
            assert page.evaluate("""() => Math.abs(document.querySelector('#filters a').getBoundingClientRect().top -
                document.querySelector('#filters select:last-of-type').getBoundingClientRect().top) < 8""")
    page.locator('#tabs [href="#/authority"]').click()
    page.locator("#filters select[name=source]").select_option("rhea")
    page.locator("#filters input").fill("RHEA:10000")
    expect(page.locator(".record")).to_have_count(1)
    page.reload(wait_until="networkidle")
    expect(page.locator("#filters input")).to_have_value("RHEA:10000")
    page.locator(".record").first.click()
    expect(page.locator("a.out").first).to_have_attribute("href", "https://www.rhea-db.org/rhea/10000")
    page.locator(".detail a.solid").click()
    expect(page.locator(".selection")).to_be_visible()
    expect(page.locator(".step .chosen")).to_have_count(1)
    assert page.locator(".chain [data-node]").count() >= 12
    for ref in page.locator(".chain [data-node]").evaluate_all("xs=>xs.map(a=>a.href)"):
        page.goto(ref)
        expect(page.locator(".detail h1")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), ref
    page.keyboard.press("Control+k")
    page.locator("#search").fill("SIGNOR-196116")
    expect(page.locator("#hits a").first).to_contain_text("专业数据库")
    page.keyboard.press("Enter")
    expect(page.locator(".detail .tag")).to_contain_text("SIGNOR-196116")
    page.locator('#tabs [href="#/theorems"]').click()
    page.locator(".more").click()
    expect(page.locator(".record")).to_have_count(24)
    page.locator('#tabs [href="#/evidence"]').click()
    published = json.loads((ROOT / "web/data/snapshot.json").read_text(encoding="utf8"))["papers"]
    if published.get("public_exports"):
        expect(page.locator(".switch a").first).to_contain_text(f"{published['total']} / {published['total']}")
        page.locator("#filters input").fill(published["items"][-1]["pmid"])
        expect(page.locator(".record")).to_have_count(1)
        page.locator(".record").first.click()
        expect(page.locator(".detail .note")).to_contain_text("公开导出来源")
        expect(page.locator(".detail .note a")).to_have_attribute(
            "href", "https://github.com/ForrestGump618/BioLib/blob/" + published["public_exports"][-1]["commit"] + "/web/data/snapshot.json")
        page.locator('#tabs [href="#/evidence"]').click()
    page.locator(".switch a").last.click()
    expect(page.locator(".record").first).to_contain_text("待全文核验")
    if local and width > 1000:
        page.route("https://example.invalid/**", lambda route: route.abort())
        page.goto(base + "?api=https://example.invalid/")
        expect(page.locator("#notice")).to_contain_text("站内快照")
        expect(page.locator("body")).to_have_attribute("data-mode", "snapshot")
        snapshot = json.loads((ROOT / "web/data/snapshot.json").read_text(encoding="utf8"))
        def reply(route):
            key = route.request.url.split("/api/")[-1].split("?")[0]
            data = snapshot[key]
            if key == "papers":
                data = {**data, "total": len(data["items"])}
            route.fulfill(json=data, headers={"Access-Control-Allow-Origin": "*"})
        page.route("https://fixture.invalid/**", reply)
        page.goto(base + "?api=https://fixture.invalid/")
        expect(page.locator("body")).to_have_attribute("data-mode", "live")
    assert not errors, errors
    print(f"OK {width}px, eight sections, graph, filters, search, detail links and theme")
    page.close()


def main():
    local = len(sys.argv) == 1
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(ROOT / "dist"))) as server:
        if local:
            Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}/" if local else sys.argv[1]
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            for width in (1366, 390):
                verify(browser, base, width, local)
            browser.close()
        if local:
            server.shutdown()


if __name__ == "__main__":
    main()
