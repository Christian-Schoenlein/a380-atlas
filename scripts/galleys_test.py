"""From root, scripts/blender -P scripts/galleys_test.py
GALLEY_SHOTS=... comma-separated GM/GU codes (omit G), or none.
"""
import bpy,sys,os
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
from studio import *
import galleys as g, rig
from section import half,surface
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
paint()
gal=g.build()
bpy.context.view_layer.update()
objects=list(gal.all_objects)
unique=set(o.data for o in objects)
for data in unique:assert not data.validate(verbose=True),data.name
print('GALLEYS',len(objects),'objects',len(unique),'meshes',sum(len(m.loop_triangles) for m in unique),'unique triangles',sum(len(o.data.loop_triangles) for o in objects),'placed',flush=True)
rows={r[0]:r for r in g.PLAN}
bad=[]
# Direct section checks at every vertex, plus intermediate points along
# monument edges to catch any interference between stations on curved walls.
def geometry(o):
    v=np.empty(len(o.data.vertices)*3,np.float32)
    o.data.vertices.foreach_get('co',v)
    m=np.asarray(o.matrix_world)
    return v.reshape(-1,3)@m[:3,:3].T+m[:3,3]
@lru_cache(120000)
def breadth(x,z):
    return half(x,z)-.23
@lru_cache(120000)
def roof(x,t):
    return surface(x,t,True)-.24
for name,row in rows.items():
    _,a,e,face,y,codes,carts=row
    f=7.9 if name.startswith('U') else 5.15
    parts=[o for o in objects if o['galley']==name]
    bounds=[]
    mind=99.
    for o in parts:
        v=geometry(o)
        if 'Fitted monument' in o.name:
            edges=np.empty(len(o.data.edges)*2,np.int32)
            o.data.edges.foreach_get('vertices',edges)
            left,right=v[edges.reshape(-1,2)].transpose(1,0,2)
            v=np.vstack([v]+[left*k+right*(1-k) for k in (.25,.5,.75)])
        x,t,z=v.T
        bounds.extend([v.min(0),v.max(0)])
        check=[x.min()-a,e-x.max(),z.min()-f,f+2.36-z.max()]
        if face in '-+':
            check.append(y-abs(t).max())
        else:
            sign=-1 if face=='P' else 1
            check.append((sign*t-np.where((name=='U41')&(x>55.11),1.72,y)).min())
        gaps=np.minimum(np.fromiter(map(breadth,x,z),float)-abs(t),
                        np.fromiter(map(roof,x,t),float)-z)
        check.append(gaps.min())
        mind=min(mind,gaps.min())
        if gaps.min()<.0001:print('HULL',o.name,v[gaps.argmin()],gaps.min())
        if min(check)<-.00001:bad.append((o.name, min(check)))
    print(name,len(parts),np.min(bounds,0).round(4),np.max(bounds,0).round(4),'reserve',round(mind,4) if mind<99 else 'centre',flush=True)
assert not bad,bad
assert len(objects)<300 and sum(len(m.loop_triangles) for m in unique)<1_200_000
print('Verified all footprints',flush=True)
scene.world=bpy.data.worlds.new('Kitchen stage')
scene.world.use_nodes=True
bg=scene.world.node_tree.nodes.get('Background')
bg.inputs[0].default_value=(.51,.59,.73,1)
bg.inputs[1].default_value=.54
scene.render.engine='CYCLES'
scene.cycles.max_bounces=5
scene.cycles.use_denoising=True
scene.view_settings.view_transform='AgX'
scene.view_settings.look='AgX - Medium High Contrast'
scene.render.resolution_percentage=100
col=collection('QA')
floor=Batch()
floor.box((0,0,-.021),(15,15,.04),mat('QA grey','55555a',.49))
stage=floor.finish('QA floor',col)
shots={'M11':((.54,-2.74,1.56),(0,.21,1.131),39,1),
       'U11':((-.61,-1.62,1.58),(.04,.244,1.539),35,1.53),
       'U12':((.5,-1.29,1.52),(0,.232,1.497),40,1.29),
       'U41':((-.94,-2.42,1.52),(-.04,.265,1.094),39,.85),
       'M13':((-.44,-1.14,.91),(-.04,.172,.832),36,1.37)}
for name in os.environ.get('GALLEY_SHOTS','M11,U11,U12,U41,M13').split(','):
    if name=='none':break
    for o in objects:o.hide_render=o['galley']!=name
    origin,theta,w=g.frame_for(rows[name])
    def at(xyz):return origin+Matrix.Rotation(theta,3,'Z')@Vector(xyz)
    stage.location=origin
    lights=[]
    for offset,energy,size,rgb,depth in [((-.8,-1.48,2.73),86,2,(1,.95,.89),.81),
            ((1.85,-1.06,1.79),58,.74,(.87,.91,1),2.02),((0,-.41,2.4),39,1.68,(1,.95,.9),.21)]:
        lights.append(area('QA softbox',at(offset),at((0,.15,1.1)),size,energy,col,rgb,depth))
    pos,focus,lens,aspect=shots.get(name,shots['M11'])
    cam=rig.camera(col,'QA '+name,at(pos),at(focus),lens)
    width=int(os.environ.get('GALLEY_WIDTH','1080'))
    samples=int(os.environ.get('GALLEY_SAMPLES','8'))
    rig.render(scene,cam,root/'qa'/('galleys_'+name+'.png'),width,round(width/aspect),samples,.25)
    for o in lights:bpy.data.objects.remove(o,do_unlink=True)
