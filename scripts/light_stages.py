"""Read the actual render stages, lamps, material finishes and exposures in Blender."""
import bpy,math,os,sys,json,hashlib
from pathlib import Path
from mathutils import Vector
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'build/photometry'
OUT.mkdir(exist_ok=True,parents=True)
os.chdir(ROOT)

def lamp(ob):
    d=ob.data
    matrix=ob.matrix_world
    q=matrix.to_quaternion()
    rec=dict(type=d.type,p=list(matrix.translation),z=list(q@Vector((0,0,1))),x=list(q@Vector((1,0,0))),y=list(q@Vector((0,1,0))),power=d.energy,rgb=list(d.color))
    if d.type=='AREA':
        rec.update(size=d.size,height=d.size_y if d.shape in ['RECTANGLE','ELLIPSE'] else d.size,shape=d.shape,spread=d.spread)
    elif d.type=='SUN':rec.update(angle=d.angle)
    else:
        rec.update(radius=d.shadow_soft_size)
        if d.type=='SPOT':
            rec.update(cone=d.spot_size,edge=d.spot_blend)
    return rec

def worlds(w):
    rec=dict(name=w.name)
    if not w.node_tree:
        rec['rgb']=list(w.color)
        return rec
    for node in w.node_tree.nodes:
        if node.type=='TEX_ENVIRONMENT':
            im=node.image
            rec['image']=im.name
            if im.packed_file:
                source=im.packed_file.data
                key=hashlib.sha256(source).hexdigest()
                rec['sha256']=key
                fname=OUT/(key[:16]+Path(im.filepath).suffix)
                if not fname.exists():fname.write_bytes(source)
                rec['file']=fname.name
        if node.type=='MAPPING':rec['r']=list(node.inputs.get('Rotation').default_value)
        if node.type=='BACKGROUND':
            if node.inputs[0].is_linked:rec['strength']=node.inputs[1].default_value
            else:
                rec['rgb']=[t*node.inputs[1].default_value for t in node.inputs[0].default_value[:3]]
    return rec

def swatches():
    src={}
    for m in bpy.data.materials:
        if not m.node_tree:continue
        nodes=m.node_tree.nodes
        b=next((k for k in nodes if k.type=='BSDF_PRINCIPLED'),None)
        if not b:continue
        i=b.inputs
        keys=['Metallic','Roughness','Coat Weight','Coat Roughness','Emission Strength','IOR','Sheen Weight','Sheen Roughness','Specular IOR Level','Anisotropic']
        rec={k:i[k].default_value for k in keys if k in i}
        rec['base']=list(m.diffuse_color)
        for k in ('Base Color','Emission Color'):
            rec[k]=list(i[k].default_value)[:3]
        for n in nodes:
            if n.type=='BUMP':rec['bump']=[n.inputs[k].default_value for k in ('Strength','Distance')]
            if n.type=='TEX_NOISE':rec['noise']=[n.inputs[k].default_value for k in ('Scale','Detail','Roughness')]
            if n.type=='MATH' and n.operation=='MULTIPLY_ADD' and any(a.type=='BSDF_TRANSPARENT' for a in nodes):rec['glass']=n.inputs[2].default_value
            if n.type=='LAYER_WEIGHT':rec['facing']=n.inputs['Blend'].default_value
            if n.type=='TEX_IMAGE':rec['image']=n.image.name
        src[m.name]=rec
    return src

def on_stage(s):
    light={}
    sets=[]
    def visit(c):
        if c.hide_render:return
        for o in c.objects:
            if o.hide_render: continue
            if o.type=='LIGHT':
                light[o.name]=lamp(o)
            if o.type=='MESH' and (o.name.startswith('Seamless') or o.name.startswith('Floor • cool grey') or o.name.startswith('Cast slab grid')):
                sets.append([o.name,min((o.matrix_world@Vector(v)).z for v in o.bound_box),o.data.materials[0].name])
        for sub in c.children:visit(sub)
    visit(s.collection)
    return light,sets

config={'stages':{},'sky':{w.name:worlds(w) for w in bpy.data.worlds if w.users},'lamps':{}}
for sc in sorted(bpy.data.scenes,key=lambda x:x.name):
    # Blender leaves the world matrices of inactive exhibits uninitialised.
    # Evaluate each dependency graph, including parent transforms and drivers.
    no=sc.name[:2]
    bpy.context.window.scene=sc
    sc.frame_set(1)
    bpy.context.view_layer.update()
    lights,sets=on_stage(sc)
    assert all(any(o['p']) for o in lights.values() if o['type']=='AREA'),sc.name
    arr=[]
    for n,item in lights.items():
        key=n
        if n in config['lamps'] and config['lamps'][n]!=item:key=n+'.'+no
        config['lamps'][key]=item
        arr.append(key)
    cams={str(k.frame):dict(eye=list(k.camera.matrix_world.translation),ev=k.camera.get('exposure',.15),name=k.camera.name) for k in sc.timeline_markers if k.camera}
    config['stages'][no]=dict(world=sc.world.name,stage=sets,lights=arr,name=sc.name,look=sc.view_settings.look,transform=sc.view_settings.view_transform,cameras=cams)
    print(no,sc.world.name,len(lights),sets[:1],flush=True)
(OUT/'stages.json').write_text(json.dumps(config,ensure_ascii=False))
(OUT/'swatches.json').write_text(json.dumps(swatches(),ensure_ascii=False))
print(len(config['stages']),len(config['lamps']),len(config['sky']),'stages, lamps, skies')
