"""Extract the extra nodes for the viewer. Run with scripts/blender -t 4 -P scripts/coatings_nodes.py."""
import bpy
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
with bpy.data.libraries.load(str(root / 'output/A380 Atlas/A380.blend')) as (source, dest):
    dest.materials = source.materials

materials = {}
for material in dest.materials:
    if material is None or not material.node_tree:
        continue
    rec = {}
    for n in material.node_tree.nodes:
        if n.type == 'VALTORGB':
            rec['ramp'] = [[e.position, *e.color[:3]] for e in n.color_ramp.elements]
        if n.type == 'VECT_MATH' and n.operation == 'MULTIPLY':
            rec['mapping'] = list(n.inputs[1].default_value)
        if n.type == 'MAPPING':
            rec['mapping'] = list(n.inputs['Scale'].default_value)
        if n.type == 'BSDF_TRANSPARENT':
            rec['transmission'] = list(n.inputs[0].default_value)[:3]
        if n.type == 'BSDF_PRINCIPLED':
            rec['sheenTint'] = list(n.inputs['Sheen Tint'].default_value)[:3]
        if n.type == 'TEX_IMAGE' and n.image:
            rec.setdefault('images', []).append(n.image.name)
    if rec:
        materials[material.name] = rec

out = root / 'qa/coatings'
out.mkdir(parents=True, exist_ok=True)
(out / 'nodes.json').write_text(json.dumps(materials, ensure_ascii=False))
print(len(materials), 'node records from master')
