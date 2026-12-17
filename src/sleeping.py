"""Paired overhead and occupant views of the 86 full-size berths."""
from math import *
import bpy
import rig
from berths import plan,pillow
from studio import collection

def views(s,occupants=False):
    k=int(s.name[:2]);night=k==47
    c=collection(f'{k}   Turndown • Cameras',s.collection)
    pos=[
        ('Suite 1A',(12.879,-1.397,9.556),(13.659,-2.080,8.567),17,.02),
        ('Pillows and maple',(13.39,-1.722,9.326),(14.159,-2.181,8.628),29,.13),
        ('The turned cover',(13.913,-1.76,9.054),(13.615,-2.14,8.505),34,.10),
        ('A view from 1A',(14.159,-2.043,8.70),(12.715,-2.12,8.74),19,-.04),
        ('D and G',(15.12,-1.261,9.613),(15.923,-.045,8.564),18,.07),
        ('Window ledge',(13.599,-1.955,9.101),(12.945,-2.539,8.75),42,-.11),
        ('First Class aisle',(12.376,-1.257,9.34),(16.113,-1.433,8.843),23,.04),
        ('Parallel pair',(24.885,-1.17,9.631),(25.338,-2.024,8.545),18,.12),
        ('Twin consoles',(25.884,-1.205,9.443),(25.483,-2.116,8.61),22,.15),
        ('Under the screen',(25.73,-1.554,8.733),(24.53,-1.456,8.86),18,.14),
        ('Two in the middle',(28.888,-.99,9.586),(29.29,.061,8.411),18,.08),
        ('The central V',(26.971,-.958,9.568),(26.368,-.089,8.552),20,.11),
        ('Linen and webbing',(26.697,-1.19,9.01),(26.979,-1.567,8.391),41,.17),
        ('Row 21',(42.486,-1.025,9.619),(42.893,-2.053,8.503),19,.08),
        ('Aft Business',(47.555,1.016,9.539),(42.635,1.134,8.736),25,.09),
        ('By the window',(46.596,2.33,8.751),(45.640,2.55,8.857),18,.12),
    ]
    if occupants:
        for b in plan():
            eye,aim,lens=pillow(b)
            pos.append(('Pillow '+b.station,eye,aim,lens,.015 if b.first else .13))
    s.render.fps=1;s.frame_start=1;s.frame_end=len(pos)
    s.render.filepath='//Renders/'+str(k)+' – '
    for i,(name,eye,aim,lens,boost) in enumerate(pos,1):
        cam=rig.camera(c,f'{k}.{i:02} • '+name,eye,aim,lens)
        if i>16:
            cam['View from']=name.split()[-1]
        cam['focus']=list(aim)
        cam['exposure']=(2.84 if night else 1.65)+boost
        s.timeline_markers.new(name,frame=i).camera=cam
        if i==1:s.camera=cam
        s.view_settings.exposure=cam['exposure']
        s.keyframe_insert(data_path='view_settings.exposure',frame=i)
    s.frame_set(1)
    return pos
