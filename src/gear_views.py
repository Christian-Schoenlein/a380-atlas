"""Stage the three wheel systems under one moving airframe and as a separate exhibit."""
from math import radians
import bpy,numpy as np
import rig,air_study,exhibition
from studio import area,collection

START,FINISH=1,241
# File frames and camera positions in aircraft coordinates.
# Negative focal lengths ask the framing helper to contain the entire airframe.
SCHEDULE={
43:[
 (1,'Climb',(-43.13,-71.24,-12.51),(30.43,0,6.38),-1,-.101,.075),
 (24,'Nose doors',(-4.18,-5.9,-1.79),(4.3,0,1.6),40,.067,.35),
 (44,'Body gear doors',(24.55,-15.307,-4.87),(35.2,-2.083,1.27),32,-.113,.36),
 (88,'Wing doors',(27.74,-11.851,-1.446),(33.424,-5.15,1.286),30,-.07,.42),
 (101,'Body trucks',(44.551,-5.548,-3.012),(37.03,-1.13,1.37),26,.17,.65),
 (115,'Across the centreline',(32.03,-.023,-14.88),(34.843,0,1.83),24,.019,.48),
 (134,'Forward fold',(2.02,-1.84,-2.61),(3.691,0,2.91),33,.034,.42),
 (153,'Main wheels',(38.02,2.11,-5.82),(38.11,2.49,2.17),31,-.07,.53),
 (179,'Wing bay',(29.489,-7.162,-4.177),(33.239,-4.495,2.702),33,.037,.47),
 (211,'Door closure',(31.358,-11.616,-7.568),(35.164,-.49,2.843),30,-.127,.49),
 (241,'Gear stowed',(99.41,-81.93,-13.21),(36.55,0,8.118),-1,.092,.03)
],
44:[
 (1,'Five units',(-6.93,-7.65,3.485),(19.4,0,1.3),-1,.012,.16),
 (18,'Twenty main wheels',(12.05,-6.84,8.15),(35.14,0,1.44),-1,-.036,.32),
 (38,'Nose truck',(-.359,-7.13,1.29),(4.18,0,1.63),-1,0,.18),
 (57,'Unloaded wheels',(26.782,.755,-.278),(35.677,-4.38,1.905),-1,0,.15),
 (77,'Aft tilt',(24.725,-5.57,-1.203),(37.236,0,1.708),-1,0,.18),
 (102,'Nose strut',(2.425,-6.287,1.825),(4.156,0,2.062),-1,0,.22),
 (137,'Folding stays',(21.882,-7.621,-2.039),(35.91,-2.825,1.77),-1,0,.15),
 (151,'Aft swing',(34.996,-9.768,.433),(38.17,0,2.617),-1,0,.13),
 (167,'Forward jack',(3.023,-4.08,4.02),(4.14,0,2.917),-1,-.075,.23),
 (200,'Stowed wheels',(24.141,-12.614,-3.934),(35.182,-1.1,3.04),-1,.073,.24),
 (223,'Retracted trucks',(45.336,-12.77,7.404),(35.65,-.226,3.002),-1,0,.17)
]}

def uncovered(o,k):
    """Separate the suspension from moving covers, linkages and pressure liners."""
    if 'Gear leaf' in o or o.name.startswith('TN • Uplock'):return False
    groups=[c.name for c in o.users_collection]
    if k=='N':return any('steering and retraction' in n for n in groups) or o.name.startswith('NU • ') and 'Sill' not in o.name and 'Door' not in o.name
    if k=='W':
        if o.name.startswith('WU–'):return not any(v in o.name for v in ('Pocket','Door'))
        if o.name.endswith('Pintle saddles and upper cardan pins'):return True
        if any('04   Actuators' in n for n in groups):
            return ' • Retract' in o.name or ' • Trim' in o.name
        return any(('01   Bogie' in n or '02   Telescoping' in n or '03   Sidestay' in n) for n in groups)
    if o.name.startswith('BU–'):return not any(v in o.name for v in ('Pocket','Door'))
    return any('B  Bogie' in n or 'C  Pintle' in n for n in groups)

def prepare(s,k):
    s.name='43   Gear retraction' if k==43 else '44   Landing gear study'
    s.use_fake_user=True
    rig.configure(s,70)
    s.cycles.adaptive_threshold=.012
    s.frame_start=START;s.frame_end=FINISH;s.render.fps=24
    s.render.resolution_x=2560;s.render.resolution_y=1472
    s.render.use_persistent_data=False
    s.render.filepath=f'//Renders/{k} – '
    s.sync_mode='FRAME_DROP'
    if k==43:
        s.render.use_motion_blur=True;s.render.motion_blur_shutter=.324
        s.view_settings.look='AgX - High Contrast'
    else:
        s.render.use_motion_blur=False
        s.view_settings.look='AgX - High Contrast'
        line=collection('44   Shop lighting',s.collection)
        for label,x,w,y,energy in [('Nose wash',3.9,5.3,-5.7,629),('Main truck wash',35.7,10.7,-10.9,1949)]:
            energy*=.79
            area(label,(x,y,1.9),(x,0,1.84),w,energy,line,(.855,.926,1.),3.8)
            area(label+' • underside',(x,-.4,-5.7),(x,0,2.4),w,energy*.32,line,(.744,.877,1),2.72)
            area(label+' • overhead',(x+1,1.2,9.3),(x,0,1.8),w,energy*1.35,line,(1,.928,.83),4.3)
            area(label+' • trailing edge',(x+4.5,-y,4.32),(x,0,1.49),w*.92,energy*1.31,line,(.827,.901,1),1.9)
            area(label+' • rim',(x-5.3,-.6,3.8),(x,0,2.04),w,energy*.7,line,(.876,.955,1),1.8)
    return s

def truck_hull(s,j,cache):
    # Fit the projected geometry at the shutter time, including the end
    # fittings of the angled stay. Crop only to choose the subject.
    focus={3:'N',4:'WB',5:'B',6:'N',8:'B',9:'N'}.get(j,'NWB' if j==1 else 'WB')
    side={4:'L'}.get(j)
    xyz=[]
    for o in s.objects:
        if o.type!='MESH' or o.get('Gear system','?') not in focus:continue
        if side and not o.name.startswith(('TW–'+side,'TB–'+side)):continue
        if o.data not in cache:
            vertices=np.empty((len(o.data.vertices),3),dtype='f')
            o.data.vertices.foreach_get('co',vertices.ravel())
            cache[o.data]=vertices
        a=np.asarray(o.matrix_world,dtype='f')
        xyz.append(cache[o.data]@a[:3,:3].T+a[:3,3])
    return np.concatenate(xyz)

def lenses(s,k):
    camera_group=collection(str(k)+'   Cameras',s.collection)
    outline=air_study.silhouette(s) if k==43 else None
    rows=[];cache={}
    for j,(f,label,eye,aim,focal,roll,ev) in enumerate(SCHEDULE[k],1):
        title=f'{k}.{j:02} • '+label
        if k==44:
            s.frame_set(f)
            outline=truck_hull(s,j,cache)
        cam=air_study.place(s,camera_group,title,f,eye,aim,abs(focal),roll,ev,
              bounds=outline if focal<0 else None,margin=.058)
        cam.data.clip_start=.013
        rows.append(dict(name=label,frame=j,native=f,ev=ev))
    for f in s.animation_data.action.fcurves if hasattr(s.animation_data.action,'fcurves') else []:
        for p in f.keyframe_points:p.interpolation='CONSTANT'
    for layer in s.animation_data.action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for curve in bag.fcurves:
                    for p in curve.keyframe_points:p.interpolation='CONSTANT'
    s.frame_set(1)
    return rows

def handbook(scenes,companion=False):
    import edition
    beginning='''A380    /    LANDING GEAR                                D–AIMK

43    Installed in the aircraft
44    Suspension and folding stays with covers removed
'''
    if companion:beginning+='''
Keep this file with In flight.blend and A380-841.blend.
'''
    beginning+='''
Play with Space or drag the timeline to examine the movement. Press
Numpad 0 to leave the camera view. 44 exposes the gear by removing its
pressurised bays and door mechanisms.
Select a camera in the Outliner and press Ctrl Numpad 0 to use that
angle. The markers change camera automatically during playback.

  1     Unloaded gear down
 41     Nose and body doors open, body trucks start moving aft
 59     Wing doors begin to open as the leading body wheels clear
 99     Wing doors open, four-wheel trucks start to move
201     Wheels housed
241     Doors closed

The 240 intervals at 24 fps give a ten-second demonstration. Read the
timeline backwards for extension. The nose pair swings forward. The
two four-wheel wing trucks turn inward and the two six-wheel body
trucks travel aft. Each wheel assembly uses individual rubber, hub
and brake parts with uncompressed tyres. The ground contact plane of
the parked model does not apply to the suspended wheels.

The movement and unseen structures are fitted visual reconstructions.
Time, extension and door sequencing are illustrative. No aerodynamic
or hydraulic loading is solved.
'''
    for k,s in scenes.items():
        beginning+='\n'+s.name+'\n'
        for p in sorted(s.timeline_markers,key=lambda m:m.frame):
            beginning+=f'  {p.frame:3}     '+p.name.split('•')[-1].strip()+'\n'
    return edition.write('00   LANDING GEAR' if companion else '07   LANDING GEAR',beginning)
