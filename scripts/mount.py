"""Add the inspection layout to an already verified local assembly."""
import os,sys,bpy
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'scripts'),str(root/'src')]
os.chdir(root)
import exploded,presentation,edition
ctx=bpy.context
sc={int(s.name[:2]):s for s in bpy.data.scenes}
assert 45 not in sc and 42 in sc and not bpy.data.libraries[:]
sc[45]=exploded.build(sc[1],os.getenv('LAYOUT','build/separation.json'))
ctx.window.scene=sc[1]
doc=edition.assemble(dict(sorted(sc.items())))
presentation.viewports(sc[1],doc)
assert len(bpy.data.scenes)==len(sc)
if os.getenv('ASSEMBLY_FILE'):
    dest=(root/os.environ['ASSEMBLY_FILE'])
    ctx.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True,relative_remap=False)
    print('Saved',dest,dest.stat().st_size,flush=True)
