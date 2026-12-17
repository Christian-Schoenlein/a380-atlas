"""Link all moving parts into the highest detail airframe."""
from pathlib import Path
import bpy,sys,os
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'src'),str(root/'scripts')]
os.chdir(root)
import airliner,edition,presentation,viewdepth
ctx=bpy.context
sc={int(s.name[:2]):s for s in bpy.data.scenes}
assert len(sc)==48 and not bpy.data.libraries[:]
sc[49]=airliner.build(sc)
if os.getenv('RIGGED_FILE'):
    ctx.window.scene=sc[1]
    sc[1].frame_set(1)
    viewdepth.configure(sc)
    doc=edition.assemble(dict(sorted(sc.items())))
    presentation.viewports(sc[1],doc)
    dest=root/os.environ['RIGGED_FILE']
    assert dest.resolve()!=Path(bpy.data.filepath).resolve()
    ctx.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True,relative_remap=False)
    print('Saved',dest,dest.stat().st_size,flush=True)
