"""Smoke test the local HTML offline. Requires Playwright and desktop Chrome."""

from pathlib import Path

from playwright.sync_api import sync_playwright

FILE = Path(__file__).resolve().parents[1] / "exports" / "cheng-2026-12-17.html"
IMAGE_READY = (
    "Array.from(document.images).every(el => el.complete && el.naturalWidth > 0)"
)
BOX_ON_PLATE = """() => {
  const box = document.querySelector('#where span').getBoundingClientRect()
  const plate = document.querySelector('#bone').getBoundingClientRect()
  return box.x >= plate.x - 1 && box.y >= plate.y - 1 &&
    box.right <= plate.right + 1 && box.bottom <= plate.bottom + 1
}"""


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(offline=True)
        errors = []
        page.on("pageerror", lambda x: errors.append(str(x)))
        page.goto(FILE.as_uri())
        page.locator("#full summary").click()
        choices = page.locator("#tabs button")
        assert choices.count() == 15
        for width, height in [(1290, 910), (390, 880), (320, 680)]:
            page.set_viewport_size({"width": width, "height": height})
            for index in range(choices.count()):
                tab = choices.nth(index)
                tab.click()
                assert tab.get_attribute("aria-pressed") == "true"
                for mode in ("拓片", "摹本"):
                    page.locator("#mode").click()
                    assert mode in page.locator("#viewlabel").inner_text()
                    page.wait_for_function(IMAGE_READY, timeout=5000)
                    assert page.evaluate("document.body.scrollWidth <= innerWidth")
                    assert page.evaluate(BOX_ON_PLATE)
            page.keyboard.press("ArrowRight")
            assert "31995" in page.locator("#id").inner_text()
            print("Verified 15 entries in both modes at width", width)
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    main()
