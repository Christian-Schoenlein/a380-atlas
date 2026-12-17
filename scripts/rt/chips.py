"""Calibrate the optical response of every finish independently of any camera.

Each row is a material. Each column has a real, tilted face, under a uniform
white sky. The three channels test black, half and full reflectance at once.
All secondary paths see only the sky. No aircraft image is sampled.
"""
from pathlib import Path
import math,sys,os,json
import bpy
import numpy as np
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'src'))
from rig import configure
data=root/'build/photometry'
names=json.loads((root/'qa/coatings/names.json').read_text())
swatches=json.loads((data/'swatches.json').read_text())
# Concrete uses a procedural node tree, so it has no mesh swatch. Match
# src/apron.py, including the neutral striping and expansion joints.
paving='--pavement' in sys.argv
if paving:
    panels=[(.67,.077),(.60,.04),(.64,.04),(.81,0.),(.73,.03)]
    names={str(i):[str(i)] for i,_ in enumerate(panels)}
    swatches={str(i):{'Roughness':r,'Metallic':m} for i,(r,m) in enumerate(panels)}
count=len(names)
columns=80
nx,ny=5,3
w,h=columns*nx,count*ny
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
configure(scene,int(os.environ.get('CHIP_SAMPLES',256)))
scene.cycles.use_adaptive_sampling=False
scene.cycles.use_denoising=False
scene.cycles.max_bounces=2
scene.cycles.sample_clamp_indirect=0
scene.cycles.sample_clamp_direct=0
scene.cycles.filter_width=.6
scene.render.film_transparent=False
scene.render.resolution_x=w
scene.render.resolution_y=h
scene.render.resolution_percentage=100
scene.render.image_settings.media_type='MULTI_LAYER_IMAGE'
scene.render.image_settings.file_format='OPEN_EXR_MULTILAYER'
scene.render.image_settings.color_depth='32'
scene.render.image_settings.exr_codec='ZIP'
layer=scene.view_layers[0]
for field in ('diffuse_direct','diffuse_indirect','diffuse_color','glossy_direct','glossy_indirect','glossy_color','normal','material_index'):
    setattr(layer,'use_pass_'+field,True)
world=bpy.data.worlds.new('Unit illumination')
world.use_nodes=True
world.node_tree.nodes.get('Background').inputs[0].default_value=(1,1,1,1)
scene.world=world
data_camera=bpy.data.cameras.new('Orthographic')
data_camera.type='ORTHO'
data_camera.ortho_scale=max(w,h)
data_camera.clip_start=.1;data_camera.clip_end=2048
cam=bpy.data.objects.new('Parallel rays',data_camera)
scene.collection.objects.link(cam)
cam.location=(w*.5,h*.5,900.)
scene.camera=cam
verts=[];faces=[]
for y in range(count):
    for x in range(columns):
        index=len(verts)
        dot=(x+.5)/columns
        depth=.5*nx*math.sqrt(1.-dot*dot)/dot
        y1=h-ny*(y+1)
        verts.extend(((x*nx,y1,-depth),((x+1)*nx,y1,depth),
                      ((x+1)*nx,y1+ny,depth),(x*nx,y1+ny,-depth)))
        faces.append((index,index+1,index+2,index+3))
mesh=bpy.data.meshes.new('Reflectance standards')
mesh.from_pydata(verts,[],faces)
obj=bpy.data.objects.new('Reflectance standards',mesh)
scene.collection.objects.link(obj)
for field in ('diffuse','glossy','shadow','transmission','volume_scatter'):
    setattr(obj,'visible_'+field,False)
for y in range(count):
    row=swatches[names[str(y)][0]]
    material=bpy.data.materials.new(str(y+1))
    material.use_nodes=True
    material.pass_index=y+1
    shader=material.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value=(0,.5,1.,1.)
    for field in ('Roughness','Metallic','IOR','Specular IOR Level','Sheen Weight','Sheen Roughness','Coat Weight','Coat Roughness'):
        if field in row:shader.inputs[field].default_value=row[field]
    mesh.materials.append(material)
mesh.polygons.foreach_set('material_index',np.repeat(np.arange(count,dtype='i'),columns))
mesh.update()
dest=root/'build/rt-chips'
dest.mkdir(exist_ok=True,parents=True)
scene.render.filepath=str(dest/('pavement.exr' if paving else 'standards.exr'))
print('Calibration',columns,'incidence angles',count,'materials',w,h,flush=True)
bpy.ops.render.render(write_still=True)
