"""Test the add-on in the actual file, using Blender operators without saving."""
import bpy,sys,os,importlib.util
from pathlib import Path
from types import SimpleNamespace
base=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('A380_Inspector',os.getenv('INSPECTOR',base/'inspector/A380_Inspector.py'))
p=importlib.util.module_from_spec(spec);sys.modules[spec.name]=p
spec.loader.exec_module(p)
d=bpy.data
ctx=bpy.context
ops=bpy.ops.a380
icons=bpy.types.UILayout.bl_rna.functions['label'].parameters['icon'].enum_items
class Layout:
    drawn=0
    controls=0
    def colrow(self,*args,**kw):return self
    row=column=separator=colrow
    def panel(self,ident,default_closed=False):
        assert len(ident)<=63 and ident.startswith('a380_')
        return self,self
    def label(self,**kw):
        if kw.get('icon'):assert kw['icon'] in icons,kw
    def operator(self,idname,**kw):
        if kw.get('icon'):assert kw['icon'] in icons,kw
        family,op=idname.split('.')
        assert getattr(getattr(bpy.ops,family),op).get_rna_type()
        self.drawn+=1
        return SimpleNamespace()
    def prop(self,obj,key,**kw):
        obj.path_resolve(key)
        self.controls+=1
def ok(res):
    assert res=={'FINISHED'},res
def stats():
    return (len(d.scenes),len(d.objects),len(d.images),len(d.meshes),len(d.cameras),len(d.texts))
before=stats()
p.register()
assert 'panel' in bpy.types.UILayout.bl_rna.functions
print('Index',len(p.SCENES),len(p.SEATS),len(p.BEDS),len(p.LAMPS),len(p.VIEWS),len(p.BUTTONS),flush=True)
assert p.here(ctx) and p.A380_PT_inspector.poll(ctx)
assert len(p.SCENES)==len(p.BUTTONS)==len(d.scenes) in (47,48,49,50)
assert len(p.SEATS)==509 and len(p.BEDS)==86 and set(p.SEATS)==set(p.LAMPS)
assert set(p.BEDS)<=set(p.SEATS)
assert len(p.VIEWS)==len(set(y[0]for y in p.VIEWS))>1050
print('Cameras',p.VIEWS[0],p.VIEWS[-1],flush=True)
state=p.state(ctx)
assert state.light=='0'
layout=Layout()
count=0
for k in range(4):
    state.light=str(k)
    a=p.by_number(29+k)
    marks={m.frame:m for m in a.timeline_markers}
    for seat,f in p.SEATS.items():
        state.code=seat.lower()
        assert p.seat(ctx)==(29+k,f) and marks[f].camera['Seated at']==seat
        count+=1
for k in (0,3):
    state.light=str(k)
    a=p.by_number(46 if not k else 47)
    marks={m.frame:m for m in a.timeline_markers}
    for key,f in p.BEDS.items():
        state.code=key
        assert p.seat(ctx,True)==(p.number(a),f) and marks[f].camera['View from']==key
        count+=1
print('Checked all camera lookups',count,flush=True)
for n in sorted(p.SCENES):
    ok(ops.scene(item=str(n)))
    assert ctx.scene==p.by_number(n) and ctx.scene.frame_current==1
    assert ctx.scene.camera
    assert any(a.type=='VIEW_3D' and a.spaces.active.camera==ctx.scene.camera and
               a.spaces.active.region_3d.view_perspective=='CAMERA' for a in ctx.screen.areas)
    p.draw_panel(layout,ctx)
    o=p.controller(ctx.scene)
    expected={27:p.LIGHT,28:p.HARD,32:p.LIGHT,36:p.LIGHT,37:p.ENGINE,40:p.ENGINE,42:p.ENGINE,45:p.STACK,47:p.LIGHT,48:p.SERVICE,49:p.HARD,50:p.FLIGHT}.get(n)
    if expected:assert o and o.name==expected,(n,o,expected)
    if not o:continue
    print(n,o.name,[k for k in o.keys()if isinstance(o[k],(int,float))],flush=True)
    tag='Play example' if o.name==p.HARD else 'Play'
    akeys=[k for k in o.keys()if isinstance(o[k],(int,float))]
    listed=[k for _,seq in p.categories(o)for k in seq]
    assert len(set(listed))==len(listed) and set(listed)==set(akeys)-{tag}
    original={key:o[key]for key in akeys}
    if tag in o:
        ok(ops.drive(enabled=False));assert not o[tag]
        ok(ops.drive(enabled=True));assert o[tag]
    for key in listed:o[key]=.312
    if n==49:
        aux=ctx.scene.objects[p.COMPLETE]
        group_keys=[k for _,cols in p.categories(aux)for k in cols]
        assert len(group_keys)==len(set(group_keys))==len(aux.keys())==18
        extra_values={k:aux[k]for k in group_keys}
        for k in group_keys:aux[k]=.75
    ok(ops.reset_controls())
    if n==49:assert all(abs(aux[k]-v)<1e-5 for k,v in extra_values.items())
    assert all(abs(o[k]-v)<1e-5 for k,v in original.items()),(o.name,original,dict(o.items()))
for key,lying in [('1A',False),('10D',True),('71A',False),('99G',False),('2K',True)]:
    for light in ('0','3'):
        state.code=' '+key.lower()+' '
        state.light=light
        ok(ops.place(lying=lying))
        assert ctx.scene.camera['View from' if lying else 'Seated at']==key
        assert p.code(ctx)==key
        p.draw_panel(layout,ctx)
state.code='71A'
assert ops.place(lying=True)=={'CANCELLED'}
state.code='98Z'
assert ops.place()=={'CANCELLED'}
ok(ops.go(scene_id=45,frame=193));assert ctx.scene.frame_current==193
ok(ops.find(item='41_1'))
assert p.number(ctx.scene)==41 and ctx.scene.frame_current==1
ok(ops.step(delta=-1));assert ctx.scene.frame_current==11
ok(ops.step(delta=1));assert ctx.scene.frame_current==1
ok(ops.step(delta=0))
ok(ops.find(item='47_16'))
ok(ops.step(delta=1));assert p.code(ctx)==ctx.scene.camera['View from']
ok(ops.go(scene_id=1))
view=next(a.spaces.active.region_3d for a in ctx.screen.areas if a.type=='VIEW_3D')
old=bool(view.use_clip_planes)
print('clip',view.clip_planes[:],flush=True)
state.section=True
for i,axis in enumerate('XYZ'):
    state.axis=axis
    for keep in (False,True):
        state.keep_far=keep
        for frac in [0,.5,.75,1.]:
            state.station=frac
            val,e=p.plane(ctx);assert view.use_clip_planes
            assert e[i]==(1 if keep else -1) and abs(val*e[i]+e[3])<.00001
            assert all(abs(q-z)<1e-5 for q,z in zip(view.clip_planes[0],e))
            p.draw_panel(layout,ctx)
ok(ops.go(scene_id=41))
assert not state.section and view.use_clip_planes==old
ok(ops.go(scene_id=1))
assert stats()==before
p.unregister()
assert not hasattr(ctx.window_manager,'a380_inspector')
p.register();p.unregister()
print('Inspector passed',count,'seat / pillow destinations,',layout.drawn,'buttons,',layout.controls,'properties validated, no new data blocks')
