"""可选 Playwright 回归。传入已构建的 BioLib 网站地址。"""
import sys

from playwright.sync_api import expect, sync_playwright


def check(browser, url, width):
    context = browser.new_context(viewport={"width": width, "height": 820})
    page = context.new_page()
    page.goto(url + "#/authority")
    expect(page.locator('[data-action="more"]')).to_be_visible()
    page.locator("#network summary").click()
    sites = page.locator("#network nav a[href^='https:']")
    expect(sites).to_have_count(3)
    for link in sites.all():
        link.click(trial=True)  # Includes browser hit testing without leaving the fixture.
    page.locator("#network summary").click()
    page.locator('[data-action="more"]').click()
    row = page.locator(".record").nth(15)
    row.evaluate("el=>el.scrollIntoView({block:'center',behavior:'instant'})")
    page.wait_for_timeout(600)
    original = page.url
    y = page.evaluate("scrollY")
    row.click()
    save = page.locator('[data-action="save"]')
    save.click()
    expect(save).to_have_attribute("aria-pressed", "true")
    page.reload()
    expect(save).to_have_attribute("aria-pressed", "true")
    page.locator("[data-list-back]").click()
    expect(page).to_have_url(original)
    expect(page.locator(".record")).to_have_count(24)
    page.wait_for_function("y=>Math.abs(scrollY-y)<3", arg=y)
    page.locator('#tabs a[href="#/bookmarks"]').click()
    page.locator(".saved-row a").click()
    expect(save).to_have_attribute("aria-pressed", "true")
    page.go_back()
    page.locator('[data-action="remove"]').click()
    expect(page.locator(".saved-row")).to_have_count(0)
    page.locator('[data-action="search"]').first.click()
    page.locator("#search").fill("TP53")
    expect(page.locator("#hits a").first).to_be_visible()
    page.locator("#search").press("Enter")
    expect(page.locator(".detail h1")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    context.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(headless=True)
        try:
            for viewport in (390, 1366):
                check(chromium, sys.argv[1].rstrip("/") + "/", viewport)
        finally:
            chromium.close()
