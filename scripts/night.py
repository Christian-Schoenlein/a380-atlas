"""Build the overnight variant. Carry geometry by linking physical assemblies."""
import bpy,sys,os,json,math
from pathlib import Path
from mathutils import Vector
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
os.chdir(root)
import studio,rig,air_study
import overnight as dark

bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.name='A380 • Night flight'
s.unit_settings.system='METRIC'
s.render.filepath='//Night/'
rig.configure(s,112)
s.render.resolution_x=2560;s.render.resolution_y=1472
s.render.use_motion_blur=True;s.render.motion_blur_shutter=.45
s.view_settings.look='AgX - Medium High Contrast'
original=(root/'output/In flight.blend').resolve()
output=(root/os.getenv('NIGHT_FILE','output/Night flight.blend')).resolve()
with bpy.data.libraries.load(str(original),link=True) as (available,linked):
    assert set(dark.ROOTS)<=set(available.collections),set(dark.ROOTS)-set(available.collections)
    linked.collections=list(dark.ROOTS)
master=dark.console()
source=dark.clone(linked.collections)
dark.equip(source)
dark.external(source)
print('Fixtures and practical lamps fitted',flush=True)
bpy.context.view_layer.update()
co=air_study.silhouette(s)
positions=studio.collection('07    Night cameras')
window=air_study.window
shots=[
    ('Moonlight',(-54,-104,24),(35,0,9),-1,-.078,2.13),
    ('Atlantic crossing',(106,62,21),(32,0,8),-1,.086,2.04),
    ('Navigation lights',(-85,4,9),(31,0,7.64),-1,-.08,2.14),
    ('Late departure',(-3.625,-46.5,4.36),(16.76,-.8,6.037),41,.126,2.12),
    ('Logo light',(45,-20,17),(64.8,-1.4,15.72),38,.11,1.52),
    ('Port side',*window(29.1315,-1,False,-.438,.023,29),2.52),
    ('Upper window',*window(26.4899,-1,True,.451,.277,24),2.39),
    ('Flight deck',(4.115,.002,7.249),(2.57,0,6.665),17,0,2.18),
    ('Captain',(3.225,-.631,7.15),(2.394,-.46,6.649),17,0,2.14),
    ('Crown lighting',(3.55,.001,6.66),(3.225,0,7.52),15,0,2.16),
    ('First Class',(12.89,-1.27,9.35),(13.87,-2.12,8.664),24,0,2.81),
    ('Flowers',(13.73,-.34,9.13),(12.71,-.141,8.785),25,0,2.16),
    ('Night map',(13.915,-2.076,9.041),(12.76,-2.295,8.815),25,0,2.43),
    ('Service',(18.72,-1.188,9.415),(17.089,-.175,8.87),20,0,2.16),
    ('Business Class',(23.84,-.975,9.38),(25.74,-1.295,8.73),24,0,2.79),
    ('Business aisle',(30.05,-1.13,9.41),(24.14,-1.23,9.078),24,0,2.78),
    ('Reading chair',(24.156,-1.034,9.362),(25.172,-2.242,8.866),26,0,2.63),
    ('Upper Economy',(49.841,-1.346,9.49),(52.35,-1.736,8.894),22,0,2.94),
    ('Rear stair',(54.94,1.15,9.273),(56.52,.23,7.604),18,0,2.56),
    ('Main deck',(27.04,-1.32,6.50),(24.50,-1.65,6.164),27,0,2.91),
    ('Seat 71A',(28.774,-2.39,6.392),(29.021,-2.943,5.984),22,0,2.96),
    ('Seatback map',(29.613,-2.872,6.304),(29.224,-2.967,6.157),17.5,0,2.33),
    ('Premium Economy',(9.502,-1.50,6.66),(10.632,-1.60,5.904),21,0,3.11),
    ('Under the staircase',(10.991,-1.256,6.543),(10.136,-.127,6.786),19,0,2.62),
    ('Forward stairs',(6.313,-1.711,6.706),(8.64,-.183,7.084),18,0,2.65),
    ('Leading edge',(9.223,-27.5,13.66),(29.441,-14.655,4.96),32,-.22,2.43),
]
for j,(label,eye,aim,lens,roll,ev) in enumerate(shots,1):
    air_study.place(s,positions,f'Night {j:02} • '+label,j,eye,aim,abs(lens),roll,ev,co if lens<0 else None)
s.frame_start=1;s.frame_end=len(shots)
s.frame_set(1);bpy.context.view_layer.update()
master.select_set(True);bpy.context.view_layer.objects.active=master
doc=bpy.data.texts.new('00   NIGHT FLIGHT')
doc.write("""A 3 8 0   /   8 4 1                                D – A I M K
NIGHT FLIGHT

Keep In flight.blend and A380-841.blend beside this file.
The aircraft, gear and control surfaces are linked from them.
Left or Right Arrow changes viewpoint. F12 renders the current view.
The lights are visible in Cycles. The initial viewport shows solid colours.

Use Object Properties → Custom Properties on the selected lighting control.
The 19 controls affect fixtures and emissive surfaces at once.
Search the Outliner for any place, for example '71A • Reading'. Set that
light's Dimmer property to a value from 0 to 1. Its lens follows the light.
The global Reading slider scales all individual lights together.

All fixtures, light levels, flight displays and target locations are artistic
estimates. The star field and weather are original procedural illustrations.
The route and clock are a static illustration of Boston to Munich. The map
uses public-domain vector coastline data from Natural Earth.

CAMERAS
""")
for j,rec in enumerate(shots,1):doc.write(f'{j:02d}   {rec[0]}\n')
for screen in bpy.data.screens:
    for area in screen.areas:
        a=area.spaces.active
        if area.type=='TEXT_EDITOR':a.text=doc;a.show_line_numbers=False
        if area.type!='VIEW_3D':continue
        a.shading.type='SOLID';a.shading.color_type='MATERIAL';a.shading.light='STUDIO'
        a.shading.studio_light='paint.sl';a.shading.show_cavity=True;a.shading.cavity_type='BOTH'
        a.shading.show_object_outline=False
        a.overlay.show_overlays=False
        a.clip_start=.009;a.clip_end=1600
        a.camera=s.camera;a.use_local_camera=False
        a.region_3d.view_perspective='CAMERA'
        a.region_3d.view_camera_zoom=13.
        a.region_3d.view_rotation=s.camera.rotation_euler.to_quaternion()
        a.region_3d.view_location=(35,0,8)
        a.region_3d.view_distance=64
if os.getenv('NIGHT_SAVE','1')=='1':
    for lib in bpy.data.libraries:
        if not lib.parent:lib.filepath='//'+os.path.relpath(Path(bpy.path.abspath(lib.filepath)).resolve(),output.parent)
        print('Library',lib.filepath,'parent',lib.parent,flush=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(output),relative_remap=False,compress=True)
    print('SAVED',output,len(s.objects),'objects',output.stat().st_size,'bytes',flush=True)
