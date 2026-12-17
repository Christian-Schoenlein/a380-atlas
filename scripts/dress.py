"""Add the exact-length sleeping studies to a self-contained Atlas file."""
from pathlib import Path
import math,sys,os,json
import bpy
import numpy as np
from mathutils import Vector
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'scripts'),str(root/'src')];os.chdir(root)
import presentation,edition,rig,berths,sleeping,turndown
from turndown_test import audit
from studio import collection

d=bpy.data;ctx=bpy.context
sc={int(s.name[:2]):s for s in d.scenes}
assert 46 not in sc and 45 in sc and len(sc)==45
assert not d.libraries[:]
a=sc[1]
sc[46],beds,sets,parts=turndown.standalone(a)
sc[47]=bpy.data.scenes.new('47   After lights out • Upper deck')
sc[47].use_fake_user=True
sc[47].world=sc[27].world
sc[47].collection.children.link(sets[-1])
night={}
for c in sets[:2]:
    nc=collection('47   '+c.name[5:],sc[47].collection)
    for o in c.objects:
        q=o.copy();q.name=o.name+' • Lights out'
        nc.objects.link(q)
        ix=next(i for i,slot in enumerate(q.material_slots)if slot.material==turndown.seats.M['screen'])
        q.material_slots[ix].link='OBJECT';q.material_slots[ix].material=turndown.seats.M['asleep']
        night[q['seat_id']]=q

def installation(k,base,new):
    s=sc[k]
    rig.configure(s,80)
    s.cycles.adaptive_threshold=.012
    s.render.use_persistent_data=False
    s.render.resolution_x=3840;s.render.resolution_y=2208
    s['Aircraft']='A380-841 / Lufthansa / 509 places'
    s['Units']='One metre per Blender unit'
    s['First Class']='8 beds, 2.07 metres along centre and 0.8 metres wide'
    s['Business']='78 beds, 1.98 metres along the inclined centreline in plan'
    ctx.window.scene=base;base.frame_set(1)
    removed=set()
    def build(src,dst):
        for c in src.children:
            unwanted=[o for o in c.all_objects if o.type=='CAMERA' or turndown.remove(o,beds,parts)]
            if not unwanted:
                dst.children.link(c)
            elif len(unwanted)==len(c.all_objects):
                removed.update(o.name for o in unwanted if o.type=='MESH')
            else:
                branch=collection(f'{k}   '+c.name[:52],dst)
                branch.color_tag=c.color_tag
                branch.hide_render=c.hide_render;branch.hide_viewport=c.hide_viewport
                build(c,branch)
        for o in src.objects:
            if o.type=='CAMERA':continue
            if turndown.remove(o,beds,parts):removed.add(o.name)
            else:dst.objects.link(o)
    build(base.collection,s.collection)
    ctx.window.scene=s
    ctx.view_layer.update()
    assert len(removed)==86*2+12+2,(k,len(removed),sorted(removed)[:5])
    assert len([o for o in s.objects if 'seat_id' in o])==509
    if k==47:
        dark=s.objects['A380   |   Cabin and flight lighting']
        for q in ctx.selected_objects:q.select_set(False)
        dark.select_set(True);ctx.view_layer.objects.active=dark
    view=sleeping.views(s,occupants=True)
    print(s.name,len(s.objects),'objects',len(view),'shots. Replaced',len(removed),'day fittings.',flush=True)
    stats=audit(s,new,strict=False,dest=os.getenv('BED_REPORT','qa/bed-check')+str(k)+'.json')
    return stats['contacts']
problems=[]
for k,bs,places in [(46,a,beds),(47,sc[27],night)]:
    problems.extend(installation(k,bs,places))

def handbook():
    txt="""46–47   LONG-HAUL SLEEPING ARRANGEMENT                  Metres
──────────────────────────────────────────────────────────────
46   Daylight, made-up beds in the complete parked aircraft.
47   Airborne after dark. Screens at the 86 beds are switched
     off. The lighting controller is shared with scene 27.

Frames 1–16 provide an overview. Frames 17–102 are the views
from the pillows. Each uses an estimated resting eye position.
Choose the same frame in the other scene to change lighting.

The flight deck, both passenger floors, holds, stairs and service
rooms all remain fitted. Each made-up bed carries the original
seat ID plus Foot and Head coordinates. Their direct distance is
the stated bed length at full scale. Measure the sheet, not the
shorter duvet, which has been turned back to expose the pillow.

F    8 suites, with a 2.07 × 0.80 m sleeping surface.
H   52 parallel Business beds in the window pairs.
V   26 Business beds splayed in the centre pairs.
     Both Business patterns place a footwell beside the head
     of the passenger ahead, for a 1.98 m sleeping centreline.

Mattress contours, shell parts, row offsets and reduced depth
of the second Business wardrobe are reconstructed. The aisle
and window positions match this geometry. The moving recliners
in 28 illustrate a shorter stroke within the upright study.
The two furnished sleeping layouts are independent static poses.

Frame   ID     Pair         Foot  X      Y        Head  X      Y
"""
    for f,b in enumerate(berths.plan(),17):
        (x,y,z),(u,v,w)=b.spine()
        txt+=f'{f:>4}    {b.station:<7}{b.pair:<8} {x:9.3f} {y:7.3f}      {u:9.3f} {v:7.3f}\n'
    edition.write('09   FULL-LENGTH BEDS',txt)
handbook()
ctx.window.scene=a;a.frame_set(1)
doc=edition.assemble(sc)
presentation.viewports(a,doc)
if os.getenv('SLEEP_FILE'):
    if os.getenv('ALLOW_CONTACTS')!='1':assert not problems,(len(problems),problems[:5])
    dst=(root/os.environ['SLEEP_FILE'])
    ctx.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(dst),compress=True,relative_remap=False)
    print('Saved',dst,dst.stat().st_size,flush=True)
elif problems:print('Inspection only',len(problems),'pairs to review',flush=True)
