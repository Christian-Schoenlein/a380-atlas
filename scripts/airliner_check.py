"""Verify the assembled control and service airframe in Blender."""
from pathlib import Path
import math,sys,os,json,bpy
from collections import Counter
import numpy as np
from mathutils import Matrix
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'src'),str(root/'scripts')];os.chdir(root)
import airliner as r,workshop,panel_limits

def check(sc,deep=False):
    a,w,s,park=sc[28],sc[48],sc[49],sc[1]
    ctx=bpy.context
    def show(q,f=1):
        ctx.window.scene=q;q.frame_set(f);ctx.view_layer.update()
    show(s)
    old=s.objects[r.MAIN];extra=s.objects[r.EXTRA]
    assert len(old.keys())==51 and len(extra.keys())==18
    assert old.select_get() and old==ctx.view_layer.objects.active
    assert old[r.TRAVEL]==1
    assert s.frame_start==1 and s.frame_end==r.LENGTH and s.render.fps==24
    assert len(s.timeline_markers)==39
    assert len({o['seat_id']for o in s.objects if 'seat_id'in o})==509
    assert len({o['leaf_id']for o in s.objects if 'leaf_id'in o})==19
    assert not set(json.loads(s['Retired 28'])).intersection(s.objects.keys())
    audit={k:dict(bank=len(o.keys()))for k,o in (('shared',old),('extra',extra))}
    src={o['Source / 48']:o for o in s.objects if 'Source / 48'in o}
    assert len(src)==s['Workshop sources']
    fitted={o['Source / 01']:o for o in s.objects if 'Source / 01'in o}
    assert len(fitted)>360
    assert all(o.data==park.objects[k].data for k,o in fitted.items())
    external=[];records=[]
    for ob in s.objects:
        for unit in (ob,ob.data):
            if unit and unit.animation_data:
                for fc in unit.animation_data.drivers:
                    assert fc.driver.is_simple_expression and fc.driver.is_valid,(ob.name,fc.data_path)
                    for var in fc.driver.variables:
                        for t in var.targets:
                            if isinstance(t.id,bpy.types.Object):assert t.id.name in s.objects,(ob.name,t.id.name)
        if ob.parent and ob.parent.name not in s.objects:
            assert ob.name in a.objects and ob.parent.name in park.objects and not ob.parent.animation_data,(ob.name,ob.parent.name)
            external.append((ob.name,ob.parent.name))
        if ob.type=='MESH':records.append(ob)
    assert sum(o.type=='MESH'for o in a.objects)-6==6098
    print('Shared static parents',len(external),Counter(o.split(' • ')[0][:12] for o,k in external).most_common(10),flush=True)
    audit.update(meshes=len(records)-6,rotating=len(fitted),extra_objects=len(src),markers=len(s.timeline_markers),
                 triangles=sum(len(o.data.loops)-2*len(o.data.polygons)for o in records))
    assert audit['triangles']>50000000
    print('Rig',audit,flush=True)
    for m in sorted(s.timeline_markers,key=lambda m:m.frame):
        s.frame_set(m.frame)
        assert m.camera==s.camera and abs(float(s.camera['exposure'])-s.view_settings.exposure)<.00025,(m.name,s.camera.name)
    s.frame_set(1)
    def world(parts):
        return np.array([ob.matrix_world for ob in parts],dtype='d')
    # The parked reference and the driven installation must agree at rest.
    actual=world(fitted.values())
    show(park)
    ref=world(park.objects[k]for k in fitted)
    engine_error=float(np.max(np.abs(actual-ref)))
    assert engine_error<.00003,engine_error
    audit['engine_matrix_error']=engine_error
    show(s)
    # Verify both directions at deliberately different speeds and phases.
    def update(*controllers):
        for obj in controllers:obj.update_tag()
        ctx.view_layer.update()
    old[r.TRAVEL]=0.
    old['Fan turns']=.623
    for j in range(1,5):
        old['Fan '+str(j)]=-.16*j
        for tag in ('IP','HP'):
            extra[tag+' '+str(j)]=.017*j*(1 if tag=='IP' else -1)
    extra['IP speed']=.835;extra['HP speed']=1.195
    update(old,extra)
    zero=np.array([0.,0.,0.,1.])
    difference=[]
    shafts=Counter()
    for name,obj in fitted.items():
        j=obj['Engine'];q=obj['Spool']
        t=old['Fan turns']+old['Fan '+str(j)]
        t*=r.SPEED[q]
        if q!='LP':t=t*extra[q+' speed']+extra[q+' '+str(j)]
        pivot=s.objects['Shaft • E'+str(j)].parent.matrix_world
        final=pivot@Matrix.Rotation(t*math.tau,4,'X')@pivot.inverted()@park.objects[name].matrix_world
        difference.append(float(np.max(abs(np.array(final)-np.array(obj.matrix_world)))))
        shafts[j,q]+=1
    assert len(shafts)==12 and max(difference)<.00005,(shafts,max(difference))
    audit['spool_frames']=len(shafts)
    audit['manual_matrix_error']=max(difference)
    def reset():
        for controller in (old,extra):
            for key in controller.keys():controller[key]=float(controller.id_properties_ui(key).as_dict()['default'])
        update(old,extra)
    reset()
    ctrl=w.objects[workshop.CTL];series=list(w.objects[workshop.BUS].keys())
    original={key:ctrl[key]for key in ctrl.keys()}
    def record(seq):
        return world(seq),np.array([o.hide_render or o.hide_viewport for o in seq])
    def systems(state):
        for k,v in zip(series,state):(old if k in old else extra)[k]=v
        old[r.TRAVEL]=0.
        update(old,extra)
    # Alternate synchronous commands, one input at a time, and arbitrary mixes.
    tests=[np.zeros(16),np.ones(16),np.full(16,.5)]
    if deep:tests.extend(np.eye(16))
    tests.extend(np.random.default_rng(380).uniform(0,1,size=(17 if deep else 3,16)))
    show(w);ctrl['Play']=0.
    target=[w.objects[key]for key in src]
    truth=[]
    for state in tests:
        for k,v in zip(series,state):ctrl[k]=float(v)
        update(ctrl)
        truth.append(record(target))
    for k,v in original.items():ctrl[k]=v
    update(ctrl)
    show(s);largest=0.
    for state,(ref,vis) in zip(tests,truth):
        systems(state)
        actual,seen=record(list(src.values()))
        assert np.all(seen==vis),np.where(seen!=vis)
        err=np.abs(actual-ref).max(axis=(1,2))
        err[seen]=0.
        if err.max()>.00006:
            i=err.argmax();print('Rig error',list(src)[i],err.max(),state,flush=True)
            print('Source',ref[i],'vs measured',actual[i],flush=True)
        assert err.max()<.00006
        largest=max(largest,float(err.max()))
    assert json.loads(s['Panel clearances'])==json.loads(json.dumps(panel_limits.LIMITS))
    count=0
    for extension in np.linspace(0.,1.,51):
        old['High lift']=float(extension)
        command=np.ones(len(series))
        systems(command)
        for k in series:
            value=s.objects[r.BRIDGE][k]
            assert abs(value-panel_limits.cap(k,extension))<.00001,(k,extension,value)
            count+=1
    audit['opening_limits']=count
    reset()
    audit.update(panel_samples=len(tests)*len(src),panel_matrix_error=largest)
    s.frame_set(1)
    for f in [1,54,211,479,602,655,775,1022,1260,1321,1413,1493,1522,1578,1620,1668,1716,1742,1799]:
        s.frame_set(f)
        assert np.isfinite(np.array(s.camera.matrix_world)).all()
        mix=s.objects[r.BRIDGE]
        for k in series:
            c=s.objects[r.DEMO] if k in old else s.objects[r.EXAMPLE]
            assert abs(mix[k]-max(0.,min(panel_limits.cap(k,s.objects[r.DEMO]['High lift']),c[k])))<.0001,(k,f,mix[k],c[k])
    s.frame_set(1)
    assert all(abs(s.objects[r.BRIDGE][k])<1.e-6 for k in series)
    print('Rig validated',audit,flush=True)
    if os.getenv('RIG_AUDIT'):Path(os.environ['RIG_AUDIT']).write_text(json.dumps(audit,indent=2)+'\n')
    return audit

if __name__=='__main__':check({int(s.name[:2]):s for s in bpy.data.scenes},os.getenv('EXTENSIVE')=='1')
