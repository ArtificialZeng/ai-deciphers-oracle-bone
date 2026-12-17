"""Compare recorded branch geometry in HD191 and isolated 卜.
Four measured points per target, in percent of its ORIGINAL box, x horizontally
reflected first for S4, S5, S7. No reflection of source images on the plate.
"""

import argparse
from collections import Counter
from pathlib import Path

import numpy as np
from audit_cheng import Corpus, dump
from audit_huadong import BRANCH
from scipy.ndimage import convolve, label
from skimage.morphology import skeletonize

# top, junction, bottom, end nearest hand. The latter is uncertain.
POINTS = {
    "S2": ((90, 5), (91, 43), (95, 87), (42, 27)),
    "S3": ((77, 11), (79, 44), (82, 91), (41, 25)),
    "S4": ((73, 7), (74, 49), (73, 90), (28, 31)),
    "S5": ((78, 3), (78, 38), (80, 96), (27, 21)),
    "S6": ((96, 0), (96, 46), (100, 87), (53, 29)),
    "S7": ((82, 4), (81, 50), (79, 90), (39, 30)),
}


def get_points(c, t):
    ink = np.asarray(c.crop(t)) < 128
    cc, k = label(ink, structure=np.ones((3, 3)))
    if not k:
        return "empty", None
    area = np.bincount(cc.ravel())[1:]
    if area.max() < 0.70 * ink.sum():
        return "fragment", None
    line = skeletonize(cc == area.argmax() + 1)
    deg = convolve(line.astype(np.int16), np.ones((3, 3), int), mode="constant")
    tips = np.argwhere(line & (deg == 2))[:, ::-1]
    if len(tips) != 3:
        return "tips", None
    joints = line & (deg >= 4)
    if label(joints, structure=np.ones((3, 3)))[1] != 1:
        return "joints", None
    joint = np.argwhere(joints)[:, ::-1].mean(axis=0)
    top, end, bottom = tips[np.argsort(tips[:, 1])]
    if bottom[1] - top[1] < 10:
        return "short", None
    if abs(bottom[0] - top[0]) > 0.35 * (bottom[1] - top[1]):
        return "slanted", None
    if abs(end[0] - joint[0]) <= abs(end[1] - joint[1]):
        return "steep", None
    return "ok", np.array([top, joint, bottom, end])


def metrics(points):
    top, joint, bottom, end = points
    shaft = bottom - top
    arm = end - joint
    ll = shaft @ shaft
    return np.array(
        [
            (joint - top) @ shaft / ll,
            np.linalg.norm(arm) / np.sqrt(ll),
            np.degrees(
                np.arcsin(np.clip(-arm @ shaft / np.sqrt(ll * (arm @ arm)), -1, 1))
            ),
        ]
    )


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("data", type=Path)
    ap.add_argument("--out", type=Path, default=Path("reports/hd191-2026-12-17"))
    args = ap.parse_args()
    c = Corpus(args.data)
    ctr = Counter()
    values = []
    rows = []
    for t in c.by["卜"]:
        if not t["n"].startswith("HD"):
            continue
        status, pts = get_points(c, t)
        ctr[status] += 1
        row = [t["n"], t["group"], t["i"], status, t["Position"]]
        if pts is not None:
            m = metrics(pts)
            values.append(m)
            rows.append(row + [str(pts.round(1).tolist()), *m])
        else:
            rows.append(row + ["NA"] * 4)
    print("controls", ctr)
    measured = np.array(values)
    accepted = [r for r in rows if r[3] == "ok"]
    comparison = []
    for t in c.by["Z"]:
        s = t["group"]
        w, h = t["box"][2:]
        pts = np.array(POINTS[s]) * np.array([w, h]) / 100
        m = metrics(pts)
        tol = np.array([0.05, 0.05, 5])

        def distances(v, tol=tol):
            return np.max(np.abs(measured - v) / tol, axis=1)

        d = distances(m)
        j = d.argmin()
        # Allow hand-arm contact to move 3% of frame width/height each way.
        # Only one landmark is perturbed, not an error distribution.
        shifts = []
        for ix in (-3, 0, 3):
            for iy in (-3, 0, 3):
                trial = pts.copy()
                trial[3] += np.array([ix * w, iy * h]) / 100
                shifts.append(int((distances(metrics(trial)) <= 1).sum()))
        counts = [int((d <= v).sum()) for v in [0.5, 1, 1.5]]
        comparison.append(
            [
                s,
                *m.round(4),
                *counts,
                min(shifts),
                max(shifts),
                *accepted[j][:3],
                round(d[j], 3),
            ]
        )
        rows.append(
            [
                t["n"],
                s,
                t["i"],
                "manual_flip" if BRANCH[s] == "R" else "manual",
                t["Position"],
                str(pts.round(2).tolist()),
                *m,
            ]
        )
    dump(
        args.out / "nearest.tsv",
        [
            "sentence",
            "depth",
            "length",
            "degrees",
            "tight",
            "base",
            "wide",
            "shift_min",
            "shift_max",
            "plate",
            "group",
            "index0",
            "max_normalized_diff",
        ],
        comparison,
    )
    print(np.quantile(values, [0.0, 0.05, 0.25, 0.5, 0.75, 0.95, 1.0], axis=0).round(3))
    dump(
        args.out / "branch.tsv",
        [
            "plate",
            "sentence",
            "index0",
            "status",
            "xywh",
            "xy_top_joint_bottom_end",
            "depth",
            "relative_length",
            "rise_degrees",
        ],
        rows,
    )


if __name__ == "__main__":
    main()
