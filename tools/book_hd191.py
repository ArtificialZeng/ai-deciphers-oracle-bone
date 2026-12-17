"""Build the offline illustrated edition with Python-Markdown, from the repo root."""

import base64
import re
from html import escape
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "reports" / "hd191-2026-12-17"
MD = ROOT / "kaoshi" / "codex-hd191.md"


def embed(path):
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode(
        "ascii"
    )


def build():
    src = MD.read_text(encoding="utf8")
    pages = src.split("<!-- page -->")
    toc = []
    contents = []
    for j, page in enumerate(pages, 1):
        title = re.search(r"^#+ (.*)", page, re.MULTILINE)[1]
        toc.append(f'<a href="#p{j}">{escape(title)}</a>')
        body = markdown.markdown(page, extensions=["tables", "sane_lists"])
        body = re.sub(
            r'<p><img alt="([^"]+)" src="([^"]+)" /></p>',
            lambda m: (
                '<figure><img alt="'
                + m[1]
                + '" tabindex="0" src="'
                + embed(MD.parent / m[2])
                + '"></figure>'
            ),
            body,
        )
        body = re.sub(r"<p><em>(.*?)</em></p>", r'<p class="caption">\1</p>', body)
        body = re.sub(
            r'<p><a href="\.\./reports/.*?</p>',
            r'<p class="see"><a href="#evidence">查阅附表、测点及检索词</a></p><p class="printref">复算说明与数据随仓库附于 reports/hd191-2026-12-17/。</p>',
            body,
        )
        header = (
            "<header><span>花园庄东地 · 甲骨考释</span><span>HD 191　 /　"
            + str(j).zfill(2)
            + "</span></header>"
        )
        footer = (
            "<footer><span>殷墟　／　用马卜辞</span><span>2026.12.17　　 "
            + str(j)
            + " / "
            + str(len(pages))
            + "</span></footer>"
        )
        contents.append(
            f'<section id="p{j}">{header}<article>{body}</article>{footer}</section>'
        )
    tab = []
    for name, label in [
        ("focus", "原排字序"),
        ("spacing", "相邻字框距离"),
        ("book-short", "严格检索"),
        ("book-loose", "放宽检索"),
        ("book-final", "全部句末配对"),
        ("book-final-wide", "全部句末配对，放宽条件"),
        ("lexical", "常见谓语与反例"),
        ("nearest", "独写卜的几何近邻"),
        ("held", "遮住一例的检索排名"),
        ("queries", "公开检索词"),
    ]:
        rows = (DIR / (name + ".tsv")).read_text(encoding="utf8").splitlines()
        html = ""
        for i, row in enumerate(rows):
            tag = "th" if not i else "td"
            html += (
                "<tr>"
                + "".join(f"<{tag}>" + escape(s) + f"</{tag}>" for s in row.split("\t"))
                + "</tr>"
            )
        tab.append(
            "<details><summary>"
            + label
            + '</summary><div class="overflow"><table>'
            + html
            + "</table></div></details>"
        )
    dest = ROOT / "exports" / "hd191-2026-12-17.html"
    dest.parent.mkdir(exist_ok=True)
    template = Path(__file__).with_name("hd191.html").read_text(encoding="utf8")
    dest.write_text(
        template.replace("@@PAGES@@", "\n".join(contents))
        .replace("@@TOC@@", "".join(toc))
        .replace("@@TABLES@@", "".join(tab)),
        encoding="utf8",
    )
    print(dest)


if __name__ == "__main__":
    build()
