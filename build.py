"""Rebuild the model from the project directory with scripts/blender -P build.py."""
import bpy,sys,os,argparse,time
from pathlib import Path
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'src'))
os.chdir(root)
from studio import *
import rig
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--parts',default="skin,wings,belly,tail,machinery,cockpit,aerials,seats,decks,lighting,stairs,galleys,lavatories,ceiling,vestibules,holds,equipment,auxiliary,airframe,centrebox,wells,accessories,tailstructure,pilotrooms,distribution,fasteners")
    parser.add_argument('--shots',default='')
    parser.add_argument('--width',type=int,default=1280)
    parser.add_argument('--height',type=int,default=0)
    parser.add_argument('--samples',type=int,default=12)
    parser.add_argument('--out',default='qa/test')
    parser.add_argument('--save')
    opt=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene;scene.name="A380 • D-AIMK"
    rig.configure(scene,opt.samples)
    paint()
    for part in opt.parts.split(','):
        t=time.monotonic()
        __import__(part).build()
        print('Assembly',part,'time',round(time.monotonic()-t,2),'objects',len(bpy.data.objects),flush=True)
    rig.set_light(scene)
    shots=rig.setup_cameras()
    scene.camera=shots['Hero']
    if opt.save:
        scene.render.filepath='//renders/Image'
        bpy.context.preferences.filepaths.save_version=0
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(root/opt.save),compress=True)
    if opt.shots:
        out=root/opt.out
        out.mkdir(parents=True,exist_ok=True)
        for key in opt.shots.split(','):
            rig.render(scene,shots[key],out/(key+'.png'),opt.width,opt.height,opt.samples)
if __name__=='__main__':main()

