"""Reopen the packed model and visit every saved camera. Does not write to the model."""
import bpy,sys,json,os,numpy as np
from pathlib import Path
src=Path(__file__).resolve().parent
scenes=sorted(bpy.data.scenes,key=lambda x:x.name)
manifest=Path(bpy.data.filepath).with_suffix('.json')
expected=json.loads(manifest.read_text())
assert len(scenes)==23
assert bpy.context.scene==scenes[0]
assert len(bpy.data.texts)>=2
assert not bpy.data.libraries[:]
assert len([i for i in bpy.data.images if i.source=='FILE' and i.users and not i.packed_file])==0
layout=bpy.data.screens['Layout']
space=next(a for a in layout.areas if a.type=='VIEW_3D').spaces.active
print('Startup',bpy.context.scene.name,space.region_3d.view_perspective,space.camera.name,space.shading.color_type)
assert space.region_3d.view_perspective=='CAMERA' and space.camera.name=='Hero'
count=0
for i,s in enumerate(scenes,1):
    assert s.name.startswith(f'{i:02} ')
    bpy.context.window.scene=s
    cams=sorted(s.timeline_markers,key=lambda z:z.frame)
    assert len(cams)==s.frame_end and s.frame_start==1
    assert len(cams)==len(expected[s.name])
    assert len(set(m.camera for m in cams))==len(cams)
    assert s.frame_current==1 and s.camera==cams[0].camera
    assert bpy.context.view_layer.objects.get(s.camera.name)==s.camera
    for j,(marker,entry) in enumerate(zip(cams,expected[s.name]),1):
        assert j==marker.frame
        s.frame_set(j)
        assert s.camera==marker.camera and s.camera.name==entry['camera']
        assert s.camera.data.clip_start>0 and s.camera.data.clip_end>100
        assert np.isfinite(np.array(s.camera.matrix_world)).all()
        assert abs(s.view_settings.exposure-entry['ev'])<.003
        count+=1
    s.frame_set(1)
    print(s.name,len(cams),'camera marks',len(s.objects),'objects',flush=True)
bpy.context.window.scene=scenes[0]
print('Checked',count,'camera marks and exposure settings')
exec((src/'inventory.py').read_text())

