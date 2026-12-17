"""Validate the saved editable meshes in a discarded session. No .blend writes."""
import bpy,numpy as np
from collections import Counter
import os,json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
summary={};issues=[]
for me in bpy.data.meshes:
    if me.users<1:continue
    status=me.validate(verbose=False,clean_customdata=False)
    if status:issues.append(me.name)
    areas=np.empty(len(me.polygons),np.float32)
    me.polygons.foreach_get('area',areas)
    assert np.isfinite(areas).all(),me.name
    n=int(np.sum(areas<1.e-13))
    if n:summary[me.name]=(n,len(areas))
print('VALIDATE',len(bpy.data.meshes),'meshes, affected',len(issues),issues[:15])
print('Submicron or degenerate patches',sum(t[0] for t in summary.values()),'on',len(summary),'meshes')
print('Most frequent',sorted(summary.items(),key=lambda x:-x[1][0])[:12])
(root/'qa'/(os.getenv('CHECK','topology')+'_topology.json')).write_text(json.dumps({'fixed':issues,'zero':summary},ensure_ascii=False,indent=2))

