"""Offline screen checks and A4 print run with Playwright and Chrome."""

import re
import unicodedata
from pathlib import Path

from playwright.sync_api import sync_playwright
from pypdf import PdfReader, PdfWriter

ROOT = Path(__file__).resolve().parents[1]


def searchable_cjk(path):
    """Chrome on macOS sometimes maps Chinese text to radical codepoints.
    Only change single-codepoint destinations in bfchar. Preserve glyphs,
    drawing commands, positions and links. Check against the source text.
    """
    extras = dict(zip("⻣⻅⻚⻢⻓⻆", "骨见页马长角", strict=True))
    src = (ROOT / "kaoshi/codex-hd191.md").read_text(encoding="utf-8")

    def convert(m):
        old = chr(int(m[2], 16))
        if not 0x2E80 <= ord(old) <= 0x2FDF:
            return m[0]
        new = extras.get(old, unicodedata.normalize("NFKC", old))
        if old in src or len(new) != 1 or new not in src:
            return m[0]
        return m[1] + f"{ord(new):04X}>"

    def section(m):
        return re.sub(r"(?m)^(<[0-9a-fA-F]+>\s+<)([0-9a-fA-F]{4})>", convert, m[0])

    writer = PdfWriter(clone_from=path)
    seen = set()
    for page in writer.pages:
        for font in page["/Resources"]["/Font"].values():
            stream = font.get_object().get("/ToUnicode")
            if stream is None:
                continue
            obj = stream.get_object()
            if id(obj) in seen:
                continue
            seen.add(id(obj))
            raw = obj.get_data().decode("ascii")
            clean = re.sub(r"beginbfchar[\s\S]+?endbfchar", section, raw)
            if clean != raw:
                obj.set_data(clean.encode("ascii"))
    dest = path.with_suffix(".tmp.pdf")
    writer.write(dest)
    reader = PdfReader(dest)
    txt = "".join(pg.extract_text() for pg in reader.pages)
    assert len(reader.pages) == 12 and "戊卜，其日用，騩不〔仆〕" in txt
    assert all(x in txt for x in "䟔仆踣斦弜騩躓")
    assert not any(0x2E80 <= ord(x) <= 0x2FDF for x in txt)
    dest.replace(path)


def main():
    where = ROOT / "exports" / "hd191-2026-12-17.html"
    out = ROOT / "output" / "pdf" / "huadong-191.pdf"
    out.parent.mkdir(exist_ok=True, parents=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        p = browser.new_page(offline=True)
        errors = []
        p.on("pageerror", lambda err: errors.append(str(err)))
        p.goto(where.as_uri())
        p.evaluate("document.fonts.ready")
        assert p.locator("section").count() == 12
        assert p.locator("figure img").count() == 5
        assert p.evaluate(
            "Array.from(document.querySelectorAll('figure img')).every(x=>x.naturalWidth)"
        )
        for width in (1230, 390, 320):
            p.set_viewport_size({"width": width, "height": 835})
            p.locator("figure img").first.click()
            assert p.locator("dialog").is_visible()
            p.locator("dialog button").click()
            p.locator("aside summary").nth(5).click()
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
            p.locator("aside summary").nth(5).click()
        p.set_viewport_size({"width": 794, "height": 1123})
        p.emulate_media(media="print")
        gap = p.evaluate(
            """Array.from(document.querySelectorAll("section")).map(s=>Math.round(s.querySelector("footer").getBoundingClientRect().top-s.querySelector("article").getBoundingClientRect().bottom))"""
        )
        print("Space above footers in CSS pixels", gap, flush=True)
        p.pdf(
            path=str(out),
            prefer_css_page_size=True,
            print_background=True,
            outline=True,
            tagged=True,
        )
        browser.close()
        assert min(gap) > 7 and not errors, errors
    searchable_cjk(out)


if __name__ == "__main__":
    main()
