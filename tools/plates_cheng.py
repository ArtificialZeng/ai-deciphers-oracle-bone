"""Render source-aligned research plates, and optionally an offline HTML viewer."""

import argparse
import base64
import io
import json
import os
from pathlib import Path

import numpy as np
from audit_cheng import Corpus, cavities
from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parents[1]
INK = "#172d30"
NOTE = "#42575c"
RUST = "#a1391f"
PAPER = "#f7f4ec"
RULE = "#c8cdc6"
WHITE = "#ffffff"
MODES = ["Rubbing", "Facsimile"]


def font(size, heavy=False):
    override = os.getenv("CJK_FONT")
    return ImageFont.truetype(
        override
        or "/System/Library/Fonts/STHeiti " + ("Medium" if heavy else "Light") + ".ttc",
        size,
    )


def text(d, x, y, value, size=25, fill=INK, heavy=False, anchor="lm"):
    d.text((x, y), value, font=font(size, heavy), fill=fill, anchor=anchor)


def frame(im, x, y, w, h, src, background="white"):
    d = ImageDraw.Draw(im)
    d.rectangle((x, y, x + w - 1, y + h - 1), fill=background)
    scale = min(w / src.width, h / src.height)
    a, b = round(scale * src.width), round(scale * src.height)
    l, r = x + (w - a) // 2, y + (h - b) // 2
    im.paste(src.resize((a, b), Image.Resampling.LANCZOS), (l, r))
    return l, r, a / src.width, b / src.height


def title(w, h, label, heading):
    p = Image.new("RGB", (w, h), PAPER)
    d = ImageDraw.Draw(p)
    text(d, 46, 42, label, 23, RUST, True)
    text(d, 46, 102, heading, 42, INK, True)
    d.line((46, 150, w - 46, 150), fill=RULE, width=2)
    return p, d


def footer(p, d, note):
    d.line((46, p.height - 79, p.width - 46, p.height - 79), fill=RULE, width=2)
    text(d, 46, p.height - 40, note, 21, NOTE)
    text(
        d,
        p.width - 46,
        p.height - 40,
        "KLOBIP / OBIMD   ·   CC BY 4.0",
        19,
        NOTE,
        anchor="rm",
    )


def main_figure(c, target):
    p, d = title(
        1460,
        1045,
        "01    /    历组卜辞     ·     《合集》31994、31995、33232",
        "“其 X 眾”的 X，为什么试读为“爯”？",
    )
    target5 = [c.by["X"][i] for i in (1, 3, 0, 2, 4)]
    labels = ["31994  正问", "31995  正问", "31994  弜 X", "31995  弜 X", "33232  龝 X"]
    for i, t in enumerate(target5):
        x = 46 + i * 275
        text(d, x + 133, 192, labels[i], 26, INK, True, "mm")
        frame(p, x, 224, 265, 218, c.crop(t, "Rubbing", 6), "#242828")
        draw_at = frame(p, x, 448, 265, 202, c.crop(t, "Facsimile", 4))
        l, r, sx, sy = draw_at
        _, a, b, e, f = cavities(np.array(c.crop(t)), 128)[0]
        cx, cy = l + (4 + (a + e) / 2) * sx, r + (4 + (b + f) / 2) * sy
        d.ellipse((cx - 20, cy - 20, cx + 20, cy + 20), outline=RUST, width=3)
    text(
        d,
        46,
        687,
        "红圈标出摹本中封闭的小三角。31995 的否定辞贴近断边，左侧是否原有另一只鸟无法确定。",
        24,
        NOTE,
    )
    d.line((46, 728, 1414, 728), fill=RULE, width=2)
    rows = [
        ("H32030", "S5", "爯", "爯", "弜爯眾不出"),
        ("H13538", "S3", "爯", "爯", "龝大爯"),
        ("H33226", "S1", "Y", "隹下冉形", "告龝 Y"),
        ("H18333", "S1", "集", "集", "平台对照"),
        ("H32216", "S3", "木", "木", "平台对照"),
    ]
    for i, (n, s, v, a, b) in enumerate(rows):
        x = 46 + i * 275
        frame(p, x, 759, 110, 157, c.crop(c.one(n, s, v), "Facsimile", 3))
        text(d, x + 125, 786, n[1:], 24, NOTE)
        text(d, x + 125, 838, a, 26, RUST if i < 3 else INK, True)
        text(d, x + 125, 891, b, 22, INK)
    footer(p, d, "上排为拓片，下排及对照为摹本。各字独立等比放大，片号均为《合集》号。")
    p.save(target)


def grid(c, groups, columns, ident, caption, foot, target):
    h = 370
    p, d = title(1460, 175 + len(groups) * h + 88, ident, caption)
    w = 1368 // columns
    for row, entries in enumerate(groups):
        y = 175 + h * row
        for i, (t, tag) in enumerate(entries):
            x = 46 + w * i
            text(d, x + w // 2, y + 18, tag, 23, INK, True, "mm")
            frame(p, x, y + 46, w - 9, 152, c.crop(t, "Rubbing", 4), "#242828")
            frame(p, x, y + 204, w - 9, 144, c.crop(t, "Facsimile", 4))
    footer(p, d, foot)
    p.save(target)


def secondary(c, out):
    def entries(name):
        return [(t, t["n"].replace("HD", "") + " · " + t["group"]) for t in c.by[name]]

    j = entries("J")
    grid(
        c,
        [j[:7], j[7:]],
        7,
        "02    /    花园庄东地     ·     人名对照",
        "“子金”末字的十四个位置",
        "花东号 · OBIMD 辞号。各列上为拓片，下为摹本。释“金”从黄天树等。",
        out / "codex-jin.png",
    )
    checks = [
        ("HD191", "S2", "卜"),
        ("HD191", "S2", "戌"),
        ("HD2", "S1", "戌"),
        ("HD196", "S2", "戊"),
        ("HD262", "S1", "步"),
        ("HD168", "S1", "新"),
    ]
    tags = [
        "191  卜",
        "191  戊？",
        "2  戊子之戊",
        "196  戊申之戊",
        "262  步",
        "168  新",
    ]
    grid(
        c,
        [entries("Z"), [(c.one(*item), tag) for item, tag in zip(checks, tags)]],
        6,
        "03    /    花园庄东地     ·     用马卜辞",
        "“騩不 Z”与“騩其 Z”中的六个字形",
        "首行为花东191各辞，次行为对照。每列上为拓片，下为摹本，方向未翻转。",
        out / "codex-hd191.png",
    )


def encode(pic):
    stream = io.BytesIO()
    pic.save(stream, format="PNG")
    return "data:image/png;base64," + base64.b64encode(stream.getvalue()).decode()


PAIR_ROWS = [
    ("H32030", ("S4", "S5"), "辛亥卜　北方其出", "弜爯眾　不出"),
    ("H33033", ("S3", "S4"), "癸卯卜　刀方其出", "不出"),
    ("H33241", ("S3", "S4"), "庚辰卜　方不出", "方其出"),
]


def region(c, n, groups, pad=15):
    bb = [
        t["box"]
        for nn, ss, items in c.groups
        if n == nn and ss in groups
        for t in items
    ]
    return (
        max(0, min(a for a, b, u, v in bb) - pad),
        max(0, min(b for a, b, u, v in bb) - pad),
        min(c.image(n).width, max(a + u for a, b, u, v in bb) + pad),
        min(c.image(n).height, max(b + v for a, b, u, v in bb) + pad),
    )


def break_figure(c, target):
    p, d = title(
        1460,
        990,
        "04    /    三版对读     ·     不出",
        "“不出”的主语能从另一辞承接吗？",
    )
    for i, (n, groups, line1, line2) in enumerate(PAIR_ROWS):
        x = 46 + i * 460
        text(
            d,
            x + 219,
            193,
            "《合集》" + n[1:] + "    " + groups[0] + " / " + groups[1],
            25,
            INK,
            True,
            "mm",
        )
        for j, mode in enumerate(MODES):
            rect = region(c, n, groups)
            frame(
                p,
                x + j * 221,
                233,
                220,
                453,
                c.image(n, mode).crop(rect),
                "#272a29" if j == 0 else WHITE,
            )
        for j, line in enumerate([line1, line2]):
            text(
                d,
                x + 219,
                736 + j * 45,
                line,
                29,
                RUST if "不出" in line else INK,
                True,
                "mm",
            )
    text(
        d,
        46,
        860,
        "33033 的“不出”独立成辞。33241 两辞都写“方”。据此，32030 的“不出”也可能承接“北方其出”。",
        24,
        NOTE,
    )
    footer(
        p,
        d,
        "左拓片，右摹本。文字依数据库辞号排列，图像保留原方位。空格表示拟断，原刻没有逗号。",
    )
    p.save(target)


def viewer(c, path):
    gallery = []

    def add(n, s, name, tag, line, comment, pair=None):
        t = c.one(n, s, name)
        x, y, w, h = t["box"]
        rect = region(c, n, pair or (s,))
        if pair:
            s = "/".join(pair)
        boxes = []
        for mode in MODES:
            page = c.image(n, mode)
            thumb = page.copy()
            thumb.thumbnail((755, 920))
            boxes.append(
                [encode(c.crop(t, mode, 10)), encode(thumb), encode(page.crop(rect))]
            )
        gallery.append(
            {
                "plate": n,
                "group": s,
                "tag": tag,
                "line": line,
                "comment": comment,
                "files": boxes,
                "xy": [
                    x / page.width,
                    y / page.height,
                    w / page.width,
                    h / page.height,
                ],
            }
        )

    add(
        "H31995",
        "S2",
        "X",
        "双鸟",
        "己丑卜　其 X 眾　告于父丁一牛",
        "从“其”下方的双鸟字起看，左上一列是“眾”。这两个字相接，是试读“爯眾”的出发点。",
    )
    add(
        "H31994",
        "S3",
        "X",
        "双鸟",
        "己丑卜　其 X 眾　告 □ 父丁",
        "与 31995 干支相同，辞文相近。两片可能属于同一次占问。",
    )
    add(
        "H31994",
        "S2",
        "X",
        "双鸟",
        "弜 X",
        "本辞到 X 为止。“眾”可由对应长辞推想，未刻在这个位置。",
    )
    add(
        "H31995",
        "S1",
        "X",
        "断边",
        "弜 X",
        "一只鸟仍可辨认。左边恰逢断口，无法据此判定原有几只鸟。",
    )
    add(
        "H33232",
        "S2",
        "X",
        "单鸟",
        "□ 酉卜　于 □ 告龝 X",
        "完整单鸟的下部与双鸟形相近。李延彦把这条辞放在蝗灾告祭一组。",
    )
    add(
        "H33226",
        "S1",
        "Y",
        "异码",
        "壬戌貞　其告龝 Y 于高 □",
        "Y 在数据库中另有编号。李延彦例 22 据缀合本与例 23 同样隶作隹下冉。图中只展示缀合前的单片。",
    )
    add(
        "H32030",
        "S5",
        "爯",
        "爯",
        "弜 爯 眾 不 出",
        "这是将三片目标排除后，唯一能填“弜 v 眾”的实例。商艳涛断为“弗爯眾，不出”。若改断为“弜爯，眾不出”，眾就可能是后句主语。",
    )
    add(
        "H13538",
        "S3",
        "爯",
        "爯",
        "乙酉卜　賓貞　龝 大 爯 □",
        "“龝”与“爯”之间有“大”。这里提供虫害语境的对照。",
    )
    add(
        "H19537",
        "S1",
        "爯",
        "爯",
        "□ 龝 不 爯 庭",
        "“龝”与“爯”之间有“不”。末尾“庭”从平台标记，不参与推断。",
    )
    add(
        "H18333",
        "S1",
        "集",
        "集",
        "辛未 □ □ 集 □",
        "平台标为“集”的实例之一。注意下方枝杈的交点。残辞不能确定词义。",
    )
    add(
        "H15664",
        "S2",
        "集",
        "集",
        "甲辰卜　賓貞　集 其 疒 探",
        "平台另一例“集”。此处按平台标记展示，只作字形对照。",
    )
    add(
        "H32216",
        "S3",
        "木",
        "木",
        "木",
        "平台标作“木”的一例。看树干和分叉之间是否围出空白。",
    )
    for row, desc in zip(
        PAIR_ROWS,
        [
            "左图聚焦“不”。展开整辞，同时看上下两组。上组末列把“不、出”上下排在一起，下组末列是“其、出”。这个排法与 33033 并不完全相同。",
            "上组单刻“不出”，下组“刀方其出”。承接“刀方”即可解释“不出”，无需另刻主语。",
            "两辞都写出“方”，可对比“其出”和“不出”。黄天树把这组对贞列为例 76。",
        ],
    ):
        n, groups, line1, line2 = row
        add(
            n,
            "S3" if n == "H33241" else groups[1],
            "不",
            "断句",
            line1 + "　／　" + line2,
            desc,
            groups,
        )
    html = (BASE / "tools" / "cheng.html").read_text(encoding="utf-8")
    path.write_text(
        html.replace("/*DATA*/", json.dumps(gallery, ensure_ascii=False)),
        encoding="utf-8",
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("data", type=Path)
    parser.add_argument("--viewer", action="store_true")
    args = parser.parse_args()
    c = Corpus(args.data)
    out = BASE / "kaoshi" / "images"
    main_figure(c, out / "codex-cheng.png")
    secondary(c, out)
    break_figure(c, out / "codex-chu.png")
    if args.viewer:
        viewer(c, BASE / "exports" / "cheng-2026-12-17.html")


if __name__ == "__main__":
    main()
