"""Default workspaces and an embedded scene index. No add-on, driver or startup script."""
from studio import *

def colour(name):
    if name.startswith(('Studio','Views')) or 'Backdrop' in name or name.endswith('Views'):return 'COLOR_08'
    if 'Seats' in name or name.startswith(('Upper','Main • Cabin','Main • Headliners')):return 'COLOR_04'
    if name.startswith(('Flight deck','Flight crew','Cabin','Service','Stairs')):return 'COLOR_03'
    if name.startswith(('Engines','Engine accessories','Landing','Main gear')):return 'COLOR_02'
    if name.startswith(('09 ','Forward','Section 19','Centre')):return 'COLOR_06'
    if name.startswith(('11 ','Tailplane')):return 'COLOR_07'
    return 'COLOR_05'

def handbook(records):
    notes=bpy.data.texts.new('00   START HERE')
    notes.write("""A 3 8 0   /   8 4 1                                D – A I M K
Lufthansa, four-class cabin study                    1 BU = 1 m
──────────────────────────────────────────────────────────────
Open scene 01 for the entire editable aeroplane.
Use the scene menu in the top bar to switch to a display.
LEFT / RIGHT step between camera markers over the viewport.
Numpad 0 switches between Camera View and free orbit.
F12 renders the current view with its own Cycles exposure.
In the Outliner, search a seat number such as 71A, select it
and use Frame Selected (numpad .) to inspect the assembly.

The apron is hidden in Solid view. It appears in renders.
Solid view shows material colours. Use Rendered or F12 for
full glazing, lighting, screen graphics and surface finishes.
The time line is a catalogue of stills. Its markers change
camera. The optional Aircraft controls.blend companion has a
separate demonstration and manual articulation. Seat views.blend
uses frames 1 through 509 for the seated passenger cameras.
Keep both companions next to this master if you move the files.

01 is the master. Most inspection scenes share mesh data with
01. Duplicate or make geometry single-user before sculpting an
alternate version. Sawn edges, ladders, camera backgrounds and
the separated display arrangement belong to their own scenes.
19 and 22 are staged variations. Their linkage travel is an
approximation. Sectional end cheeks represent display cuts.

Coordinates in metres. X increases from nose to tail, Y points
to starboard and Z rises above the ramp. The main and upper
floors are at 5.15 and 7.90 m in the master.
509 passenger positions, plus separate cockpit and crew seats.
First 8 / Business 78 / Premium Economy 52 / Economy 371.

The exterior is traced against the Airbus airport-planning
drawings. The seat map follows Lufthansa's 509-seat layout.
Public documents and photos inform the details. Local sections,
hidden systems, equipment layouts and screen states are visual
reconstructions. Unsuitable for operations, maintenance, flight
simulation performance, or fabrication. Logos identify the
aircraft and belong to their respective owners.

""")
    notes.write('SCENES                                            VIEWS\n')
    for s,entries in sorted(records.items()):
        notes.write(f'{s:<50} {len(entries):3d}\n')
    notes.write(f'\n{sum(map(len,records.values()))} marked views. See text 01 for every camera.\n')
    contents=bpy.data.texts.new('01   CAMERA INDEX')
    contents.write('Choose the scene and type the frame number in the timeline.\n\n')
    for s,entries in sorted(records.items()):
        contents.write(s+'\n')
        for d in entries:contents.write(f"   {d['frame']:03d}    {d['camera']}\n")
        contents.write('\n')
    references=bpy.data.texts.new('02   REFERENCES')
    references.write((ROOT/'SOURCES.md').read_text())
    for f in (notes,contents,references):
        f.use_fake_user=True
        f.cursor_set(0)
    return notes

def prepare(scene,records):
    bpy.context.window.scene=scene
    sheet=handbook(records)
    scene.frame_set(1)
    for s in bpy.data.scenes:
        s.render.filepath='//Renders/'+s.name.replace('   ',' ')+'/'
        s.render.fps=1
        s.render.use_overwrite=False
        s.render.use_placeholder=False
        for c in s.collection.children:
            c.color_tag=colour(c.name)
        s['Display type']='Original assembly' if s==scene else 'Linked exhibition scene'
        s['View index']='Text Editor > 01   CAMERA INDEX'
        s['Unit scale']='m'
        s['Camera count']=len(s.timeline_markers)
    bpy.data.collections['Studio • Apron'].hide_viewport=True
    for name in ['02 • Backdrop','03 • Backdrop']:
        if name in bpy.data.collections:bpy.data.collections[name].hide_viewport=True
    for cam in bpy.data.cameras:
        cam.passepartout_alpha=.96
        cam.display_size=.08
    viewports(scene,sheet)

def viewports(scene,sheet):
    for screen in bpy.data.screens:
        for a in screen.areas:
            if a.type=='TEXT_EDITOR':
                a.spaces.active.text=sheet
                a.spaces.active.show_line_numbers=False
            if a.type!='VIEW_3D':continue
            v=a.spaces.active;d=v.region_3d
            v.clip_start=.016;v.clip_end=1600
            v.lens=52;v.show_region_ui=False
            v.overlay.show_floor=False;v.overlay.show_axis_x=False
            v.overlay.show_axis_y=False;v.overlay.show_axis_z=False
            v.overlay.show_extras=False;v.overlay.show_relationship_lines=False
            v.overlay.show_cursor=False;v.overlay.show_object_origins=False
            v.overlay.show_text=False
            vw=v.shading
            vw.type='SOLID';vw.light='STUDIO';vw.studio_light='paint.sl'
            vw.color_type='MATERIAL';vw.show_specular_highlight=True
            vw.show_object_outline=False;vw.show_shadows=False
            vw.show_cavity=True;vw.cavity_type='BOTH'
            vw.cavity_ridge_factor=.39;vw.cavity_valley_factor=1.1
            vw.curvature_ridge_factor=.41;vw.curvature_valley_factor=.77
            vw.background_type='VIEWPORT';vw.background_color=(.035,.051,.072)
            d.view_rotation=scene.camera.rotation_euler.to_quaternion()
            d.view_location=(35.278,0,6.553);d.view_distance=103.636
            if screen.name.startswith('Layout'):
                v.use_local_camera=False;v.camera=scene.camera
                d.view_perspective='CAMERA';d.view_camera_zoom=20
                d.view_camera_offset=(0,0)
    bpy.context.view_layer.objects.active=None
    for o in bpy.context.selected_objects:o.select_set(False)
    bpy.context.view_layer.update()
