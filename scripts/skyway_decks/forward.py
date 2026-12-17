"""Reapply the forward landing to the smaller meshes used in flight.

The compact source combines many objects into each mesh. Its simplifier
keeps original vertices, so we can identify the stair parts from the GLB
without moving the adjoining walls or floors.
"""
from functools import lru_cache
from pathlib import Path
import sys

import numpy as np
from scipy.spatial import cKDTree
from miniature import files, objects, tint, unit

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'viewer/skyway/inspector/landing'))
from blender import CABINET, FINISHES, NAMES, SURROUND, remap


@lru_cache(maxsize=2)
def source(group):
    points, moves, scales = [], [], []
    kinds = {name: key for key, name in NAMES.items()}
    for key, name, _, lib, mesh, matrix in objects('42'):
        if key != group or name not in kinds:
            continue
        assert np.allclose(matrix, np.eye(4))
        kind = kinds[name]
        glb = files[lib]
        for primitive in glb.meshes[mesh]['primitives']:
            v = glb.get(primitive['attributes']['POSITION'])
            p = np.array([remap(kind, *xyz) for xyz in v], dtype='f')
            points.append(v)
            moves.append(p - v)
            # The normal follows the inverse transpose of the local
            # deformation. The cabinet narrows on both outer cheeks.
            if kind == 'cabinet':
                x, y = v[:, 0], v[:, 1]
                front, trim, face, back = CABINET['x']
                rack, crest = CABINET['depth']
                d = back - trim - crest
                size = np.select([x < front, x < trim, x < face],
                                 [1, 1 + (crest - rack)/(trim - front), 1],
                                 default=1 - crest/(back - face))
                edge = np.sign(y) * np.maximum(0, np.abs(y) - CABINET['flat'])
                t = np.clip((back - p[:, 0])/d, 0, 1)
                width = np.where(edge != 0, 1 - CABINET['taper']*t, 1)
                slope = np.where((t > 0) & (t < 1), edge*CABINET['taper']/d, 0)
                scales.append(np.column_stack((size, width, slope)))
                continue
            scale = 1 - .21/.955 if kind == 'entry' else 6/7
            changed = np.abs(p[:, 0]-v[:, 0]) > 1e-6
            if kind == 'entry':
                changed &= v[:, 2] < 6.61
            scales.append(np.column_stack((np.where(changed, scale, 1), np.ones(len(v)), np.zeros(len(v)))))
    return cKDTree(np.concatenate(points)), np.concatenate(moves), np.concatenate(scales)


def refit(key, data):
    raw, _, p, box, *_ = data
    tree, offsets, scales = source(key)
    tolerance = .501*np.linalg.norm(box[3:]) + .00004
    d, nearest = tree.query(p, distance_upper_bound=tolerance)
    ids = np.flatnonzero(np.isfinite(d))
    if not len(ids):
        return
    src = nearest[ids]
    moved = np.count_nonzero(np.linalg.norm(offsets[src], axis=1))
    if not moved:
        return
    p[ids] += offsets[src]
    changed = (scales[src] != [1, 1, 0]).any(axis=1)
    ids, src = ids[changed], src[changed]
    normals = raw.view('i1')[:, 8:11]
    n = normals[ids].astype('f')
    size, width, slope = scales[src].T
    n[:, 1] /= width
    n[:, 0] = n[:, 0]/size - slope*n[:, 1]
    normals[ids] = np.rint(unit(n)*127).astype('i1')
    print('Landing', key, moved, 'vertices adjusted')
    return moved


def surround(rgb, pbr):
    # Use the same finishes as the full aircraft. Reuse existing swatches
    # to leave every other material and texture coordinate untouched.
    palette = np.concatenate((np.asarray(rgb)[8:128:16,8::16], pbr[8:128:16,8::16,1:]), axis=2)
    uv = {}
    for finish, name in FINISHES.items():
        mat = files[0].materials[finish]
        assert mat['name'] == name
        row, col = np.argwhere((palette == tint(mat)).all(axis=2))[0]
        uv[finish] = [(col*16+8)/2048, 1-(row*16+8)/2048]
    corners = np.array([[x,y,z] for z in (-1,1) for y in (-1,1) for x in (-1,1)])
    faces = corners[[[0,2,3,1],[4,5,7,6],[0,1,5,4],[2,6,7,3],[0,4,6,2],[1,3,7,5]]]
    normals = np.repeat(faces.mean(axis=1), 4, axis=0)
    indices = (np.arange(6)[:,None]*4 + [0,1,2,2,3,0]).reshape(-1,3)
    parts = []
    for x,y,z,w,h,d,finish,_ in SURROUND:
        for sign in (-1,1):
            p = faces.reshape(-1,3)*[w/2,h/2,d/2] + [x,sign*y,z]
            parts.append((p, normals, np.tile(uv[finish], (24,1)), indices, np.zeros(24, dtype=bool)))
    return parts
