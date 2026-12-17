"""Independent measurements of the articulated flight exhibit after reopening."""
from pathlib import Path
import math,sys,os,time,json,bpy
from collections import Counter
import numpy as np
from mathutils import Matrix,Vector as V
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'src'),str(root/'scripts')];os.chdir(root)
import formation as n,airflex,airborne

def check(sc,deep=False):
    ctx=bpy.context
    s=sc[50];ctl=s.objects[n.CTL];bus=s.objects[n.VALUES]
    base=sc[43]
    start=time.monotonic()
    report={}
    def change(scene,frame=1):
        ctx.window.scene=scene;scene.frame_set(frame)
        ctx.view_layer.update()
    change(s)
    assert ctl.select_get() and ctx.view_layer.objects.active==ctl
    assert len(ctl.keys())==14 and len(bus.keys())==13
    assert len(s.timeline_markers)==len(n.SHOTS) and s.frame_end==n.LENGTH
    assert len({o['seat_id']for o in s.objects if 'seat_id'in o})==509
    assert not any(o.name.startswith(('Cruise • Fan','E1 • Rotating hub'))for o in s.objects)
    busmap=Counter()
    for o in s.objects:
        for unit in (o,o.data.shape_keys if o.type=='MESH' else None):
            if not unit or not unit.animation_data:continue
            for fc in unit.animation_data.drivers:
                assert fc.driver.is_simple_expression and fc.driver.is_valid,(o.name,fc.data_path)
                for var in fc.driver.variables:
                    dest=var.targets[0].id
                    assert dest.name in s.objects,(o.name,dest.name)
                    busmap[dest.name]+=1
    print('Flight driver links',dict(busmap),flush=True)
    report['controller_links']=dict(busmap)
    keys={k:float(v)for k,v in ctl.items()}
    def setvalues(**changes):
        for k,v in changes.items():ctl[k]=float(v)
        ctl.update_tag();ctx.view_layer.update()
    def table(parts):
        return np.array([ob.matrix_world for ob in parts],dtype='d')
    for f in (range(1,s.frame_end+1) if deep else sorted({1,s.frame_end,*range(1,s.frame_end+1,19),*(m.frame for m in s.timeline_markers)})):
        s.frame_set(f)
        assert np.isfinite(np.array(s.camera.matrix_world)).all()
        assert abs(s.camera['exposure']-s.view_settings.exposure)<.00025,(f,s.camera.name,s.view_settings.exposure)
        expected=min(1.,max(0.,(f-32)/240))
        assert abs(bus[n.CLOCK]-expected)<.00001,(f,bus[n.CLOCK],expected)
        assert 0.<=bus[n.LOAD]<=1.00001
    for m in s.timeline_markers:
        s.frame_set(m.frame)
        assert s.camera==m.camera and s.camera.name in s.objects
    report.update(frames=s.frame_end,cameras=len(s.timeline_markers),rig_controls=len(ctl.keys()))
    s.frame_set(1)
    print('Checked timeline',round(time.monotonic()-start,1),flush=True)
    # Verify scrubbing against the original full-travel gear study, including
    # subframes and reversals at non-integral track time.
    gear={ob['Flight gear']:ob for ob in s.objects if 'Flight gear'in ob}
    assert len(gear)==395
    pilot=np.random.default_rng(380)
    samples=list(range(1,242,1 if deep else 20))
    samples.extend(pilot.uniform(1,241,61 if deep else 7))
    change(base)
    ref=[base.objects[k] for k in gear]
    desired=[]
    for f in samples:
        base.frame_set(int(f),subframe=float(f-int(f)))
        desired.append(table(ref))
    base.frame_set(1);change(s,389)
    setvalues(Play=0)
    worst=0.;part='';stop=None
    for j in pilot.permutation(len(samples)):
        setvalues(**{n.CLOCK:(samples[j]-1)/240})
        err=np.abs(table(gear.values())-desired[j]).max((1,2))
        if err.max()>worst:
            worst=float(err.max());stop=float(samples[j]);part=ref[err.argmax()].name
    report.update(gear_frames=len(samples),gear_transforms=len(samples)*len(gear),maximum_gear_error=worst,
                  worst_gear=part,worst_stop=stop)
    print('Gear channel check',len(samples)*len(gear),worst,part,stop,flush=True)
    assert worst<.00014
    # Shaft phase, installation pitch and rake evaluated in aircraft coordinates.
    parts={o['Engine source']:o for o in s.objects if 'Engine source'in o}
    assert len(parts)==950 and len([o for o in s.objects if 'Flight shaft'in o])==12
    change(sc[28])
    axes={j:sc[28].objects[f'Shaft • E{j}'].parent.matrix_world.copy()for j in range(1,5)}
    change(sc[42])
    for j in axes:
        installed=sc[42].objects[f'E{j} • Local engine axis'].matrix_world
        assert abs(axes[j].translation.y)>14 and np.abs(np.asarray(axes[j])-np.asarray(installed)).max()<1.e-5,(axes[j],installed)
    change(sc[1])
    source={k:sc[1].objects[k].matrix_world.copy()for k in parts}
    change(s)
    errors=[];samples=9 if deep else 4
    for step,amount in enumerate(np.linspace(0,1,samples)):
        command={n.LOAD:amount,'Fan turns':.0723*step,**{'Fan '+str(j):.0629*step*j for j in range(1,5)}}
        setvalues(**command)
        transforms={}
        for j,y in enumerate((-25.7,-14.8,14.8,25.7),1):
            xyz=V((0,y,airborne.neutral(y)))
            rise=V(airflex.bend(np.array([xyz],dtype='d'),amount)[0])
            swing=math.copysign(math.atan(amount*airborne.gradient(y)),y)
            flex=Matrix.Translation(rise)@Matrix.Rotation(swing,4,'X')@Matrix.Translation(-xyz)
            transforms[j,None]=transforms[j,'Fixed']=flex
            for tag,ratio in n.SPEED.items():
                phase=(command['Fan turns']+command[f'Fan {j}'])*math.tau*ratio
                transforms[j,tag]=flex@axes[j]@Matrix.Rotation(phase,4,'X')@axes[j].inverted_safe()
        for key,o in parts.items():
            reference=transforms[o['Powerplant'],o.get('Spool')]@source[key]
            errors.append(np.abs(np.array(reference)-np.array(o.matrix_world)).max())
    report.update(engine_checks=len(errors),engine_meshes=len(parts),shafts=12,maximum_installation_error=float(max(errors)))
    print('Engine frames',len(errors),'peak matrix difference',max(errors),flush=True)
    if max(errors)>=.00014:print('Reference discrepancy',list(parts)[np.argmax(errors)%len(parts)],np.argmax(errors)//len(parts))
    assert max(errors)<.00014
    setvalues(**keys)
    # The static, fully bent study includes hand-trimmed wheel openings. The
    # variable-load version must preserve that exact pose after a round trip.
    wings={o['Bent from']:o for o in s.objects if 'Bent from'in o}
    assert len(wings)>260
    setvalues(Play=0,**{n.LOAD:1,n.CLOCK:1,'High lift':0.,'Ailerons':0.,'Spoilers':0.})
    dg=ctx.evaluated_depsgraph_get()
    error=0.;total=0
    for name,p in wings.items():
        ref=base.objects[name]
        r=airflex.coords(ref.data.vertices)
        a=airflex.coords(p.evaluated_get(dg).data.vertices)
        error=max(error,float(np.linalg.norm(a-r,axis=1).max()));total+=len(r)
        assert np.abs(np.asarray(p.matrix_world)-np.asarray(ref.matrix_world)).max()<1.e-5
    print('Wing recovery',total,'vertices, worst displacement',error,flush=True)
    report.update(wing_vertices=total,wing_members=len(wings),wing_max_error_m=error)
    assert error<.0001
    # Interior flex values are checked analytically on the deployed geometry,
    # including the etched plates and visible tracks. Evaluate independent
    # neutral-load inputs to avoid relying on the shape-key weights.
    test=[*wings.values(),*(o for o in s.objects if 'Lift source'in o)]
    evals=0;worst=0.;at='';weights=[]
    for _ in range(9 if deep else 3):
        q=float(pilot.uniform(.05,1))
        setvalues(**{n.LOAD:0.,'High lift':pilot.uniform(.01,1),'Spoilers':pilot.uniform(.01,1),
                   'Ailerons':pilot.uniform(-1,1)})
        dg=ctx.evaluated_depsgraph_get()
        refs={}
        for o in test:
            if o.hide_render:continue
            a=airflex.coords(o.evaluated_get(dg).data.vertices)
            m=np.array(o.matrix_world,dtype='d')
            refs[o]=airflex.bend(a@m[:3,:3].T+m[:3,3],q)
        setvalues(**{n.LOAD:q})
        dg=ctx.evaluated_depsgraph_get()
        for o,ref in refs.items():
            a=airflex.coords(o.evaluated_get(dg).data.vertices)
            m=np.array(o.matrix_world,dtype='d')
            vals=a@m[:3,:3].T+m[:3,3]
            error=float(np.linalg.norm(vals-ref,axis=1).max())
            if error>worst:worst=error;at=o.name
            evals+=len(vals)
        weights.append(q)
    print('Continuous flex',evals,'independent vertex comparisons. Peak',worst,at,flush=True)
    report.update(wing_samples=evals,wing_loads=weights,wing_peak_deviation_m=worst,wing_peak_part=at)
    setvalues(**keys)
    change(s)
    if os.getenv('CLIMB_AUDIT'):
        Path(os.environ['CLIMB_AUDIT']).write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    assert worst<.0002,(at,worst)
    print('Departure controls verified.',flush=True)
    return report
if __name__=='__main__':check({int(s.name[:2]):s for s in bpy.data.scenes},os.getenv('EXTENSIVE')=='1')
