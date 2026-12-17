"""Search all OBIMD sentence boxes by silhouette, irrespective of transcription.
python3 tools/search_hd191.py ../research
Requires audit_cheng.py and opencv-python. Nothing is fetched at runtime.
"""

import argparse
from collections import Counter
from pathlib import Path

import cv2
import numpy as np
from audit_cheng import HORSE, Corpus, dump, rawtext, valid
from PIL import Image, ImageDraw, ImageFont

hog = cv2.HOGDescriptor((48, 48), (24, 24), (12, 12), (12, 12), 9)


def mask(c, t):
    a = np.array(c.crop(t))
    if min(a.shape) == 0:
        return None
    a = cv2.resize(a, (48, 48), interpolation=cv2.INTER_AREA)
    b = (a < 164).astype(np.uint8)
    if b.sum() < 10 or b.mean() > 0.85:
        return None
    # Drop small detached edge marks. Keep detached interior components.
    _num, cc, stats, centres = cv2.connectedComponentsWithStats(b)
    x, y, w, h, size = stats.T
    near = (centres.min(axis=1) < 6) | (centres.max(axis=1) > 41)
    kept = (size > 4) & (~near | (size > 0.4 * size[1:].max()))
    kept[0] = False
    ink = kept[cc].astype(np.uint8)
    if not ink.any():
        ink = b
    x, y, w, h = cv2.boundingRect(ink)
    obj = cv2.resize(
        ink[y : y + h, x : x + w] * 255, (42, 42), interpolation=cv2.INTER_LINEAR
    )
    return np.pad(obj, 3)


def features(a):
    f = hog.compute(cv2.GaussianBlur(a, (5, 5), 1.2)).ravel()
    return f / max(np.linalg.norm(f), 1e-8)


def compare(rows, templates):
    return np.maximum(0, 1 - np.stack(rows) @ templates.T)


def makegrid(c, rows, path, offset=0, ncols=8):
    fg = Image.new(
        "RGB", (ncols * 128, ((len(rows) + ncols - 1) // ncols) * 150), "white"
    )
    dr = ImageDraw.Draw(fg)
    font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 15)
    for i, (v, k, t) in enumerate(rows):
        a = c.crop(t)
        scale = min(106 / a.width, 114 / a.height)
        a = a.resize(
            (round(a.width * scale), round(a.height * scale)), Image.Resampling.LANCZOS
        )
        x = (i % ncols) * 128
        y = (i // ncols) * 150
        fg.paste(a, (x + (128 - a.width) // 2, y + (114 - a.height) // 2))
        dr.text(
            (x + 3, y + 117),
            f"{i + offset + 1}  {t['n']}.{t['group'][1:]}",
            fill="#a03b2c" if t["Label"] == HORSE else "#183b46",
            font=font,
        )
    fg.save(path, optimize=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("data", type=Path)
    ap.add_argument("--out", type=Path, default=Path("reports/hd191-2026-12-17"))
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    c = Corpus(args.data)
    cv2.setNumThreads(1)
    zs = sorted(c.by["Z"], key=lambda t: t["group"])
    assert len(zs) == 6 and all(t["n"] == "HD191" for t in zs)
    templates = np.stack(
        [features(a[:, ::m].copy()) for t in zs for a in [mask(c, t)] for m in (1, -1)]
    )
    found = []
    batch = []
    matrices = []
    stats = Counter()
    all_rows = []

    def flush():
        for t, row in zip(batch, compare(matrices, templates)):
            k = row.argmin()
            found.append((float(row[k]), int(k), t))
            all_rows.append((row, t))
        batch.clear()
        matrices.clear()

    for n, s, ts in c.groups:
        for t in ts:
            stats["total"] += 1
            a = mask(c, t)
            if a is None:
                stats["skipped"] += 1
                continue
            if valid(t):
                stats["clean"] += 1
            batch.append(t)
            matrices.append(features(a))
            if len(batch) >= 512:
                flush()
    if batch:
        flush()
    stats["scored"] = len(found)
    found.sort(key=lambda r: (r[0], r[2]["n"], r[2]["group"], r[2]["i"]))
    heads = [
        "rank",
        "plate",
        "sentence",
        "index0",
        "box_xywh",
        "clean",
        "uid",
        "codepoint",
        "nearest",
        "flip_query",
        "cosine_distance",
    ]

    def vals(i, v, k, t):
        return [
            i,
            t["n"],
            t["group"],
            t["i"],
            t["Position"],
            int(valid(t)),
            t["Label"],
            rawtext(t),
            zs[k // 2]["group"],
            k % 2,
            f"{v:.6f}",
        ]

    dump(
        args.out / "hits.tsv",
        heads,
        (vals(i, *r) for i, r in enumerate(found[:256], 1)),
    )
    # Positive control: for each query exclude itself, compare to all other boxes.
    cross = []
    for j, t in enumerate(zs):
        others = []
        for row, u in all_rows:
            if u is t:
                continue
            k = int(row[2 * j : 2 * j + 2].argmin())
            others.append((float(row[2 * j + k]), k, u))
        others.sort(key=lambda x: x[0])
        cross.extend(
            [
                [t["group"]] + vals(i, v, 2 * j + k, u)
                for i, (v, k, u) in enumerate(others, 1)
                if i <= 5 or u["Label"] == HORSE
            ]
        )
    dump(args.out / "cross.tsv", ["query"] + heads, cross)
    held = []
    for j, t in enumerate(zs):
        cols = [i for i in range(12) if i // 2 != j]
        # Database of unlabeled distractors plus only the hidden target.
        rows = [
            (float(np.min(row[cols])), u)
            for row, u in all_rows
            if u is t or u["Label"] != HORSE
        ]
        rows.sort(key=lambda x: x[0])
        rank = next(i for i, (_, u) in enumerate(rows, 1) if u is t)
        held.append([t["group"], rank, rows[rank - 1][0], len(rows)])
    dump(args.out / "held.tsv", ["hidden", "rank", "distance", "pool_size"], held)
    print(held)
    print(
        stats, "of top5 cross", sum(i[7] == HORSE and i[1] <= 5 for i in cross), "/", 30
    )
    dump(args.out / "search-stats.tsv", ["key", "value"], sorted(stats.items()))
    makegrid(c, found[:48], args.out / "top48.png")
    for j in range(48, 256, 104):
        makegrid(c, found[j : j + 104], args.out / f"next{j + 1}.png", j)


if __name__ == "__main__":
    main()
