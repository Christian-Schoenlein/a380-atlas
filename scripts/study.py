"""Close-up fitting checks, including areas normally concealed by skins."""
from pathlib import Path
import bpy,sys,os
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
from studio import *
import rig
s=bpy.context.scene
rig.configure(s)
sc=collection("Study")
where=root/'qa'/os.environ.get('STUDY','rib')
where.mkdir(exist_ok=True,parents=True)
def shoot(name,p,t,lens=40,exposure=.25,width=1220):
    cam=rig.camera(sc,name,p,t,lens)
    rig.render(s,cam,where/(name+'.png'),width,0,13,exposure)
if where.name.startswith('rib'):
    for o in bpy.data.objects:
        if ('cover' in o.name and 'upper' in o.name) or 'Field, seams' in o.name or 'Top blade' in o.name or 'Spoiler' in o.name:o.hide_render=True
    shoot('Ribs',(23.5,-17.4,14.1),(33.5,-18.48,6.11),48)
    shoot('Rib detail',(32.67,-22.53,8.666),(35.87,-21.51,6.528),56)
    shoot('Above',(20.1,-21.71,45.83),(35.61,-20.4,6.2),33)
    shoot('Fairing',(30.42,-20.38,1.19),(42.331,-17.67,5.674),45)
elif where.name.startswith('fr'):
    shoot('Cage',(18,-20,13),(26,.5,6.67),35)
    shoot('Stringers',(28.35,-7.75,6.70),(31.32,-3,6.4),47)
    shoot('Splices',(11.22,-6.57,8.7),(12.48,-3.36,8.03),44)
    shoot('Frames',(47.66,1.3,6.464),(53.6,.03,6.513),19)
    shoot('Fresh water',(33.72,-4.43,4.76),(31.85,-1.989,4.475),44)
    shoot('Drainage',(50.982,-1.39,4.861),(53.382,.14,4.32),30)

