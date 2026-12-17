"""Render original excerpts and explicitly labelled measurements for HD191."""

import argparse
from pathlib import Path

from audit_cheng import Corpus
from audit_hd191 import REPORT, load_rows
from audit_huadong import BRANCH
from measure_hd191 import POINTS
from PIL import Image, ImageDraw, ImageFont

INK = "#18363a"
RED = "#a43823"
GRAY = "#617778"
PAPER = "#f8f6ee"
RULE = "#cad0c6"


def font(k):
    return ImageFont.truetype("/System/Library/Fonts/STHeiti Medium.ttc", k)


def caption(canvas, x, y, msg, k=28, fg=INK, anchor="mm"):
    ImageDraw.Draw(canvas).text((x, y), msg, fill=fg, font=font(k), anchor=anchor)


def fit(canvas, im, rect):
    x, y, w, h = rect
    r = min(w / im.width, h / im.height)
    a = im.resize((round(im.width * r), round(im.height * r)), Image.Resampling.LANCZOS)
    canvas.paste(a, (x + (w - a.width) // 2, y + (h - a.height) // 2))


def frame(c, ts, mode="Facsimile", pad=8):
    b = [t["box"] for t in ts]
    x = min(x for x, y, w, h in b)
    y = min(y for x, y, w, h in b)
    right = max(x + w for x, y, w, h in b)
    bottom = max(y + h for x, y, w, h in b)
    return c.image(ts[0]["n"], mode).crop((x - pad, y - pad, right + pad, bottom + pad))


def mark(out, im, name):
    im.save(out / (name + ".png"), optimize=True)


def targets(c, out):
    im = Image.new("RGB", (1560, 590), PAPER)
    dr = ImageDraw.Draw(im)
    for j, t in enumerate(c.by["Z"]):
        x = 260 * j + 6
        s = t["group"]
        caption(
            im,
            x + 123,
            32,
            s
            + "    "
            + ["右 · 内", "左 · 外", "右 · 外", "左 · 内", "左 · 外", "右 · 外"][j],
            30,
        )
        dr.rectangle((x, 64, x + 247, 317), fill="#212325")
        dr.rectangle((x, 321, x + 247, 577), fill="white")
        for i, kind in enumerate(["Rubbing", "Facsimile"]):
            fit(im, c.crop(t, kind, 1), (x + 4, 69 + 257 * i, 239, 243))
    mark(out, im, "six")


def site(c, out, groups):
    # Both columns have identical coordinates and scaling. Upper S1 lies off this crop.
    x, y, r, b = 785, 1270, 1785, 2470
    im = Image.new("RGB", (2020, 1270), PAPER)
    for j, mode in enumerate(["Rubbing", "Facsimile"]):
        dx = 1020 * j
        a = c.image("HD191", mode).crop((x, y, r, b)).convert("RGB")
        dr = ImageDraw.Draw(a)
        for s in range(2, 8):
            t = next(k for k in groups["HD191", "S" + str(s)] if k["name"] == "Z")
            u, v, w, h = t["box"]
            u -= x
            v -= y
            fg = "#ffb477" if not j else RED
            dr.rectangle((u - 7, v - 7, u + w + 7, v + h + 7), outline=fg, width=3)
            lx = u + w + 14 if s in [3, 4, 7] else u - 70
            ly = v + h // 2 - 22
            if s == 3:
                lx = u - 70
            if s == 4:
                lx = u + 5
                ly = v - 62
            dr.rounded_rectangle((lx, ly, lx + 55, ly + 43), radius=4, fill=fg)
            caption(
                a, lx + 28, ly + 20, "S" + str(s), 28, ("black" if not j else "white")
            )
        im.paste(a, (dx, 66))
        caption(im, dx + 502, 34, ["拓片   /   191", "摹本   /   191"][j], 36)
    mark(out, im, "layout")


def parallels(c, out, groups):
    im = Image.new("RGB", (1550, 733), PAPER)
    for row, (n, s, i, j, lab) in enumerate(
        [
            ("HD196", "S2", 0, None, "196 · S2   向右读"),
            ("HD196", "S3", 0, None, "196 · S3   向左读"),
            ("HD126", "S1", 0, None, "126 · S1   向右读"),
        ]
    ):
        ts = groups[n, s][i:j]
        y = row * 244
        caption(im, 22, y + 116, lab, 28, INK, "lm")
        for k, mode in enumerate(["Rubbing", "Facsimile"]):
            a = frame(c, ts, mode, 6)
            fit(im, a, (300 + k * 627, y + 5, 611, 220))
        if row != 2:
            ImageDraw.Draw(im).line((20, y + 236, 1530, y + 236), fill=RULE, width=2)
    mark(out, im, "control")


def parts(c, out, groups):
    labels = [
        ("191", "S1", "受"),
        ("262", "S3", "受"),
        ("179", "S2", "友"),
        ("262", "S1", "步"),
        ("262", "S2", "步"),
        ("264", "S4", "正"),
        ("191", "S2", "卜"),
        ("191", "S2", "戌"),
        ("2", "S1", "戌"),
        ("196", "S2", "戊"),
        ("168", "S1", "新"),
        ("239", "S3", "新"),
    ]
    im = Image.new("RGB", (1560, 600), PAPER)
    for j, (n, s, word) in enumerate(labels):
        t = next(t for t in groups["HD" + n, s] if t["c"] == word)
        x, y = (j % 6) * 260 + 5, (j // 6) * 300 + 5
        ImageDraw.Draw(im).rectangle((x, y, x + 249, y + 231), fill="white")
        fit(im, c.crop(t, pad=0), (x + 6, y + 6, 237, 220))
        lab = "戊？" if word == "戌" else word
        caption(im, x + 125, y + 264, lab + "   " + n + " · " + s, 27)
    mark(out, im, "parts")


def geometric(c, out, groups, ref):
    im = Image.new("RGB", (1560, 656), PAPER)
    for j, row in enumerate(load_rows(ref / "nearest.tsv")):
        s = row["sentence"]
        n = row["plate"]
        g = row["group"]
        x = j * 260 + 6
        t = next(t for t in c.by["Z"] if t["group"] == s)
        caption(im, x + 124, 28, s, 30, RED)
        a = c.crop(t).convert("RGB")
        w, h = a.size
        a = a.resize((w * 5, h * 5))
        dr = ImageDraw.Draw(a)
        pts = [
            (round((xx if BRANCH[s] == "L" else 100 - xx) * w / 20), round(yy * h / 20))
            for xx, yy in POINTS[s]
        ]
        for k in (0, 2, 3):
            dr.line([pts[1], pts[k]], fill="#e05627", width=6)
        for xx, yy in pts:
            dr.ellipse(
                (xx - 10, yy - 10, xx + 10, yy + 10),
                fill="#ec5224",
                outline="white",
                width=2,
            )
        t2 = groups[n, g][int(row["index0"])]
        assert t2["c"] == "卜"
        b = c.crop(t2)
        for i, source in enumerate([a, b]):
            y = 60 + 273 * i
            ImageDraw.Draw(im).rectangle((x, y, x + 247, y + 257), fill="white")
            fit(im, source, (x + 4, y + 7, 239, 243))
        caption(im, x + 124, 619, n[2:] + " · " + g, 29)
    mark(out, im, "geometry")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("data", type=Path)
    ap.add_argument("--out", type=Path, default=Path("kaoshi/images/hd191"))
    ap.add_argument("--tables", type=Path, default=REPORT)
    args = ap.parse_args()
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    c = Corpus(args.data)
    groups = {(n, s): ts for n, s, ts in c.groups}
    targets(c, out)
    site(c, out, groups)
    parallels(c, out, groups)
    parts(c, out, groups)
    geometric(c, out, groups, args.tables)


if __name__ == "__main__":
    main()
