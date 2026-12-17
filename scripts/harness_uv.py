"""Read the fan-case loom UVs from the actual mesh datablocks.

The GLB exporter omits them on complex MixRGB materials. Keep the high and
low web meshes intact and join these coordinates back in harness_pack.py.
"""
from pathlib import Path
import bpy
import numpy as np
root=Path(__file__).resolve().parents[1]
folder=root/'build'/'harness'
folder.mkdir(exist_ok=True)
with bpy.data.libraries.load(str(root/'output/A380 Atlas/A380.blend')) as (src,dst):
    dst.meshes=[m for m in src.meshes if m.startswith('Trent 970 • 17')]
data={}
for mesh in dst.meshes:
    for i,material in enumerate(mesh.materials):
        if not material or material.name not in ('Trent • braid','Trent • loom'):continue
        uv=mesh.uv_layers.active
        assert uv
        loops=[j for p in mesh.polygons if p.material_index==i for j in p.loop_indices]
        sample=np.array([[*mesh.vertices[mesh.loops[j].vertex_index].co,*uv.data[j].uv]
                         for j in loops],dtype='<f4')
        print(mesh.name,material.name,len(sample),sample[:,3:].min(0),sample[:,3:].max(0))
        data[mesh.name+'|'+material.name]=sample
assert len(data)==8,len(data)
np.savez_compressed(folder/'coordinates.npz',**data)
