"""Light stage and lenses for the museum model."""
from studio import *
import sys,json,time
from types import SimpleNamespace
def configure(s,samples=12):
    s.render.engine='CYCLES'
    prefs=bpy.context.preferences.addons['cycles'].preferences
    backend=os.environ.get('A380_CYCLES_DEVICE','METAL' if sys.platform=='darwin' else 'OPTIX')
    if os.getenv('A380_CPU')=='1':backend='CPU'
    if backend=='CPU':
        s.cycles.device='CPU'
    else:
        try:
            prefs.compute_device_type=backend
            prefs.get_devices()
            for d in prefs.devices:d.use=d.type==backend
            enabled=[d.name for d in prefs.devices if d.use]
            if not enabled:raise RuntimeError('No '+backend+' device')
            s.cycles.device='GPU'
            print('Cycles',backend,', '.join(enabled),flush=True)
        except Exception as exc:
            if 'A380_CYCLES_DEVICE' in os.environ:raise
            print(exc)
            s.cycles.device='CPU'
    s.cycles.samples=samples
    s.cycles.max_bounces=8
    s.cycles.diffuse_bounces=4
    s.cycles.glossy_bounces=4
    s.cycles.transparent_max_bounces=16
    s.cycles.transmission_bounces=7
    s.cycles.use_denoising=True
    s.cycles.use_adaptive_sampling=True
    s.cycles.adaptive_threshold=.03
    s.cycles.sample_clamp_indirect=7
    s.cycles.use_light_tree=True
    s.view_settings.view_transform='AgX'
    s.view_settings.look='AgX - Medium High Contrast'
    s.view_settings.exposure=.15
    s.render.resolution_percentage=100
    s.render.resolution_x=1480;s.render.resolution_y=904
    s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
    s.render.image_settings.color_depth='8';s.render.image_settings.compression=18
    s.render.film_transparent=False
    s.render.use_file_extension=True
    s.render.use_persistent_data=True
    s.render.fps=24
    s.unit_settings.system='METRIC';s.unit_settings.length_unit='METERS'
    s.render.image_settings.color_management='FOLLOW_SCENE'

def camera(col,name,loc,target,lens=53,w=None,shift=0,roll=0,dx=0):
    data=bpy.data.cameras.new(name);data.lens=lens;data.sensor_width=36
    data.clip_start=.018;data.clip_end=4480;data.display_size=.15
    if w:data.type='ORTHO';data.ortho_scale=w
    data.shift_x=dx;data.shift_y=shift;obj=bpy.data.objects.new(name,data);col.objects.link(obj)
    obj.location=loc
    q=(Vector(target)-Vector(loc)).to_track_quat('-Z','Y')
    if roll:q=q@mathutils.Quaternion((0,0,1),roll)
    obj.rotation_euler=q.to_euler()
    data.passepartout_alpha=1
    return obj

def set_light(s):
    import apron
    apron.build(s)
    
def setup_cameras():
    col=collection('Views • Camera tour')
    shots={}
    def add(key,*a,**kw):shots[key]=camera(col,key,*a,**kw)
    add('Hero',(-35,-106,42),(34,0,8.2),56.2,shift=.026,dx=.061)
    add('Apron',(-90,-67,17),(34,0,8.2),68.8,shift=.018,dx=.15)
    add('Arrival',(-24,-92,12),(34,0,8.2),44.4,shift=.01,dx=.061)
    add('Taxi',(-55,-125,32),(34,0,8.2),68,shift=.024,dx=.066)
    add('Starboard',(-46,83,27),(34,0,8.2),49.8,shift=.019,dx=-.093)
    add('Runway',(-65,-95,6.45),(34,0,9.82),55.7,dx=.117)
    add('Portrait',(-96,-12,6.68),(30,0,8.48),60,dx=.032)
    add('Flight line',(-39,-109,24),(36.1,0,9.10),55.5,dx=.047)
    add('Tail quarter',(105,-76,18.19),(37,1,7.37),40.9,dx=.062)
    add('Approach',(-57,-29,7.596),(18,1,6.162),56,dx=.082)
    add('Port door',(4.513,-7.39,6.48),(6.38,-2.61,6.267),44)
    add('Boarding',(7.334,-1.132,6.576),(6.282,-2.859,6.277),21)
    add('Fuselage',(-15,-35,7.98),(17,-1,6.229),55)
    add('Aerial',(1.622,-87,84.63),(35.2,0,5.01),46.1,shift=.001,dx=.029)
    add('Tracks',(43.47,-29.211,3.535),(40.33,-18.747,5.893),32)
    add('Flight deck',(4.115,.002,7.249),(2.57,0,6.665),17)
    add('Captain',(3.225,-.631,7.15),(2.394,-.46,6.649),17)
    add('Overhead',(3.55,.001,6.66),(3.225,0,7.52),15)
    add('Thrust quadrant',(3.29,-.244,6.908),(2.935,0,6.407),39)
    add('Sidestick',(3.255,-.55,7.018),(2.923,-1.12,6.462),28)
    add('Trent 970',(13.28,-23.32,4),(25.12,-14.69,3.36),43)
    add('Fan',(14.33,-15.86,3.44),(23,-14.65,3.15),35)
    add('Nose gear',(.18,-5.41,1.61),(4.97,0,1.49),39)
    add('Wing gear',(28.52,-12.05,1.94),(33.48,-6.228,1.83),35)
    add('Body gear',(40.87,-9.6,1.83),(36.84,-2.632,1.2),39)
    add('Engine core',(24.10,-25.90,6.11),(26.42,-14.73,3.06),35)
    add('Profile',(36.4,-142,12.05),(36.4,0,12.05),w=79)
    add('Plan',(36.4,0,158),(36.4,0,0),w=110)
    add('Front',(-130,0,12.05),(36,0,12.05),w=85,roll=0)
    add('Radome',(-11.5,-11.2,8.05),(4,-.92,6.45),52)
    add('Flight windows',(-2.5,-5.61,8.355),(2.65,-1.05,7.15),88)
    add('Nose quarter',(-11.7,-23,8.56),(10.1,-.7,6.4),48)
    add('Tail',(83,-32,18.05),(61,0,13.16),47)
    add('Behind',(117,-62,33),(35,-1,8.12),36,dx=.04)
    add('Stairs',(6.63,-.044,6.52),(10.75,.019,8.52),17)
    add('Landing',(11.883,-.181,9.457),(8.126,.04,7.451),17)
    add('Aft stair',(53.742,-1.34,6.66),(55.885,-.761,6.91),16)
    add('Aft landing',(53.675,1.091,9.226),(55.844,.845,8.18),17)
    add('First',(12.89,-1.27,9.35),(13.87,-2.12,8.664),24)
    add('Saloon',(16.52,-1.326,9.398),(12.441,-.692,8.973),17.5)
    add('Suite',(14.003,-1.82,9.12),(12.88,-2.205,8.67),31)
    add('Business',(24.211,-.975,9.38),(25.74,-1.295,8.73),21)
    add('Business aisle',(33.5,.95,9.369),(26,.799,9.067),22)
    add('Premium',(9.502,-1.50,6.66),(10.632,-1.60,5.904),21)
    add('Premium aisle',(14.161,1.541,6.683),(10.61,1.17,6.191),21)
    add('Economy',(19.744,-1.284,6.58),(20.79,-2.14,6.006),21)
    add('Economy aisle',(27.04,-1.32,6.57),(24.50,-1.5,6.294),21)
    add('Main panorama',(20.634,1.327,6.57),(29.239,.922,6.34),20)
    add('Rear cabin',(49.69,-1.276,9.39),(52.5,-1.164,8.904),20)
    add('First window',(15.498,-1.445,8.964),(14.6,-2.59,8.85),24)
    add('Entrance',(6.8,-2.34,6.609),(6.978,.34,6.399),17)
    add('First washroom',(11.420,1.365,9.420),(9.590,1.574,8.868),14.35)
    add('Vanity',(10.913,2.130,9.380),(10.290,1.038,9.044),20)
    add('Standard lavatory',(33.686,.877,6.606),(32.945,.510,6.006),22)
    add('Accessible',(31.333,1.783,6.559),(31.538,1.020,6.441),27)
    add('Coffee',(18.535,-.404,9.42),(19.035,-1.926,9.397),31)
    add('Ovens',(18.824,-.36,9.378),(18.032,-.12,9.176),19)
    add('Carts',(18.02,1.076,6.06),(18.42,2.226,5.982),26)
    add('Cabin bags',(28.58,-1.417,6.755),(28.754,-2.371,7.161),19)
    add('Cabin lights',(34.193,.927,9.18),(33.59,1.711,9.565),21)
    add('Ladder',(20.776,-.344,4.159),(18.533,.134,4.026),16)
    add('Bunk',(20.958,-.566,4.422),(20.42,.769,4.385),21)
    add('Crew rest',(19.784,-.248,4.165),(22.35,.123,3.976),15)
    add('LD3',(12.64,-1.167,4.104),(9.592,.56,3.966),16)
    add('Pallet',(48.991,-.873,4.332),(45.57,.356,3.913),20)
    add('Baggage',(49.72,-.422,4.728),(51.823,.1,4.021),18)
    add('Jumpseats',(20.884,-.91,9.38),(19.773,-2.054,8.895),18)
    add('Welcome',(10.527,.00,9.12),(12.176,0,9.164),16.7)
    add('Seat 71A',(28.859,-2.574,6.321),(27.832,-2.833,6.167),24)
    add('First entrance',(11.928,-1.207,9.341),(14.827,-.629,8.915),19)
    add('Aisle 64',(23.404,-1.323,6.6),(20.33,-.638,6.217),20)
    add('Aisle 84',(40.628,-1.313,6.718),(42.999,-.46,6.3),21)
    for key in ['Jumpseats','Welcome','First entrance','Seat 71A','Aisle 64','Aisle 84','Coffee','Ovens','Carts','Cabin bags','Cabin lights','First','Saloon','Suite','Business','Business aisle','Premium','Premium aisle','Economy','Economy aisle','Main panorama','Rear cabin','First window','Entrance','Stairs','Landing','Aft stair','Aft landing']:
        shots[key]['exposure']=1.74
    for key in ['Wing gear','Body gear','Nose gear']:shots[key]['exposure']=1.025
    shots['Boarding']['exposure']=1.49
    add('Pilot berth',(4.91,.488,6.977),(5.044,1.71,6.274),17)
    add('Crown berth',(4.914,-.916,8.443),(4.908,.351,8.226),16.7)
    add('Pilot lavatory',(5.218,-.551,7.234),(4.848,-1.378,6.608),14.7)
    add('Observer seats',(2.895,.11,7.199),(4.914,.091,6.828),15.5)
    add('Flight corridor',(4.496,-.039,7.191),(5.471,.036,6.957),16)
    return shots

def render(s,cam,name,width=1280,height=0,samples=12,exposure=.15):
    s.camera=cam
    s.render.resolution_x=width;s.render.resolution_y=height or round(width*.575)
    if os.getenv('A380_CPU')=='1':s.cycles.device='CPU'
    s.cycles.samples=samples;s.view_settings.exposure=cam.get("exposure",exposure)
    s.render.filepath=str(name)
    bpy.ops.render.render(write_still=True)
    print('Rendered',name,flush=True)

