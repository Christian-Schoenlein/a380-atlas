"""Radiance and angular reflection transport for the two fixed studio sets.
scripts/blender 'output/A380 Atlas/A380.blend' -P scripts/plinth_light.py
"""
from pathlib import Path
import math
import base64
import sys
import bpy
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'qa' / 'plinth-light' / 'bakes'
OUT.mkdir(exist_ok=True, parents=True)
sys.path.insert(0,str(ROOT/'src'))
import rig


def bake(scene):
    key = scene.name[:2]
    bpy.context.window.scene = scene
    scene.frame_set(1)
    scene.timeline_markers.clear()
    rig.configure(scene,64)
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.max_bounces = 5
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.render.use_persistent_data = True
    scene.render.image_settings.file_format = 'OPEN_EXR'
    scene.render.image_settings.color_depth = '16'
    scene.render.filter_size = 1.15
    plane = next(o for o in scene.objects if o.name.startswith('Seamless'))
    z = plane.data.vertices[0].co.z
    for ob in scene.objects:
        if ob.type == 'MESH':
            ob.visible_camera = ob == plane
    target = Vector((35.,0.,z))
    camera = rig.camera(scene.collection,'Radiance probe',(35,0,350),target,w=320)
    scene.camera = camera

    def capture(name, side, span, samples, elevation=1., azimuth=0.):
        file = OUT / f'{key}-{name}.exr'
        if '--reuse' in sys.argv and file.is_file():
            return
        s = math.sqrt(1.-elevation**2)
        d = Vector((s*math.cos(azimuth),s*math.sin(azimuth),elevation))
        camera.location = target+360*d
        camera.rotation_euler = (-d).to_track_quat('-Z','Y').to_euler()
        camera.data.ortho_scale = span
        # The projection of a square on the floor is foreshortened along local Y.
        scene.render.pixel_aspect_x = 1./elevation
        scene.render.pixel_aspect_y = 1.
        scene.render.resolution_x = scene.render.resolution_y = side
        scene.cycles.samples = samples
        scene.render.filepath = str(file)
        bpy.context.view_layer.update()
        bpy.ops.render.render(scene=scene.name, write_still=True)
        print('Captured', key, name, flush=True)

    # Central contact and shadow detail. Directional samples include the whole
    # 154 metre transition into the coloured, camera-visible world.
    capture('detail',2048,128,64)
    capture('zenith',256,320,96)
    for row,depression in enumerate((.065,.255,.52,.78)):
        for i in range(16):
            capture(f'tilt-{row}-{i}',256,320,72,depression,i*math.tau/16)
    scene.render.use_persistent_data = False



def pack(scene):
    key = scene.name[:2]
    dest = ROOT / 'build' / 'plinth-light' / 'Atlas'
    dest.mkdir(exist_ok=True, parents=True)

    def read(name):
        img = bpy.data.images.load(str(OUT / f'{key}-{name}.exr'))
        pixels = np.empty(img.size[0]*img.size[1]*4, np.float32)
        img.pixels.foreach_get(pixels)
        bpy.data.images.remove(img)
        n = int(math.sqrt(len(pixels)//4))
        return np.log2(1.+64.*pixels.reshape(n,n,4)[:,:,:3])

    # The overhead probe looks towards -Z with local X pointing west. The
    # tilted probes point their local Y towards the centre of the set.
    stops = 5.25 if key == '02' else 8.
    atlas = np.zeros((4096,2304,4), np.float32)
    atlas[:,:,3] = 1.
    atlas[:2048,:2048,:3] = read('detail')[::-1,::-1]/stops
    top = read('zenith')[::-1,::-1]
    n = len(top)
    u = np.arange(n,dtype='f')-(n-1)*.5
    x,y = np.meshgrid(u,u)

    def tile(index,data):
        r,c = divmod(index,9)
        atlas[2048+n*r:2048+n*(r+1),n*c:n*(c+1),:3] = data
    tile(64,top/stops)

    # Reproject each square orthographic sample to the same floor points.
    # Preserve the high-res contact patch by storing only the change in
    # log radiance with view direction in each low-resolution tile.
    for i in range(16):
        a,b = math.cos(i*math.tau/16),math.sin(i*math.tau/16)
        col = np.clip(-x*b+y*a+(n-1)*.5,0,n-1.001)
        row = np.clip(-x*a-y*b+(n-1)*.5,0,n-1.001)
        j,k = row.astype(int),col.astype(int)
        fx,fy = (col-k)[:,:,None],(row-j)[:,:,None]
        for layer in range(4):
            sample = read(f'tilt-{layer}-{i}')
            low = sample[j,k]*(1-fx)+sample[j,k+1]*fx
            high = sample[j+1,k]*(1-fx)+sample[j+1,k+1]*fx
            delta = low*(1-fy)+high*fy-top
            for axis in (0,1):
                delta = (.7*delta+.15*np.roll(delta,1,axis)+.15*np.roll(delta,-1,axis))
            tile(layer*16+i,(128.+48.*delta)/255.)

    img = bpy.data.images.new('Studio light atlas', width=2304, height=4096, float_buffer=True)
    img.pixels.foreach_set(atlas.ravel())
    scene.view_settings.view_transform = 'Raw'
    scene.view_settings.look = 'None'
    scene.view_settings.exposure = 0.
    scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1.
    fmt = scene.render.image_settings
    fmt.file_format = 'JPEG'
    fmt.color_mode = 'RGB'
    fmt.quality = 97
    jpg = OUT / f'{key}.jpg'
    img.save_render(str(jpg),scene=scene)
    bpy.data.images.remove(img)
    name = 'plinth-'+key
    data = base64.b64encode(jpg.read_bytes()).decode('ascii')
    (dest / f'{name}.js').write_text(f'window.aircraftBlock("{name}","{data}")')
    print(name,len(data),flush=True)


for key in ('02','03'):
    scene = next(s for s in bpy.data.scenes if s.name.startswith(key))
    bake(scene)
    pack(scene)
