"""Reading surfaces inside the consolidated Blender project."""
from pathlib import Path
import bpy
import json

root=Path(__file__).resolve().parents[1]
def write(name,text):
    doc=bpy.data.texts.get(name) or bpy.data.texts.new(name)
    doc.clear()
    doc.write(text.strip()+'\n')
    doc.use_fake_user=True
    doc.cursor_set(0)
    return doc

def assemble(sc):
    """Replace instructions for the modular files with a scene-by-scene index."""
    for text in list(bpy.data.texts):
        if text.name.startswith('00') and 'START HERE' not in text.name:
            bpy.data.texts.remove(text)
    overview="""A380 ATLAS                                                D–AIMK
Airbus A380-841     /     Lufthansa, four classes     /     1 m per unit
───────────────────────────────────────────────────────────────────────

01   Open the whole aeroplane
     Left or Right Arrow over the viewport changes camera. Use F12 to
     render with the glass, sky, lights, screens and detailed materials.
     Numpad 0 switches between free orbit and camera view. Search the
     Outliner for a seat such as 71A. Numpad . frames the selection.

03   See through the port side of both cabins and the holds.
04   Lift out all three decks.
08   Inspect the frames and pressure shell.
09   Open the wing. For propulsion, visit scenes 10 and 11.
20   Compare three cross sections at full scale.
24   Fly above the clouds. For dusk use 25 and for moonlight use 27.
28   Press Space for the 55-second demonstration. For hand controls, use
     frame 1, select A380   |   Controls and open the Item tab with N.
     Expand Custom Properties. Read 04   MECHANISMS for the full list.
29   Look out from any of the 509 seats. Type a frame from 03   SEATS
     in the timeline. The index also applies to scenes 30, 31 and 32.
33   Press Space for the two-deck walk, or scrub the timeline to look
     around. Scenes 34 to 36 follow the same route with different skies.
37   Play the running engine. Step through its axial section in 38,
     refit the cases in 39 or separate the three rotors in 40. See
     06   TRENT 970 for manual rotation and the eight-second loops.
41   See inside the entire aircraft, from the radar to the tailpipe.
     The near wing and both near-side engines are open.
42   Play the four installed engines. Each contains the three driven
     shafts from scene 37. Change the same controls to vary their speed.

All scenes are in this file. No extra files, scripts or add-ons are
required. Solids use material colours. Cycles shows the final lighting.
Most scenes share data. Make a part single-user before sculpting an
alternative version. Make a copy of the file before major changes.
The inspection cuts and pull-apart models are staged arrangements.
Scenes 01 and 42 use the highest-detail installed engines. Earlier
inspection scenes and the passenger camera rigs retain lighter cores.

Coordinates and layout
───────────────────────────────────────────────────────────────────────
X runs from the nose towards the tail. Y points to starboard and Z rises
from the apron. Main floor Z 5.15 m. Upper floor Z 7.90 m.
8 First, 78 Business, 52 Premium Economy and 371 Economy places, plus
cockpit and crew seating. The preliminary structural drawings, public
airport planning CAD, seat plans and photographic references are listed
in 02   REFERENCES. Internal fittings, equipment layouts, local sections
and kinematics are visual reconstructions. Unsuitable for operations,
maintenance, simulation of flight performance or fabrication.
The airline and manufacturer marks identify the subject and belong
to their respective owners.

SCENE                                                     FRAMES
"""
    if 43 in sc:
        note='''43   Retract all 22 wheels. Scrub backwards to extend them or use
     scene 44 to see the moving gear clear of the aircraft. Details
     and frame numbers are in 07   LANDING GEAR.
'''
        overview=overview.replace('\nAll scenes are in this file.',note+'\nAll scenes are in this file.')
    if 45 in sc:
        note='''45   See the entire aircraft come together. Use Separation on the
     selected Assembly control, or press Space at frame 1. See
     08   EXPLODED VIEW to adjust individual systems.
'''
        overview=overview.replace('\nAll scenes are in this file.',note+'\nAll scenes are in this file.')
    if 47 in sc:
        note='''46   Inspect all 86 complete beds by daylight or use 47 at night.
     Use frames 17–102 to look out from each bed. Find the frame
     numbers and their dimensions in 09   FULL-LENGTH BEDS.
'''
        overview=overview.replace('\nAll scenes are in this file.',note+'\nAll scenes are in this file.')
    if 48 in sc:
        note='''48   Open the engine cowls, wheel bays and tail panels on the
     parked aircraft. Remove the radome and move the weather
     antenna. See 10   WORKSHOP for the individual controls.
'''
        overview=overview.replace('\nAll scenes are in this file.',note+'\nAll scenes are in this file.')
        overview=overview.replace('Scenes 01 and 42 use the highest-detail installed engines. Earlier',
                                  'Scenes 01, 42, 45–48 have the full installed engine cores. Earlier')
        s=sc[48]
        ctrl=s.objects['A380   |   Workshop']
        text="""48   WORKSHOP                                          24 frames/s

Each camera holds for eight seconds. Play the timeline from frame 1
with Space. Every sequence begins fully open, closes after four seconds
and opens again. The aircraft is parked on its loaded tyres.

For a fixed pose, select A380   |   Workshop. Press N in the 3D view.
Open Item, then Custom Properties. Set Play to 0 and adjust each slider.
Use 1 for the open pose and 0 for the closed pose. To turn the weather
array sideways, set Weather antenna to 0.25 or 0.75. Weather tilt moves
it about the horizontal axis. Both return to centre at 0.5 and 1.

The camera moves between areas, so you can set up one pose, then
type another frame from the table below. F12 renders the selected
angle. The detailed cores, all 509 seats and the lower
compartments are present.

The nose cover is shown detached. Its display path is staged. Concealed
mechanisms, door travel, clearances and internal fittings are estimates.
These poses show how the model fits together. They are unsuitable for
aircraft servicing, engineering decisions or operating procedures.
"""
        for grp in json.loads(s['Workshop / channels']).values():
            text+='\n'+grp['title'].upper()+'\n'
            for prop in grp['props']:
                text+=prop+'\n    '+ctrl.id_properties_ui(prop).as_dict()['description']+'\n'
        text+=f'\n{"CAMERAS":<30}  Open   Closed\n'
        for m in sorted(s.timeline_markers,key=lambda m:m.frame):
            text+=f'{m.name:<30} {m.frame:>5}   {m.frame+96:>5}\n'
        write('10   WORKSHOP',text)
    if 49 in sc:
        note='''49   Move all twelve shafts, the access panels and the working
     cabins on one aircraft. Use the two control banks listed
     in 11   COMPLETE RIG. The timeline runs for 75 seconds.
'''
        overview=overview.replace('\nAll scenes are in this file.',note+'\nAll scenes are in this file.')
        overview=overview.replace('01, 42, 45–48','01, 42, 45–49')
        rigged=sc[49];more=rigged.objects['A380   |   Airframe']
        text="""49   COMPLETE RIG                                    24 frames/s

Begin at frame 1. This one aircraft includes all four full engines,
the detailed service assemblies, moving wing surfaces and working
cabins. Play the timeline from the start for the full demonstration.
The final twenty seconds show the nose, wheel bays and tail.

Select a controller in the Outliner and press N over the viewport.
Expand Item, then Custom Properties. For manual control set Play
example to 0 on Controls. It governs both banks.

A380   |   Controls
Shared with scene 28. See 04   MECHANISMS. The fan controls also
turn the detailed LP, IP and HP assemblies on this aircraft.
Fan turns changes all four engines. An individual Fan value adds
turns to one engine. The E1–E4 controls open the front and rear
pairs of panels on each engine.

With High lift extended, the nearest engine covers and body gear
doors stop short of the wing surfaces. Retract High lift for full
access. This is a clearance limit built into the model only.

A380   |   Airframe
The following extra controls apply to scene 49. Set either shaft
speed to zero to decouple that group. The IP and HP values add
independent angular offsets in turns. Relative speeds illustrate
the three separate shafts and opposing directions. These values
do not represent an operating engine. No aircraft logic is simulated.
"""
        for key in more.keys():
            text+='\n'+key+'\n   '+more.id_properties_ui(key).as_dict()['description']+'\n'
        text+='\nCAMERAS\n'
        for m in sorted(rigged.timeline_markers,key=lambda m:m.frame):
            text+=f'{m.frame:>5}   {m.name}\n'
        write('11   COMPLETE RIG',text)
    if 50 in sc:
        note='''50   Follow the aircraft through a 24-second departure. Adjust
     the wing bend, wheel position and flight controls independently.
     See 12   DEPARTURE for the manual settings.
'''
        overview=overview.replace('\nAll scenes are in this file.',note+'\nAll scenes are in this file.')
        overview=overview.replace('01, 42, 45–49','01, 42, 45–50')
        flight=sc[50];ctl=flight.objects['A380   |   Flight']
        text="""50   DEPARTURE                                       24 frames/s

Watch the 22 wheels fold into the aircraft. The leading edge,
flaps and deployed fairings return as the wing takes on its
cruise shape. Look closely at the ailerons, which droop together
as high lift extends while still responding to roll.

For a custom pose, set Play to zero on A380   |   Flight.
Gear travel runs from 0 (unloaded wheels down) to 1 (stowed).
The gear sequence uses the same joints as scene 43. It can be
scrubbed in either direction at any frame of this scene.

At Wing load 1 the illustrative neutral axis rises 2.25 metres
at the tip. Intermediate values bend the ribs, surface panels
and their fittings, with each complete engine moving on a
rigid frame at the supporting section. All shafts remain
concentric in that local frame.

The sequence is an artistic reconstruction. The timings,
control relationships and bending are illustrative. No flight
dynamics, engine operating data or operating procedure is implied.
"""
        for k in ctl.keys():
            text+='\n'+k+'\n   '+ctl.id_properties_ui(k).as_dict()['description']+'\n'
        text+='\nCAMERAS\n'
        for marker in sorted(flight.timeline_markers,key=lambda m:m.frame):
            text+=f'{marker.frame:>5}   {marker.name}\n'
        write('12   DEPARTURE',text)
    for j,s in sc.items():
        overview+=f'{s.name:<56}  {s.frame_end:>6,}\n'
    doc=write('00   START HERE',overview)
    catalog='CAMERA INDEX    /    Select a scene, then a frame on its timeline.\n'
    for k,s in sc.items():
        if 29<=k<=32 or 34<=k<=36:continue
        catalog+='\n'+s.name+'\n'
        for marker in sorted(s.timeline_markers,key=lambda m:m.frame):
            name=marker.camera.name if marker.camera else marker.name
            catalog+=f'   {marker.frame:>4}     {name}\n'
    catalog+='\nFor the 509 seat codes, see 03   SEATS. Walk cues apply to 33–36.'
    write('01   CAMERA INDEX',catalog)
    write('02   REFERENCES',(root/'SOURCES.md').read_text())
    si=json.loads((root/'output/Seat views.json').read_text())
    seats="""SEATED VIEWS   /   509 positions on two decks
29   At the gate      30   Day flight      31   Twilight      32   Night

Type a frame number on the timeline, then F12. The seated eye height
and angle are estimates. The coordinate columns are in metres.

Frame    Seat   Deck        Cabin                          X       Y       Z
"""
    for code,p in sorted(si.items(),key=lambda kv:kv[1]['frame']):
        a,b,c=p['eye']
        seats+=f"{p['frame']:>4}     {code:<6} {p['deck']:<11} {p['cabin']:<21} {a:>7.3f} {b:>7.3f} {c:>7.3f}\n"
    if 'SEAT INDEX' in bpy.data.texts:bpy.data.texts.remove(bpy.data.texts['SEAT INDEX'])
    write('03   SEATS',seats)
    ct=bpy.data.objects['A380   |   Controls']
    mechanism="""28   MOVING PARTS                                      24 frames/s

Press Space for the example. There are 29 camera cuts. Select a frame
from the list below or press Numpad 0 for an uncoupled viewpoint.
For manual use, select A380   |   Controls. Frame 1 starts in neutral.
Press N over the viewport and expand Custom Properties in the Item tab.
Set Play example to zero to adjust the controls at any frame.

The passenger and freight sliders operate banks of doors. Individual
doors have separate controls. M and U identify the deck. L and R refer
to the side of the aircraft. C3 stows upward inside the hold.
Both cowl halves open on each engine. Interior trays and service items
appear at the example seats. Bed motions illustrate a transition within
the available envelopes. Their length is compressed, particularly at
Business bulkheads. Soft goods and nested fittings can overlap.
The poses do not model structural loads, system logic or flight dynamics.

CONTROLS
"""
    for k in ct.keys():
        settings=ct.id_properties_ui(k).as_dict()
        mechanism+='\n'+k+'\n    '+settings.get('description','')+'\n'
    mechanism+='\nFILM CUES\n'
    for m in sorted(sc[28].timeline_markers,key=lambda x:x.frame):
        mechanism+=f'{m.frame:4}   {m.name}\n'
    write('04   MECHANISMS',mechanism)
    write('05   FLIGHT AND CABINS',"""24    Day flight          25    Twilight          26    Stowed gear
27    Night flight        29–32 Seat cameras      33–36 Cabin walk

The wings in flight rise approximately 2.25 m at their tips. This is
an artistic choice. Each engine remains rigid. Wheel hubs and axle
spacing carry over from the parked model. Tyres are round for flight.
The doors covering the wells are removed in 26 to expose the retracted
wheels. The flight scenes use a fixed retracted pose. Turn off Motion
Blur in Render Properties for a sharp view of the fan.

Night flight
───────────────────────────────────────────────────────────────────
Select A380   |   Cabin and flight lighting in scene 27. Press N, open
Item, then Custom Properties. The 19 channels affect the light sources
and corresponding emissive finishes. Most individual lights start off.
Search the Outliner for 71A • Reading, select the light and set its
Dimmer value from zero to one. The Reading channel scales all passengers'
reading lamps. Changes carry through to scenes 32 and 36.
The two units beneath the front stairs are additional night fittings.
The screens illustrate a Boston to Munich flight. The clock, flight data,
moon, cloud banks, star field and lighting below are illustrations.

Cabin walk
───────────────────────────────────────────────────────────────────
This camera travels through both decks in one unbroken shot. The route
uses a nominal eye height of 1.546 m in each aisle and follows the two
staircases. Scrub or play the timeline. For frame numbers see 01   CAMERA
INDEX. For free movement the separate offline viewer supports a keyboard,
mouse and touch. The viewer is optional.
""")
    for screen in bpy.data.screens:
        for a in screen.areas:
            if a.type=='TEXT_EDITOR':
                a.spaces.active.text=doc
                a.spaces.active.show_line_numbers=False
    return doc
