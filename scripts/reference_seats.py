"""Seat audit for the 202603_A380_8-78-52-371 Lufthansa plan.
Pass the plan PDF, extracted A380 Atlas directory and output JSON as arguments.
Requires numpy, pypdf and pdftotext. Reads the PDF directly, then the models.
"""

import collections
import hashlib
import itertools
import json
import math
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

import numpy as np
from pypdf import PdfReader

src_pdf = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("ref/lh.pdf")
edition = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("output")


pdf = PdfReader(str(src_pdf))
ops = pdf.pages[0].get_contents().operations
stack = []
ctm = np.eye(3)
paths = []
shape = []
for args, op in ops:
    if op == b"q":
        stack.append(ctm)
    if op == b"Q":
        ctm = stack.pop()
    if op == b"cm":
        a, b, c, d, e, f = map(float, args)
        ctm = ctm @ np.array([[a, c, e], [b, d, f], [0, 0, 1.0]])
    if op in (b"m", b"l", b"c", b"v", b"y", b"re"):
        aa = list(map(float, args))
        if op == b"re":
            x, y, u, v = aa
            aa = [x, y, x + u, y + v]
        shape.append((op, np.array(aa).reshape(-1, 2)))
    if op == b"h" and shape:
        shape.append((op, np.empty((0, 2))))
    if op in (b"f*", b"f", b"B", b"B*", b"S", b"s", b"n", b"b", b"b*") and shape:
        p = np.concatenate([q for k, q in shape]) @ ctm[:2, :2].T + ctm[:2, 2]
        a, b = p.min(axis=0), p.max(axis=0)
        code = b"".join(k for k, q in shape)
        paths.append((op, code, (a + b) / 2, b - a, p))
        shape = []

src = subprocess.check_output(["pdftotext", "-bbox", str(src_pdf), "-"])
doc = ET.fromstring(src)
items = [
    (
        q.text,
        round((float(q.get("xMin")) + float(q.get("xMax"))) / 2, 1),
        round(2721.26 - (float(q.get("yMin")) + float(q.get("yMax"))) / 2, 1),
    )
    for q in doc.findall(".//{*}word")
]
# Each type has its own cushion contour and size. Positions and sizes
# below are PDF points, with the origin at the bottom left of the page.
# The Business symbols include coincident overprinting in the centre bank.
cabin = collections.defaultdict(list)
for i, (o, c, (x, y), (w, h), _) in enumerate(paths):
    if o == b"S" and c == b"mclclclclh" and 7.9 <= w <= 9.4 and 7.4 <= h < 8.76:
        if 266 < x < 465 and 630 < y < 752:
            cabin["Premium"].append((x, y))
        if 465 < x < 1015 and 628 < y < 748:
            cabin["Economy"].append((x, y))
        if 950 < x < 1035 and 1980 < y < 2077:
            cabin["Upper"].append((x, y))
    if (
        551 < x < 949
        and 1980 < y < 2076
        and o == b"S"
        and c in (b"mclclclclh", b"mcllclclclh")
        and 9.2 <= w <= 12.6
        and 7.18 <= h < 11
    ):
        if not any(math.hypot(x - a, y - b) < 0.35 for a, b in cabin["Business"]):
            cabin["Business"].append((x, y))
    if (
        360 < x < 435
        and 1980 < y < 2078
        and w > 9.6
        and w <= 11.3
        and 9.5 < h <= 10.5
        and c == b"mclclclch"
        and o == b"f*"
    ):
        cabin["First"].append((x, y))
row_anchors = {
    int(name): x
    for name, x, y in items
    if name.isdecimal() and (abs(y - 710) < 8 or abs(y - 2045) < 6) and 270 < x < 1024
}


def partition(unit):
    return {
        k: x
        for k, x in row_anchors.items()
        if (
            "Premium"
            if 50 <= k < 60
            else "Economy"
            if 60 <= k < 95
            else "Upper"
            if k >= 95
            else "First"
            if k < 10
            else "Business"
        )
        == unit
    }


def cluster(c):
    x = np.array(cabin[c])
    p = partition(c)
    arr = collections.defaultdict(list)
    for a, b in x:
        arr[min(p, key=lambda q: abs(a - p[q]))].append((float(a), float(b)))
    return arr


def glb(p):
    with open(p, "rb") as f:
        magic, v, s, l, k = struct.unpack("<4sIIII", f.read(20))
        assert magic == b"glTF" and v == 2
        return json.loads(f.read(l))


def labelanchors(kind):
    spans = {
        "First": (360, 435, 1980, 2078),
        "Business": (541, 948, 1980, 2076),
        "Upper": (950, 1035, 1980, 2077),
        "Premium": (265, 463, 630, 752),
        "Economy": (465, 1015, 628, 748),
    }
    l, r, b, t = spans[kind]
    labels = collections.defaultdict(list)
    for n, x, y in items:
        if n in list("ABCDEFGHJK") and l < x < r and b < y < t:
            labels[n].append(y)
    return sorted((float(np.median(v)), k) for k, v in labels.items())


def resolve():
    identified = {}
    for k in cabin:
        d = cluster(k)
        keys = labelanchors(k)
        for row, symbols in d.items():
            ss = sorted(symbols, key=lambda x: x[1])
            # The airline draws these three places without individual letters.
            if row == 99:
                labels = "DEG"
            else:

                def score(banks):
                    return sum((a[1] - b[0]) ** 2 for a, b in zip(ss, banks))

                assigned = min(itertools.combinations(keys, len(ss)), key=score)
                labels = "".join(v[1] for v in assigned)
            for label, pos in zip(labels, ss, strict=True):
                seat = str(row) + label
                assert seat not in identified
                identified[seat] = (
                    "Premium Economy"
                    if k == "Premium"
                    else "Economy"
                    if k == "Upper"
                    else k,
                    "Main" if k in ("Premium", "Economy") else "Upper",
                    pos,
                )
    return identified


desired = resolve()


def audit(folder):
    glbs = ["A380.glb", "A380 Atlas.glb", "Portable/Departure.glb"]
    order = {
        r: sorted(
            (s for s in desired if int(s[:-1]) == r), key=lambda q: desired[q][2][1]
        )
        for r in sorted(row_anchors)
    }
    assert len(desired) == 509 and len(order) == 63
    counts = Counter(c for c, d, p in desired.values())
    decks = Counter(d for c, d, p in desired.values())
    memo = {}
    poses = None
    for rel in glbs:
        m = glb(folder / rel)
        tagged = [n for n in m["nodes"] if "seat_id" in n.get("extras", {})]
        actual = {n["extras"]["seat_id"]: n for n in tagged}
        assert len(tagged) == len(actual) == 509 and set(actual) == set(desired), rel
        xyz = {k: v["matrix"][12:15] for k, v in actual.items()}
        for k, node in actual.items():
            c, d, pos = desired[k]
            assert c == node["extras"]["travel_class"] and k == node["name"]
            assert abs(xyz[k][2] - (5.15 if d == "Main" else 7.9)) < 0.00001
        for codes in order.values():
            assert codes == sorted(codes, key=lambda q: xyz[q][1]), codes
        if poses is None:
            poses = xyz
        else:
            assert all(
                np.allclose(poses[k], xyz[k], rtol=0, atol=0.00001) for k in poses
            )
        memo[rel] = dict(
            seat_tags=len(tagged),
            classes_checked=len(tagged),
            decks_checked=len(tagged),
            transverse_orders_checked=len(order),
        )
    rowdata = []
    for row, codes in order.items():
        c, d, _ = desired[codes[0]]
        rowdata.append(
            dict(
                row=row,
                deck=d,
                travel_class=c,
                positions=len(codes),
                inferred_letters=row == 99,
                letters=[q[-1] for q in codes],
                x_range_m=[round(f(poses[k][0] for k in codes), 4) for f in (min, max)],
            )
        )
    report = dict(
        aircraft="Airbus A380-841, Lufthansa four-class interior",
        reference="https://www.lufthansa.com/content/dam/lh/documents/discover-lufthansa/lufthansa-fleet/388/202603_A380_8-78-52-371.pdf",
        reference_sha256=hashlib.sha256(src_pdf.read_bytes()).hexdigest(),
        method="Identify vector seat outlines in the airline PDF after applying its transformation stack. Merge repeated ink at coincident Business symbols. Assign each seat to the nearest printed row. Match the row to its ordered letter anchors. Compare IDs, travel classes, deck height and transverse order with three aircraft exports.",
        qualification="The three printed seat symbols at row 99 have no letter labels. Their D, E, G names are inferred. Longitudinal stations are estimates from the model. The printed diagram is schematic.",
        seat_symbols=len(desired),
        rows=len(order),
        printed_row_numbers=sorted(order),
        assigned_from_labels=506,
        inferred_seat_ids=["99D", "99E", "99G"],
        travel_classes=dict(counts),
        decks=dict(decks),
        matched_exports=memo,
        layout=rowdata,
    )
    out = Path(sys.argv[3]) if len(sys.argv) > 3 else folder / "Checks/Seat map.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(
        len(order),
        "rows",
        len(desired),
        "seat symbols",
        dict(counts),
        dict(decks),
        "passed",
        len(memo),
        "aircraft exports",
    )


audit(edition)
