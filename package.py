"""Provide a self-contained .blend with inspection scenes, ready-to-render camera markers and packed textures."""
import os,sys,json,bpy
from pathlib import Path
root=Path(__file__).resolve().parent
os.chdir(root)
sys.path[:0]=[str(root/'src'),str(root/'scripts')]
import exhibition as e
import tour

def main():
    s=bpy.context.scene
    e.setup(s)
    modes=os.environ.get('CREATE','primary,studio_view,shell,decks,spars,powerplant,wells,equipment,more,servicing,sections,orthographic,deployment,ventilation')
    for mode in modes.split(','):
        getattr(e,mode)()
    if os.getenv('SAVE'):
        dest=root/os.getenv('SAVE')
        dest.parent.mkdir(parents=True,exist_ok=True)
        bpy.context.window.scene=s
        if 'primary' in modes:
            import presentation
            presentation.prepare(s,e.records)
        bpy.context.preferences.filepaths.save_version=0
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True)
        dest.with_suffix('.json').write_text(json.dumps(e.records,indent=2,ensure_ascii=False))
    if os.getenv('SHOTS'):tour.render()

if __name__=='__main__':main()

