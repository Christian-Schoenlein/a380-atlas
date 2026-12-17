"""Reference the existing viewer meshes from the cutaway and the fitted aircraft.
Only newly severed nacelle surfaces and their edge lines require new geometry.
"""
from pathlib import Path
import math,sys,os,json
import bpy
import numpy as np
from mathutils import Matrix
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'scripts'),str(root/'src')]
os.chdir(root)
from portable import Asset,pose
from section_check import ship
sc={int(s.name[:2]):s for s in bpy.data.scenes}
assert 41 in sc and 42 in sc
cat=json.loads(Path('build/catalogue.json').read_text())
rotor=json.loads(Path('build/rotor.json').read_text())
components={o['name']:o['mesh'] for o in rotor['items']}
assert len(components)==rotor['meshes']
eye=Matrix.Identity(4)
unit=np.identity(4).ravel()
lookup={}
for i,o in enumerate(cat['items']):lookup.setdefault(o['name'],[]).append(i)
items=[];scenes={};links={}
g=Asset('build/anatomy.glb','A380 • Section pieces')

def item(o):
    matrix=pose(o.matrix_world)
    path=['Aircraft anatomy',o.users_collection[0].name]
    key=(o.data,o.name,tuple(matrix or []))
    if key in links:return links[key]
    rec=None
    for i in lookup.get(o.name,[]):
        old=cat['items'][i].get('matrix',unit)
        if np.allclose(old,matrix or unit,rtol=0.,atol=.00002):
            rec=dict(base=i)
            break
    if not rec:
        rec=dict(name=o.name,path=path)
        if matrix:rec['matrix']=matrix
        if 'Engine' in o:
            rec['path']=['Engines',f"E{o['Engine']}  Trent 970",o['Assembly']]
            rec['study']=components[o['Piece']]
            rec['props']=dict(shaft=o['Spool'],layer=o['Layer'],half=o['Half'],installation=int(o['Engine']))
            if o.get('Count per ring'):rec['props']['count']=o['Count per ring']
        else:
            if 'Refit' in o:rec['path']=['Engines','Fitted • '+o.name[:2],'Nozzle, bypass and beam']
            else:assert o.data not in {a.data for a in sc[1].objects if a.type=='MESH'} or o.name in lookup,o.name
            if o.data not in g.meshes:g.insert(o,o.name,None,0)
            rec['mesh']=g.meshes[o.data]
    idx=len(items);items.append(rec);links[key]=idx
    return idx

axes={}
for k in (41,42):
    s=sc[k]
    bpy.context.window.scene=s
    s.frame_set(1)
    bpy.context.view_layer.update()
    obs=ship(s)
    ids=[item(o) for o in obs]
    assert len(ids)==len(set(ids))
    placed=sum(len(o.data.loop_triangles) for o in obs)
    if k==42:
        axes={o['Installation']:pose(o.matrix_world) for o in s.objects if o.get('Installation')}
        assert len(axes)==4
    cameras=[]
    for j,m in enumerate(sorted(s.timeline_markers,key=lambda m:m.frame),1):
        s.frame_set(m.frame)
        assert s.camera==m.camera and s.camera.name.endswith(m.name)
        o=s.camera;d=o.data
        cameras.append(dict(name=m.name,frame=j,native=m.frame,world=pose(o.matrix_world),
            focus=list(o['focus']),ortho=d.ortho_scale if d.type=='ORTHO' else 0.,lens=d.lens,
            sx=d.shift_x,sy=d.shift_y,ev=o['exposure']))
    s.frame_set(1)
    scenes[str(k)]=dict(title=s.name[5:],items=ids,cameras=cameras,placed=placed)
    print(k,s.name,len(ids),placed,'triangles',len(cameras),'lenses',flush=True)
g.write()
meta=dict(items=items,scenes=scenes,axes=axes,meshes=len(g.meshes),triangles=g.tris)
Path('build/anatomy.json').write_text(json.dumps(meta,ensure_ascii=False,separators=(',',':'),allow_nan=False))
print(len(items),'records,',sum('base' in o for o in items),'existing objects,',sum('study' in o for o in items),'installed engine parts')
