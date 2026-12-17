"""Check whether standalone 卜 usually points inward in the OBIMD HD images.

Run from the repository root with the same data directory as audit_cheng.py.
The Z branch directions are manual observations. They are NOT fit by the
simple single-stroke heuristic used for 卜. All coordinates follow the scans.
"""

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np
from audit_cheng import Corpus, dump, rawtext
from scipy.ndimage import label

BRANCH = {"S2": "L", "S3": "L", "S4": "R", "S5": "R", "S6": "L", "S7": "R"}
# Order of the pairs and the numbers cut beside each divination, not modern dates.
CRACK = {"S2": 1, "S3": 1, "S4": 2, "S5": 1, "S6": 1, "S7": 1}
BOOK = {
    "S2": "191.2",
    "S3": "191.3",
    "S4": "191.5",
    "S5": "191.4",
    "S6": "191.6",
    "S7": "191.7",
}


def offset(c, t):
    x, _, w, _ = t["box"]
    return (x + w / 2) / c.image(t["n"]).width - 0.5


def arm_score(c, t):
    """The shaft carries more ink than the arm. A positive score predicts right."""
    gray = np.asarray(c.crop(t))
    mask, _ = label(gray < 128, structure=np.ones((3, 3)))
    counts = np.bincount(mask.ravel())[1:]
    if len(counts) == 0:
        return 0.0
    _, xs = np.where(mask == counts.argmax() + 1)
    return float(((xs.min() + xs.max()) / 2 - xs.mean()) / (xs.max() - xs.min() + 1))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("data", type=Path)
    ap.add_argument("--out", type=Path, default=Path("reports/2026-12-17"))
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    c = Corpus(args.data)
    candidates = []
    for t in c.by["卜"]:
        if t["n"].startswith("HD"):
            candidates.append((t, offset(c, t), arm_score(c, t)))
    dump(
        args.out / "hd-bu.tsv",
        [
            "plate",
            "sentence",
            "index0",
            "xywh",
            "offset",
            "arm_score",
            "inward",
            "selected",
        ],
        (
            [
                t["n"],
                t["group"],
                t["i"],
                t["Position"],
                f"{d:.6f}",
                f"{v:.6f}",
                int(d * v < 0),
                int(abs(d) >= 0.05 and abs(v) > 0.07),
            ]
            for t, d, v in candidates
        ),
    )
    sensitivity = []
    for distance in [0, 0.03, 0.05, 0.08]:
        for strength in [0, 0.07, 0.12]:
            kept = [
                (t, d, a)
                for t, d, a in candidates
                if abs(d) >= distance and abs(a) > strength
            ]
            sensitivity.append(
                {
                    "offset_min": distance,
                    "arm_abs_gt": strength,
                    "plates": len({t["n"] for t, _, _ in kept}),
                    "n": len(kept),
                    "inward": sum(d * a < 0 for _, d, a in kept),
                }
            )
    focus = next(
        r for r in sensitivity if r["offset_min"] == 0.05 and r["arm_abs_gt"] == 0.07
    )
    z = []
    for t in c.by["Z"]:
        s = t["group"]
        d = offset(c, t)
        side = "L" if d < 0 else "R"
        z.append(
            [
                t["n"],
                s,
                t["Position"],
                f"{d:.6f}",
                side,
                BRANCH[s],
                int(side != BRANCH[s]),
                CRACK[s],
                BOOK[s],
            ]
        )
    dump(
        args.out / "hd191.tsv",
        [
            "plate",
            "sentence",
            "xywh",
            "offset",
            "side",
            "branch_manual",
            "inward",
            "crack_manual",
            "schwartz",
        ],
        z,
    )
    preceding = Counter()
    for _, _, ts in c.groups:
        for i, t in enumerate(ts):
            if t["name"] == "J":
                preceding[rawtext(ts[i - 1]) if i else "START"] += 1
    summary = {
        "bu": sensitivity,
        "z_inward": sum(row[6] for row in z),
        "jin_preceding": preceding,
    }
    assert len(candidates) == 526 and focus["n"] == 402 and focus["inward"] == 400
    assert summary["z_inward"] == 2 and preceding == {"巳": 10, "<F5710>": 4}
    (args.out / "hd-summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(focus, summary["z_inward"], preceding)


if __name__ == "__main__":
    main()
