"""From root: scripts/blender -P scripts/lavatories_test.py. LAV_SHOTS=none skips renders."""
from pathlib import Path
import sys,os
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from studio import *
import lavatories as lav
from section import surface,half
import rig
assert not bpy.data.filepath
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
rig.configure(sc,int(os.getenv('LAV_SAMPLES','8')))
allrooms=lav.build()
rs={r.key:r for r in lav.layout()}
assert len(rs)==len(allrooms)==17
bpy.context.view_layer.update()
objects=[o for a in allrooms.values() for o in a]
meshes={o.data for o in objects if o.type=='MESH'}
for m in meshes:assert not m.validate(verbose=True),m.name
ntri=sum(len(m.loop_triangles) for m in meshes)
stats=f'{len(rs)} rooms, {len(objects)} objects, {len(meshes)} linked mesh datablocks, {ntri:,} unique triangles'
print(stats,flush=True)
assert len(objects)<200 and ntri<1100000
bounds=[]
seatfile=ROOT/'qa/seat_layout.txt'
seats={}
if seatfile.exists():
    for line in seatfile.read_text().split('Per-place origin & extents')[-1].splitlines():
        bits=line.split()
        if len(bits)==8 and all('..' in p for p in bits[-3:]):
            seats[bits[0]]=np.array([[float(n) for n in p.split('..')] for p in bits[-3:]]).T
    assert len(seats)==509
    print('Testing against',len(seats),'seat envelopes')
actual_bounds={}
violations=[]
assert {k for k,r in rs.items() if r.access}=={'M2R','U3L'}
assert all(sum(o['component']=='Door' for o in group)==1 for group in allrooms.values())
assert all(i.packed_file for i in bpy.data.images if '/assets/lavatories/' in i.filepath)

for key,room in rs.items():
    stacks=[]
    for o in allrooms[key]:
        if o.type!='MESH':continue
        arr=np.empty(len(o.data.vertices)*3,np.float32)
        o.data.vertices.foreach_get('co',arr)
        mat=np.array(o.matrix_world)
        arr=arr.reshape(-1,3)@mat[:3,:3].T+mat[:3,3]
        assert np.isfinite(arr).all()
        stacks.append(arr)
        # Exact nose/tail and side clearance against barrel loft. Only the upper
        # side rooms can approach it. Test all vertices including hardware.
        if room.side or room.first:
            for x,y,z in np.unique(np.round(arr,5),axis=0):
                if z<8.38 and abs(y)<2.57:continue
                if z<9.43 and abs(y)<1.50:continue
                top=surface(float(x),float(y))-z
                lat=half(float(x),float(z))-abs(y) if abs(y)>1.39 else .5
                if top<.23995 or lat<.22995:violations.append((o.name,round(min(top-.24,lat-.23),4),tuple(round(float(v),3) for v in (x,y,z))))
    pts=np.concatenate(stacks)
    lo,hi=pts.min(0),pts.max(0)
    corners=np.array([room.world(u,v,h) for u in (0,room.w) for v in (0,room.d) for h in (0,room.height)])
    inside=np.all(lo>=corners.min(0)-.00002) and np.all(hi<=corners.max(0)+.00002)
    line=key+'  '+'  '.join(f'{a:.4f}..{b:.4f}' for a,b in zip(lo,hi))
    print(line,'OK' if inside else 'OUTSIDE',flush=True)
    bounds.append(line)
    for k,(a,c) in {**actual_bounds,**seats}.items():
        overlap=np.minimum(c,hi)-np.maximum(a,lo)
        assert not np.all(overlap>.00005),(key,k,overlap)
    actual_bounds[key]=(lo,hi)
    if not inside:violations.append((key,-1,'outside'))
for name in sorted(set(v[0] for v in violations)):
    print('FAIL',min(v for v in violations if v[0]==name),flush=True)
print('Offending vertices / boxes:',len(violations),flush=True)
# Independently removable doors and ceilings must have no contact with fixtures.
from mathutils.bvhtree import BVHTree
for key,group in allrooms.items():
    parts={o['component']:BVHTree.FromPolygons([o.matrix_world@v.co for v in o.data.vertices],[tuple(p.vertices) for p in o.data.polygons]) for o in group if o.type=='MESH'}
    for part in ('Door','Headliner'):
        for name,obj in parts.items():
            if name in ('Vacuum unit','Vanity','Rose vanity','Dressing room','Window sill'):
                assert not parts[part].overlap(obj),(key,part,name)
print('Door and headliner meshes clear of internal fixtures')
sc.world=bpy.data.worlds.new('Studio')
sc.world.node_tree.nodes['Background'].inputs[0].default_value=(.43,.48,.6,1)
sc.world.node_tree.nodes['Background'].inputs[1].default_value=.60
col=collection('Test')
shots={
'first':('U1R',(.515,.12,1.52),(.724,1.95,.968),16,1.26,()),
'locker':('U1R',(.546,1.911,1.47),(.688,.21,1.18),19,1.12,()),
'press':('M2R',(.677,-.763,1.409),(.472,0,1.291),32,1.06,()),
'bay':('U2L',(.402,.103,1.418),(.575,1.259,.898),18,1.07,()),
'rose':('U1R',(1.28,.627,1.48),(.188,1.25,1.144),22,1.33,()),
'bench':('U1L',(.295,.261,1.38),(1.196,1.97,.754),19,1.23,()),
'main':('M1L',(.771,-.917,1.31),(.772,.55,1.005),24,.914,('Portal','Door')),
'compact':('M2R',(.48,-.879,1.175),(.514,.45,.972),22,.78,('Portal','Door')),
'basin':('M3R',(.604,.143,1.456),(1.345,.51,.856),26,1.19,()),
'entry':('M2R',(.93,-1.98,1.17),(.533,0,1.101),29,.72,()),
'window':('U2R',(.547,-.795,1.49),(.635,.635,.929),22,.98,('Portal','Door')),
'aft':('U4R',(.626,-.913,1.42),(.677,.65,1.007),23,.95,('Portal','Door')),
'stair':('M5C',(.55,-.84,1.35),(.49,.53,.953),23,.78,('Portal','Door')),
'spiral':('M5R',(.702,-1.02,1.33),(.76,.38,.988),23,.958,('Portal','Door')),
'upper':('U3L',(.826,-.864,1.261),(.806,.46,1.024),23,.931,('Portal','Door')),
}
def fmt(pt):return '('+', '.join('%.3f'%v for v in pt)+')'
cams=[]
for name,(key,eye,aim,lens,aspect,hide) in shots.items():
    room=rs[key];pos=room.world(*eye);target=room.world(*aim)
    cams.append(f'{name:9s} {key} {fmt(pos)}  {fmt(target)}  {lens}mm   {aspect:.3f}   '+(', '.join(hide) or 'closed'))
    if os.getenv('LAV_SHOTS')!='all' and name not in os.getenv('LAV_SHOTS','first,main,entry,window').split(','):continue
    for o in objects:o.hide_render=o['lavatory']!=key or o['component'] in hide
    lamp=None
    if eye[1]<0:lamp=area('Studio',room.world(.055,-.89,2.01),room.world(.58,.46,.91),1.2,32 if name=='entry' else 7,col,(1,.938,.876))
    sc.camera=rig.camera(col,name,pos,target,lens)
    sc.camera.data.clip_start=.012
    width=int(os.getenv('LAV_WIDTH','760'))
    sc.render.resolution_x=width
    sc.render.resolution_y=round(width/aspect)
    sc.render.filepath=str(ROOT/'qa'/('lavatories_'+name+'.png'))
    bpy.ops.render.render(write_still=True)
    if lamp:lamp.hide_render=True
if not violations:
    (ROOT/'qa/lavatories_bounds.txt').write_text(stats+'\nRoom        X                 Y                Z\n'+'\n'.join(bounds)+'\n\n36 mm sensor, auto fit, clip .012 m. Eye XYZ, target XYZ, lens, aspect, hidden components in isolated view.\n'+'\n'.join(cams)+'\n')
assert not violations
