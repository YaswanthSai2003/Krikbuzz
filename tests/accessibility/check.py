"""Run a local axe-core build in an isolated browser against the development server."""

import argparse
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def check(base: str, axe: Path):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        page = browser.new_page(reduced_motion="reduce")
        page.add_init_script(path=axe)
        page.goto(base)
        expect(page.locator("#status")).to_have_text("Connected", timeout=12000)
        failures = []
        for width in (1360, 390):
            page.set_viewport_size({"width": width, "height": 900})
            for view in ("live", "audio", "players", "predict", "charts", "card", "rank", "chat", "ask", "dark", "account", "signup"):
                if view == "ask" and width > 820:
                    # Desktop presents Ask alongside the live feed.
                    continue
                if view in ("players", "predict"):
                    if width > 820:
                        continue
                    page.locator(f'[data-panel="{view}"]').click()
                elif view == "account":
                    page.locator("#account").click()
                    expect(page.locator("dialog")).to_be_visible()
                elif view == "audio":
                    page.locator(".soundKey").click()
                    page.get_by_role("button", name="Start broadcast").click()
                elif view == "signup":
                    page.locator("#switchAuth").click()
                    page.locator("#submitAuth").click()
                elif view == "charts":
                    if width <= 820:
                        page.locator('[data-panel="analysis"]').click()
                    else:
                        page.locator('[data-view="analysis"]').click()
                    expect(page.locator(".wheelCard")).to_be_visible()
                    expect(page.locator("#live")).to_be_hidden()
                elif view == "dark":
                    page.locator('[aria-label="Use dark mode"]').click()
                    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
                else:
                    page.locator(f'[data-view="{view}"]').click()
                results = page.evaluate("""async () => (await axe.run(document, {
                    runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}
                })).violations.map(v=>[v.id, v.nodes.map(n=>[n.target,n.failureSummary])])""")
                print(width, view, results or "passed", flush=True)
                failures.extend(results)
                if view == "audio":
                    page.get_by_role("button", name="Mute all").click()
                    page.keyboard.press("Escape")
                if view == "signup":
                    page.keyboard.press("Escape")
                    page.locator('[aria-label="Use light mode"]').click()
        browser.close()
        if failures:
            raise SystemExit("Accessibility violations detected")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    parser.add_argument("--axe", type=Path, required=True, help="Path to the axe.min.js test dependency")
    options = parser.parse_args()
    check(options.base, options.axe)
