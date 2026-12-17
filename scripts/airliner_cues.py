"""Sample the scene 49 camera cues and eight additional control curves."""
from pathlib import Path
import math,sys,os,json,bpy
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'src'),str(root/'scripts')]
os.chdir(root)
import airliner as r
s=next(o for o in bpy.data.scenes if o.name.startswith('49 '))
ctx=bpy.context
ctx.window.scene=s
s.frame_set(1);ctx.view_layer.update()
path=os.getenv('RIG_DATA','build/installed')
source=json.loads(Path(path+'.json').read_text())
act=s.objects[r.EXAMPLE]
curves={}
for lay in act.animation_data.action.layers:
    for strip in lay.strips:
        for bag in strip.channelbags:
            for fc in bag.fcurves:
                name=json.loads(fc.data_path)[0]
                curves[name]=[fc.evaluate(f)for f in range(1,s.frame_end+1)]
assert len(curves)==8 and max(max(v) for v in curves.values())<=1.00001
for f in range(1321,1801,13):
    s.frame_set(f)
    for k,data in curves.items():assert abs(float(s.objects[r.BRIDGE][k])-data[f-1])<.00001
for m in s.timeline_markers:
    if m.frame<1321:continue
    for desc in source['cameras']:
        if m.frame==desc['f']:
            desc['focus']=list(m.camera['focus'])
            desc['ev']=m.camera['exposure']
s.frame_set(1)
print('Read',len(curves),'extra curves of',s.frame_end,'frames and',len(source['cameras']),'lenses')
cue=dict(extra=curves,lenses=source['cameras'],speed=r.SPEED)
Path(path+'-cues.json').write_text(json.dumps(cue,ensure_ascii=False,separators=(',',':')))
