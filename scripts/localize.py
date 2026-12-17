"""Append one dependency graph so the aircraft, its rigs and its skies stay shared.

First save a tiny scene containing explicit ID pointers. Blender can then
append that graph in one transaction, instead of duplicating the base for
each companion. A compressed local intermediate makes layout edits cheap.
"""
import bpy,time,os,json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
os.chdir(root)
parts=[('A380-841',range(1,24)),('In flight',[24,25,26]),('Night flight',[27]),('Aircraft controls',[28]),('Seat views',[29]),('Cabin walk',[33])]
gear=os.getenv('INCLUDE_GEAR','1')=='1' and Path('output/Landing gear.blend').is_file()
if gear:parts.append(('Landing gear',[43,44]))
requested=sum(len(a) for _,a in parts)
target=root/os.getenv('LOCAL_FILE','build/local.blend')
def msg(*args):print(time.perf_counter(),*args,flush=True)
d=bpy.data
bpy.ops.wm.read_factory_settings(use_empty=True)
meta=d.scenes[0]
meta.name='Atlas • Import manifest'
for name,ns in parts:
    file=root/'output'/(name+'.blend')
    with d.libraries.load(str(file),link=True) as (available,load):
        load.scenes=sorted(available.scenes)
        if name=='A380-841':load.texts=sorted(available.texts)
    assert len(load.scenes)==len(ns)
    for s,k in zip(load.scenes,ns):
        meta[f'view{k:02}']=s
        msg(k,s.name,len(s.objects))
        if k in (1,28,27):
            # Preserve names even where three distinct IDs share that name
            # in their original libraries. RNA property keys are short.
            entries=[o for o in s.objects if o.type=='MESH' or k==1]
            meta['names'+str(k)]=json.dumps([o.name for o in entries],ensure_ascii=False)
            for i,o in enumerate(entries):meta[f'{k}-{i}']=o
    if name=='A380-841':
        for i,t in enumerate(load.texts):meta['Text'+str(i)]=t
assert len(d.libraries)==len(parts)
for lib in d.libraries:
    assert not lib.is_missing and not any(o.is_missing for o in lib.users_id)
expected=len(d.objects),len(d.meshes)
msg('Loaded',len(d.scenes),expected,len(d.libraries))
path=str(root/'build/linkage.blend')
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=path,relative_remap=False,compress=True)
msg('Saved')
bpy.ops.wm.read_factory_settings(use_empty=True)
blank=d.scenes[0]
with d.libraries.load(path,link=False,recursive=True) as (available,load):
    load.scenes=['Atlas • Import manifest']
msg('Appended',len(d.scenes),len(d.objects),len(d.meshes),len(d.libraries))
meta=load.scenes[0]
# The append may take several minutes. Retain the graph on request.
if os.environ.get('ATLAS_SCRATCH')=='1':
    bpy.ops.wm.save_as_mainfile(filepath=str(root/'build/raw-local.blend'),compress=True,relative_remap=False)
sc={int(k[4:]):v for k,v in meta.items() if k.startswith('view')}
for k in sorted(sc):
    s=sc[k]
    msg(k,s.name,len(s.objects),str(s.library))
assert len(sc)==requested and len(sc[1].objects)==3727 and len(sc[28].objects)==8583
assert len(sc[29].objects)==4151 and len(sc[33].objects)==3643
assert not any(o.library or o.is_missing for o in d.objects)
assert all(s.library is None for s in sc.values())
assert (len(d.objects),len(d.meshes))==expected
bpy.context.window.scene=sc[1]
d.scenes.remove(blank)
for x in list(d.libraries):
    assert not x.users_id
    d.libraries.remove(x)
allnames={}
for k in (1,28,27):
    original=json.loads(meta['names'+str(k)])
    allnames[k]={n:meta[f'{k}-{i}'] for i,n in enumerate(original)}
for name,obj in allnames[1].items():
    if name!=obj.name:obj.rename(name,mode='ALWAYS')
assert all(name==o.name for name,o in allnames[1].items())
for t in d.texts:t.use_fake_user=True
d.scenes.remove(meta)
aliases={str(k):{n:o.name for n,o in entries.items() if n!=o.name} for k,entries in allnames.items()}
Path('build/atlas-aliases.json').write_text(json.dumps(aliases,ensure_ascii=False))
for k,s in sc.items():
    if k>23:s.name=f'{k:02}   '+s.name.split('   ')[-1]
    s.use_fake_user=True
assert len(d.scenes)==requested and not d.libraries[:]
assert sc[1].objects['71A']==sc[29].objects['71A']
msg('Self-contained',len(d.scenes),len(d.objects),len(d.meshes),len(d.images))
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True,relative_remap=False)
msg('Saved local assembly')
