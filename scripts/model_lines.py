"""Vector strokes from the alpha and shading of the model's three orthographic renders."""
import json
from pathlib import Path
import cv2
import numpy as np


def projection(folder, name, *, print_scale=False):
    """Return paths in aircraft metres, with positive vertical coordinates going up."""
    folder = Path(folder)
    view = json.loads((folder / 'register.json').read_text())[name]
    ppm = view['pxm']
    cx, cy, cz = view['centre']
    left = (-cy if name == 'Front' else cx) - view['width']/2
    top = (cy if name == 'Plan' else cz) + view['height']/2
    rgba = cv2.imread(str(folder / (name + '.png')), cv2.IMREAD_UNCHANGED)
    assert rgba.shape == (view['height']*ppm, view['width']*ppm, 4)
    mask = cv2.threshold(rgba[:, :, 3], 127, 255, cv2.THRESH_BINARY)[1]
    gray = cv2.cvtColor(rgba, cv2.COLOR_BGRA2GRAY)
    del rgba
    # Keep a continuous outer silhouette even on white paint. Inside it, follow
    # material boundaries, panel joints and edges without tracing the shadow twice.
    contours, _ = cv2.findContours(mask.copy(), cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    edges = cv2.Canny(cv2.GaussianBlur(gray, (7, 7), 1.15), 29, 68, L2gradient=True)
    edges &= cv2.erode(mask, np.ones((7, 7), np.uint8))
    details, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
    paths = {}
    seen = set()

    def add(points, closed):
        if len(points) < 2:
            return
        arr = np.asarray(points, dtype=np.int32).reshape(-1, 1, 2)
        if cv2.arcLength(arr, closed) < ppm * (.135 if print_scale else .072):
            return
        simple = cv2.approxPolyDP(arr, 1.05 if print_scale else .78, closed).reshape(-1, 2)
        if len(simple) < 2:
            return
        if closed:
            simple = np.vstack((simple, simple[0]))
        paths[len(paths)] = (simple + .5) / [ppm, -ppm] + [left, top]

    for outline in contours:
        add(outline, True)
    # A one-pixel ridge has two contour traversals. Stroke each segment once.
    for detail in details:
        points = list(map(tuple, detail.reshape(-1, 2).tolist()))
        run = [points[-1]]
        for point in points:
            segment = tuple(sorted((run[-1], point)))
            if segment in seen:
                add(run, False)
                run = []
            seen.add(segment)
            run.append(point)
        add(run, False)
    return paths


def encode(paths):
    commands = ['M' + ' '.join(f'{x:.4f},{y:.4f}' for x, y in path) for path in paths.values()]
    return dict(trace=''.join(commands), paths=len(paths), samples=sum(map(len, paths.values())))
