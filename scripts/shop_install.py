"""Append a parked maintenance study, keeping every earlier scene intact."""
from pathlib import Path
import sys,bpy,os,json
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'src'),str(root/'scripts')]
os.chdir(root)
import workshop,edition,presentation
ctx=bpy.context
sc={int(s.name[:2]):s for s in bpy.data.scenes}
assert len(sc)==47 and not bpy.data.libraries[:]
systems=os.getenv('SERVICE_MODULES','gear_service,apu_service,nose_service,cowls').split(',')
s=sc[48]=workshop.build(sc[1],systems)
if os.getenv('WORKSHOP_FILE'):
    assert set(systems)==set(workshop.TITLES)
    ctx.window.scene=sc[1]
    sc[1].frame_set(1)
    import viewdepth
    viewdepth.configure(sc)
    doc=edition.assemble(dict(sorted(sc.items())))
    presentation.viewports(sc[1],doc)
    dest=root/os.environ['WORKSHOP_FILE']
    assert dest.resolve()!=Path(bpy.data.filepath).resolve()
    ctx.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True,relative_remap=False)
    print('Saved',dest,dest.stat().st_size,flush=True)
