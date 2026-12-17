"""Audit the layout, syntax and controlled comparisons in HD191.
Main arguments take the same OBIMD directory as audit_cheng.py.
No PDF text, third-party translations or network access are required for reruns.
"""

import argparse
import csv
import json
import re
from collections import defaultdict
from itertools import pairwise
from math import hypot
from pathlib import Path

from audit_cheng import HORSE, Corpus, dump, rawtext, valid
from audit_huadong import BOOK, BRANCH, CRACK

REPORT = Path("reports/hd191-2026-12-17")
FEATURES = [
    "entry",
    "pdf_page",
    "line",
    "qi_first",
    "n_visible",
    "qi_short",
    "bu_end",
    "qi_loose",
    "bu_loose",
    "qi_final",
    "qi_final_loose",
    "before_qi_final_loose",
]


def load_rows(path):
    with path.open(encoding="utf-8") as fp:
        return list(csv.DictReader(fp, delimiter="\t"))


VOCAB = "往來各至步出走歸奔死吉雨延Z"


def book_features(page, ln, x, postings=None):
    """Recreate the lossily indexed features of one numbered text-layer line.
    Input uses the publisher PDF as indexed by the web reader. A local PDF
    parser may wrap, merge or omit lines differently. See report README.
    """
    match = re.match(r"^(\d+(?:\+\d+)*)\.(\d+)(.*)", x)
    if not match or re.match(r"^\s*[A-Za-z.,)\-]", match[3]):
        return None
    z = re.sub(r"[一二三四五六七八九十\[\] \d\.,。]+$", "", match[3])
    han = "\u3400-\u9fff\uf900-\ufaff\U00020000-\U000323af"
    z = re.sub(r"([" + han + r"])\(([" + han + r"])\)", r"\1", z)
    z = re.sub(r"[()\[\]\s\d\.,。]", "", z).replace("躓", "Z")
    if postings is not None:
        for m in re.finditer("(?=([其不弜])([" + VOCAB + "]))", z):
            postings.append([match[1] + "." + match[2], page, m[1], m[2]])
    b = re.split("子占曰|子曰", z)[0]
    b = re.sub(r"^(?:[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]?卜)?貞?", "", b)
    b = re.sub("不?用$", "", b)

    def pull(s, pat):
        m = re.search(pat, s)
        return m[1] if m else "-"

    return [
        match[1] + "." + match[2],
        page,
        ln,
        int(match[3].lstrip().startswith("其")),
        len(z),
        pull(z, "^其(.)$"),
        pull(z, "不(.)$"),
        pull(b, "^其(.)$"),
        pull(b, "不(.)$"),
        pull(z, "其(.)$"),
        pull(b, "其(.)$"),
        pull(b, "(.)其.$"),
    ]


def match_book(out):
    rows = load_rows(out / "book-index.tsv")
    assert len({r["entry"] for r in rows}) == len(rows) == 2432
    stats = {}
    for leading, trailing, label in [
        ("qi_short", "bu_end", "short"),
        ("qi_loose", "bu_loose", "loose"),
        ("qi_final", "bu_end", "final"),
        ("qi_final_loose", "bu_loose", "final-wide"),
    ]:

        def plate(r):
            return r["entry"].split(".")[0].split("+")[0]

        selected = []
        hits = set()
        for r in rows:
            if r[leading] == "-":
                continue
            pairs = [
                p["entry"]
                for p in rows
                if p["entry"] != r["entry"]
                and plate(p) == plate(r)
                and p[trailing] == r[leading]
            ]
            if pairs:
                hits.add(plate(r))
            selected.append(
                [r["entry"], r["pdf_page"], r[leading], ",".join(pairs) or "-"]
            )
        dump(
            out / f"book-{label}.tsv",
            ["entry", "pdf_page", "predicate", "paired_entry"],
            selected,
        )
        stats[label] = {"candidates": len(selected), "plates": sorted(hits, key=int)}
    stats["initial_qi"] = sum(int(r["qi_first"]) for r in rows)
    assert stats["short"] == {"candidates": 9, "plates": ["191", "275", "431"]}
    assert stats["loose"] == {
        "candidates": 17,
        "plates": ["10", "157", "191", "241", "275", "321", "431"],
    }
    assert stats["initial_qi"] == 41
    assert stats["final"]["plates"] == ["36", "191", "275", "321", "351", "431"]
    assert stats["final-wide"]["plates"] == [
        "10",
        "36",
        "103",
        "157",
        "191",
        "241",
        "275",
        "321",
        "351",
        "400",
        "431",
    ]
    positions = load_rows(out / "postings.tsv")
    overview = []
    for v in VOCAB:
        marked = {
            k: {r["entry"] for r in positions if r["next"] == v and r["lead"] == k}
            for k in "其不弜"
        }
        plates = {
            i.split(".")[0]
            for i in marked["其"]
            for j in marked["不"]
            if i != j and i.split(".")[0] == j.split(".")[0]
        }
        overview.append(
            [
                v,
                *[len(marked[k]) for k in "其不弜"],
                ",".join(sorted(plates, key=lambda s: int(s.split("+")[0]))) or "-",
            ]
        )
    dump(
        out / "lexical.tsv",
        ["next", "qi", "bu", "wu", "plates_qi_bu_different_entries"],
        overview,
    )
    return stats


def text(ts):
    return "".join("Z" if t["Label"] == HORSE else rawtext(t) for t in ts)


def gap(t, u):
    x, y, w, h = t["box"]
    a, b, c, d = u["box"]
    return (
        a + c / 2 - x - w / 2,
        b + d / 2 - y - h / 2,
        hypot(max(0, a - x - w, x - a - c), max(0, b - y - h, y - b - d)),
    )


def corpus_tables(c, out):
    hd = [(n, s, ts) for n, s, ts in c.groups if n.startswith("HD")]
    focus = []
    word_pairs = defaultdict(list)
    daily = []
    ma = []
    spacing = []
    tests = []
    for n, s, ts in hd:
        raw = text(ts)
        if n == "HD191":
            focus.append(
                [s, BOOK.get(s, "191.1"), raw, CRACK.get(s, 1), BRANCH.get(s, "-")]
            )
            for t, u in pairwise(ts):
                dx, dy, dist = gap(t, u)
                spacing.append(
                    [s, t["i"], text([t]), text([u]), dx, dy, round(dist, 2)]
                )
        if any(t["c"] in "馬騩" for t in ts):
            ma.append([n, s, raw])
        if any(a["c"] == "日" and b["c"] == "用" for a, b in pairwise(ts)):
            daily.append([n, s, raw])
        # Scan original order. No joining across uncertain or missing symbols.
        marker = False
        for i, t in enumerate(ts):
            if (
                i >= 2
                and t["c"] == "不"
                and i + 1 < len(ts)
                and ts[i + 1]["c"] not in "其用"
                and any(u["c"] in "其弜" for u in ts[: i - 1])
            ):
                marker = True
            if (
                i + 1 < len(ts)
                and t["c"] in "其不弜弗勿"
                and ts[i + 1]["c"] != "□"
                and valid(t)
                and valid(ts[i + 1])
            ):
                word_pairs[n, text(ts[i + 1 : i + 2])].append((t["c"], s, i, raw))
        if marker:
            tests.append([n, s, raw])
    dump(
        out / "focus.tsv", ["group", "schwartz", "raw", "sequence_manual", "arm"], focus
    )
    dump(
        out / "spacing.tsv",
        ["group", "index0", "from", "to", "dx", "dy", "box_gap_px"],
        spacing,
    )
    pairs = []
    for (n, wd), matches in word_pairs.items():
        for a, b in [("其", "弜"), ("其", "不"), ("其", "弗"), ("其", "勿")]:
            left = [r for r in matches if r[0] == a]
            right = [r for r in matches if r[0] == b]
            for _, s, i, st in left:
                for _, t, j, tt in right:
                    if t != s:
                        pairs.append([n, a + b, wd, s, i, st, t, j, tt])
    dump(
        out / "matches.tsv",
        ["plate", "contrast", "next", "s1", "i1", "text1", "s2", "i2", "text2"],
        pairs,
    )
    for path, arr in [("day-use", daily), ("horse", ma), ("conditional", tests)]:
        dump(out / (path + ".tsv"), ["plate", "group", "raw"], arr)
    stats = {
        "plates": len({n for n, s, ts in hd}),
        "sentences": len(hd),
        "ma_or_gui": len(ma),
        "day_use": len(daily),
        "conditional": len(tests),
        "occ": len(c.by["Z"]),
        "contrast": {},
    }
    for marker in ["其弜", "其不", "其弗", "其勿"]:
        stats["contrast"][marker] = sorted(
            {n + " " + w for n, m, w, *etc in pairs if m == marker and n != "HD191"}
        )
    assert {t["n"] for t in c.by["Z"]} == {"HD191"} and stats["occ"] == 6
    assert stats["plates"] == 164 and stats["sentences"] == 968
    return stats


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("data", type=Path)
    ap.add_argument("--out", type=Path, default=REPORT)
    ap.add_argument(
        "--lines",
        type=Path,
        help="Optional local TSV with line, pdf_page and text from the PDF reader",
    )
    args = ap.parse_args()
    out = args.out
    if args.lines:
        postings = []
        fresh = [
            r
            for a in load_rows(args.lines)
            if (
                r := book_features(
                    int(a["pdf_page"]), int(a["line"]), a["text"], postings
                )
            )
        ]
        for path, items in [("book-index.tsv", fresh), ("postings.tsv", postings)]:
            assert [list(map(str, row)) for row in items] == [
                list(r.values()) for r in load_rows(out / path)
            ]
    stats = {"book": match_book(out), "OBIMD": corpus_tables(Corpus(args.data), out)}
    j = json.dumps(stats, indent=2, ensure_ascii=False)
    (out / "counts.json").write_text(j + "\n", encoding="utf-8")
    print(j)


if __name__ == "__main__":
    main()
