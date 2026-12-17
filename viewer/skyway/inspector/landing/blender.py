"""Forward landing, non-destructive render override for the web edition.
Run apply() once after opening the master file, before copying or pruning objects.
Keep remap() in sync with landing/geometry.js. Metres, X aft, Z up.
"""
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
SURROUND = json.loads((HERE / 'surround.json').read_text())
CABINET = json.loads((HERE / 'cabinet.json').read_text())
NAMES = {
    'F01': 'F01 • Tread lights and riser returns',
    'F02': 'F02 • Straight stair, handrails and stringers',
    'F04': 'F04 • Hatch surrounds, step markings and trim',
    'entry': 'Flight deck approach • graded steps, entry & status panel',
    'cabinet': CABINET['name'],
}
FINISHES = {
    2: 'Brushed alloy', 19: 'Cabin • Shadow grey', 20: 'Cabin • Warm grey',
    25: 'Cabin • Oyster white', 184: 'Cabin • Polished handrail',
}
SURROUND_NAME = 'Flight deck approach • recessed portal and soffit'


def remap(kind, x, y, z):
    a = abs(y)
    if kind == 'cabinet':
        # Keep the six books, their rail and the raised crane at full depth.
        # Reduce the voids in the plinth and backing instead. The aft sign
        # and both First ottomans retain their original reference planes.
        front, trim, face, back = CABINET['x']
        rack, crest = CABINET['depth']
        if x < front:
            x += rack
        elif x < trim:
            x += rack + (crest - rack) * (x - front) / (trim - front)
        elif x < face:
            x += crest
        else:
            x += crest * (back - x) / (back - face)
        edge = max(0., a - CABINET['flat'])
        sweep = min(1., max(0., (back - x) / (back - trim - crest)))
        return x, y - (1 if y > 0 else -1) * edge * CABINET['taper'] * sweep, z
    if kind == 'entry':
        if a < .575 and z < 6.61 and x > 5.56:
            x -= .21 * (x - 5.56) / .955
        elif 5.53 < x < 5.61:
            if -1.46 < y < -.88 and 6.63 < z < 6.99:
                x, y = x + .747, y + .322
            elif .635 < y < .969 and 6.7 < z < 6.85:
                x, y = x + .754, y + .047
        return x, y, z
    if x >= 10.946:
        return x, y, z
    if kind == 'F04' and (z > 7.68 or (9.72 < x < 9.76 and z < 5.5)):
        return x, y, z
    if kind == 'F02':
        if a > .72:
            return x, y, z
        if a > .698 and z > 7.72:
            t = max(0., min(1., (x - 6.78) / 4.24))
            if z > 7.55 + 2.503 * t * t * (3 - 2 * t):
                return x, y, z
        # The lower edge runs to the original fixed bulkhead behind row 52.
        if x < 9.687 and abs(z - 5.15) < .001 and (abs(a - .655) < .0004 or abs(a - .714) < .0004):
            return 7.586 + (x - 7.026) * (2.099 / 2.659), y, z
        if 9.63 < x < 9.78 and z < 6.9 and not (x > 9.75 and z > 6.7):
            return x, y, z - (.15 if z > 6.7 else 0)
    return 10.946 + (x - 10.946) * (6 / 7), y, z


def apply():
    import bpy
    sys.path.insert(0, str(HERE.parents[3] / 'src'))
    from studio import Batch
    if SURROUND_NAME in bpy.data.objects:
        return bpy.data.objects[SURROUND_NAME]
    objects = {key: bpy.data.objects[name] for key, name in NAMES.items()}
    for key, ob in objects.items():
        for v in ob.data.vertices:
            v.co = remap(key, *v.co)
        ob.data.update()
    # Day and night use different lights but share the same cabinet mesh.
    for light in bpy.data.objects:
        if light.type == 'LIGHT' and light.name.split('.')[0] == 'F • Book rack':
            light.location.x += CABINET['depth'][0]
    lining = Batch()
    for x, y, z, w, h, d, finish, r in SURROUND:
        mat = bpy.data.materials[FINISHES[finish]]
        for sign in (-1, 1):
            lining.box((x, sign * y, z), (w, h, d), mat, r, seg=2)
    entry = objects['entry']
    new = lining.finish(SURROUND_NAME, entry.users_collection[0])
    new.matrix_world = entry.matrix_world.copy()
    for collection in entry.users_collection[1:]:
        collection.objects.link(new)
    bpy.context.view_layer.update()
    print('Forward landing applied', len(new.data.vertices), 'portal vertices', list(entry.users_collection))
    return new


if __name__ == '__main__':
    apply()
