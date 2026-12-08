"""Screenshots of the console for the README: `cd web && npm run build && npm run preview`, then run this."""

import sys

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:4345/"
OUT = sys.argv[2] if len(sys.argv) > 2 else "docs/screenshots"

with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    page = b.new_page(viewport={"width": 1360, "height": 1100})
    page.goto(URL)
    page.wait_for_selector("text=A ticket's path", timeout=60000)
    page.wait_for_timeout(1000)
    page.screenshot(path=f"{OUT}/top.png")
    page.locator(".tickets button").filter(has_text="not entitled").first.click()
    page.wait_for_timeout(900)
    page.evaluate("window.scrollTo(0, document.querySelector('#path').getBoundingClientRect().top + window.scrollY - 24)")
    page.wait_for_timeout(500)
    page.screenshot(path=f"{OUT}/ticket.png")
    page.evaluate("window.scrollTo(0, document.querySelector('#seats').getBoundingClientRect().top + window.scrollY - 24)")
    page.wait_for_timeout(900)
    page.screenshot(path=f"{OUT}/seats.png")
    b.close()
