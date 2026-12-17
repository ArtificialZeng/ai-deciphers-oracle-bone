"""Rebuild the 2026-12-17 OBIMD audit. Python 3.10+, Pillow, NumPy, SciPy.

python3 tools/audit_cheng.py /path/to/obimd --out reports/2026-12-17
See README in that directory for pinned inputs. No network or OCR is used.
"""

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import pairwise
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from PIL import Image
from scipy.ndimage import find_objects, label

HASHES = {
    "data.json": "b504b0d4e7a0126d494c161f5445c5ee4225659ff5e94182685fce35d261aa19",
    "Main-character.json": "17db8ffebf246571dd004c5ef7c42316e6c6dde74210fbdab466a4067c45de6e",
    "rubbing.zip": "4d07dca94e94c2d17edd7fa25be72b5673161c0c2d03dac4d2c094e5341b7747",
    "facsimile.zip": "b1544e34ee1a6a34fc0a83475a227fd2141a67293f795eaa3c52760fedb50b0e",
}
X, Y, JIN, HORSE = "3xbmgmm4j0", "reqn09rgft", "4a6130bz6w", "gjgujysmue"
NAMES = {X: "X", Y: "Y", JIN: "J", HORSE: "Z"}
EXCLUDE = {"H31994", "H31995", "H33232"}
LEVELS = [65, 96, 128, 160, 190]


def valid(t):
    return bool(t["Label"]) and t["SeatFont"] == 0 and t["Mark"] == -1


def rawtext(t):
    c = t["c"]
    return c if ord(c) < 0x40000 else f"<{ord(c):X}>"


def dump(path, fields, rows):
    with path.open("w", encoding="utf-8", newline="") as file:
        w = csv.writer(file, delimiter="\t", lineterminator="\n")
        w.writerow(fields)
        w.writerows(rows)


class Corpus:
    def __init__(self, root):
        for name, expected in HASHES.items():
            sha = hashlib.sha256()
            with (root / name).open("rb") as stream:
                for block in iter(lambda: stream.read(1 << 20), b""):
                    sha.update(block)
            if sha.hexdigest() != expected:
                raise ValueError(f"Check corpus revision for {name}")
        self.zips = {
            k: ZipFile(root / (k.lower() + ".zip")) for k in ("Rubbing", "Facsimile")
        }
        meta = json.loads((root / "Main-character.json").read_text(encoding="utf-8"))
        self.records = json.loads((root / "data.json").read_text(encoding="utf-8"))
        self.bones, self.groups, self.by = {}, [], defaultdict(list)
        for b in self.records:
            n = b["RubbingName"]
            if n in self.bones:
                raise ValueError(f"Duplicate plate {n}")
            self.bones[n] = b
            for s in b["RecordUtilSentenceGroupVoList"]:
                if not s["GroupCategory"].startswith("InscriptionSentence"):
                    continue
                group = s["GroupCategory"].replace("InscriptionSentence", "S")
                ts = sorted(
                    s["RecordUtilOracleCharVoList"], key=lambda t: t["OrderNumber"]
                )
                for i, t in enumerate(ts):
                    c = meta.get(t["Label"], {}).get("codepoint") or "□"
                    # A second pass stress-tests the counts using long transcriptions.
                    options = meta.get(t["Label"], {}).get("transcription", [])
                    long = next((v for v in options if len(v) > 1), c)
                    t.update(
                        n=n,
                        group=group,
                        i=i,
                        c=c,
                        expanded=long,
                        name=NAMES.get(t["Label"], c),
                        box=tuple(map(int, t["Position"].split(","))),
                    )
                    if valid(t):
                        self.by[t["name"]].append(t)
                self.groups.append((n, group, ts))

        self.image = lru_cache(maxsize=4)(self._load_image)

    def _load_image(self, n, mode="Facsimile"):
        with self.zips[mode].open(self.bones[n][mode]) as f:
            return Image.open(f).convert("L")

    def crop(self, t, mode="Facsimile", pad=0):
        x, y, w, h = t["box"]
        return self.image(t["n"], mode).crop(
            (x - pad, y - pad, x + w + pad, y + h + pad)
        )

    def one(self, plate, group, name):
        return next(t for t in self.by[name] if t["n"] == plate and t["group"] == group)


def cavities(gray, threshold):
    """Four-connected white components, fully enclosed, box centre in lower half."""
    a, _ = label(gray > threshold)
    h, w = gray.shape
    result = []
    for k, (y, x) in enumerate(find_objects(a), 1):
        if y.start == 0 or x.start == 0 or y.stop == h or x.stop == w:
            continue
        if y.start + y.stop >= h:
            area = int(np.count_nonzero(a[y, x] == k))
            result.append((area, x.start, y.start, x.stop, y.stop))
    return sorted(result, reverse=True)


def shape_audit(corpus, out):
    rows, summary = [], {}
    for name in ["X", "Y", "爯", "集", "木", "雉", "矢", "令", "再"]:
        vals = []
        for t in corpus.by[name]:
            gray = np.array(corpus.crop(t))
            stats = [cavities(gray, level) for level in LEVELS]
            areas = [r[0][0] if r else 0 for r in stats]
            vals.append(areas)
            rows.append(
                [
                    name,
                    t["n"],
                    t["group"],
                    t["i"],
                    t["Label"],
                    t["SubLabel"],
                    t["Position"],
                    *areas,
                    ",".join(map(str, stats[2][0][1:])) if stats[2] else "-",
                ]
            )
        hits = np.array(vals)
        summary[name] = {
            "n": len(vals),
            "plates": len({t["n"] for t in corpus.by[name]}),
            "hits": {str(a): (hits >= a).sum(axis=0).tolist() for a in (3, 5, 8)},
        }
    dump(
        out / "shape.tsv",
        [
            "group",
            "plate",
            "sentence",
            "index0",
            "uid",
            "subuid",
            "xywh",
            *[f"area{v}" for v in LEVELS],
            "box128_xyxy",
        ],
        rows,
    )
    return summary


def contexts(corpus, out):
    # Work in annotated token units. No concatenating incomplete or flagged windows.
    # A complete list of the candidate windows is saved, including other readings.
    full, rest = defaultdict(Counter), defaultdict(Counter)
    hits, targets = [], []
    for n, s, ts in corpus.groups:
        st = "".join(map(rawtext, ts))
        for i, t in enumerate(ts):
            if t["Label"] in NAMES:
                targets.append(
                    [
                        t["name"],
                        n,
                        s,
                        i,
                        t["Label"],
                        t["SubLabel"],
                        t["Position"],
                        int(valid(t)),
                        st,
                    ]
                )
            if not valid(t):
                continue

            def check(left, right, i=i, ts=ts):
                p, q = i - len(left), i + len(right) + 1
                return (
                    p >= 0
                    and q <= len(ts)
                    and all(valid(r) for r in ts[p:q])
                    and "".join(r["c"] for r in ts[p:i]) == left
                    and "".join(r["c"] for r in ts[i + 1 : q]) == right
                )

            tests = {
                "v眾": check("", "眾"),
                "其v眾": check("其", "眾"),
                "弜v眾": check("弜", "眾"),
                "龝v": check("龝", ""),
                "龝大v": check("龝大", ""),
                "龝不v": check("龝不", ""),
                "龝_v": i >= 2
                and ts[i - 2]["c"] == "龝"
                and all(valid(r) for r in ts[i - 2 : i]),
                "弜v$": i == len(ts) - 1 and check("弜", ""),
                "弜v": check("弜", ""),
                "弜v眾$": i == len(ts) - 2 and check("弜", "眾"),
            }
            for pattern, ok in tests.items():
                if ok:
                    value = NAMES.get(t["Label"], rawtext(t))
                    full[pattern][value] += 1
                    if n not in EXCLUDE:
                        rest[pattern][value] += 1
                    hits.append(
                        [pattern, n, s, i, value, t["Label"], int(n not in EXCLUDE), st]
                    )
    dump(
        out / "contexts.tsv",
        ["pattern", "plate", "sentence", "index0", "value", "uid", "retained", "raw"],
        hits,
    )
    dump(
        out / "targets.tsv",
        [
            "symbol",
            "plate",
            "sentence",
            "index0",
            "uid",
            "subuid",
            "xywh",
            "clean",
            "raw",
        ],
        targets,
    )
    v = set(rest["v眾"])
    near = set(rest["龝v"]) | set(rest["龝_v"])
    modified = set(rest["龝大v"]) | set(rest["龝不v"])
    for key in ("弜v眾$", "弜v眾", "其v眾", "v眾"):
        full.setdefault(key, Counter())
        rest.setdefault(key, Counter())
    return {
        "full": full,
        "held_out": rest,
        "before_zhong_and_after_qiu_1_or_2": sorted(v & near),
        "before_zhong_and_after_qiu_da_or_bu": sorted(v & modified),
        "negative_and_after_qiu_1_or_2": sorted(set(rest["弜v眾"]) & near),
    }


def paired_chu(corpus, out):
    """Audit the break before 不出. Record all adjacent clean pairs, even if internal."""
    rows = []
    pos, neg, short = set(), set(), set()
    for n, s, ts in corpus.groups:
        for i, (t, u) in enumerate(pairwise(ts)):
            pair = t["c"] + u["c"]
            if pair not in ("其出", "不出") or not (valid(t) and valid(u)):
                continue
            at_end = i + 2 == len(ts)
            has_fang = bool(i and valid(ts[i - 1]) and ts[i - 1]["c"] == "方")
            rows.append(
                [n, s, i, pair, int(has_fang), int(at_end), "".join(map(rawtext, ts))]
            )
            if pair == "其出" and at_end and has_fang:
                pos.add(n)
            if pair == "不出" and at_end:
                neg.add(n)
                if i == 0:
                    short.add(n)
    dump(
        out / "paired-chu.tsv",
        ["plate", "sentence", "index0", "pair", "preceded_by_fang", "at_end", "raw"],
        rows,
    )
    return {
        "fang_qi_chu_final": sorted(pos),
        "bu_chu_final": sorted(neg),
        "both_same_plate": sorted(pos & neg),
        "bare_bu_chu": sorted(short),
    }


def sensitivity(corpus):
    """Change how merged characters, 秋, gaps and flagged tokens are treated."""
    results = []
    for expand in [False, True]:
        for include_qiu in [False, True]:
            for marked in [False, True]:
                before, after, negative = Counter(), Counter(), Counter()
                for n, _, ts in corpus.groups:
                    if n in EXCLUDE:
                        continue
                    st = "".join(
                        (t["expanded"] if expand else t["c"])
                        if (valid(t) or marked)
                        else "□"
                        for t in ts
                    )
                    if include_qiu:
                        st = st.replace("秋", "龝")
                    for i, v in enumerate(st):
                        if v == "□":
                            continue
                        if st[i + 1 : i + 2] == "眾":
                            before[v] += 1
                            if i > 0 and st[i - 1] == "弜":
                                negative[v] += 1
                        if (i >= 1 and st[i - 1] == "龝") or (
                            i >= 2 and st[i - 2] == "龝" and st[i - 1] != "□"
                        ):
                            after[v] += 1
                results.append(
                    {
                        "expanded": expand,
                        "include_qiu": include_qiu,
                        "include_marked": marked,
                        "overlap": sorted(set(before) & set(after)),
                        "negative": negative,
                    }
                )
    return results


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("data", type=Path)
    ap.add_argument("--out", type=Path, default=Path("reports/2026-12-17"))
    args = ap.parse_args()
    c = Corpus(args.data)
    args.out.mkdir(parents=True, exist_ok=True)
    shape = shape_audit(c, args.out)
    ctx = contexts(c, args.out)
    checks = sensitivity(c)
    paired = paired_chu(c, args.out)
    assert paired["both_same_plate"] == ["H32030", "H33033", "H33241"]
    assert all(
        r["overlap"] == sorted(["令", "爯"]) and r["negative"] == {"爯": 1}
        for r in checks
    )
    summary = {
        "paired_chu": paired,
        "sensitivity": checks,
        "records": len(c.records),
        "sentences": len(c.groups),
        "symbols": NAMES,
        "excluded": sorted(EXCLUDE),
        "thresholds": LEVELS,
        "shape": shape,
        "contexts": ctx,
    }
    (args.out / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    # These external controls must never enter the corpus totals.
    assert not {"H31996", "HD55", "HD247"} & c.bones.keys()
    assert len(c.records) == 10077 and len(c.groups) == 17150
    assert {t["n"] for t in c.by["X"]} == EXCLUDE
    assert len(c.by["X"]) == 5 and len(c.by["J"]) == 14 and len(c.by["Z"]) == 6
    assert ctx["full"]["其v眾"] == {"喪": 5, "雉": 4, "X": 2}
    assert ctx["held_out"]["弜v眾"] == {"爯": 1}
    assert ctx["before_zhong_and_after_qiu_1_or_2"] == sorted(["令", "爯"])
    assert ctx["held_out"]["弜v眾$"] == {}
    assert shape["X"]["hits"]["8"] == [5] * 5
    for key, value in shape.items():
        print(key, value["hits"]["5"][2], "/", value["n"])
    print("Wrote audit tables to", args.out)


if __name__ == "__main__":
    main()
