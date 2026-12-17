"""Offline airfield resources. Run from the repository root with
scripts/blender 'output/A380 Atlas/A380.blend' -P scripts/apron_light.py
Repeat with APRON_POSE=19, APRON_POSE=22 and APRON_POSE=48 for the other poses.
"""
from pathlib import Path
import base64, os, sys, zlib
import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
POSE = os.getenv('APRON_POSE', '01')
assert POSE in ('01','19','22','48')
SUFFIX = '' if POSE == '01' else '-' + POSE
OUT = ROOT / 'build' / 'apron-light' / 'Atlas'
OUT.mkdir(exist_ok=True, parents=True)
sys.path.insert(0, str(ROOT / 'src'))
import rig
import studio


def block(name, data):
    key = 'apron-' + name + SUFFIX
    encoded = base64.b64encode(data).decode('ascii')
    (OUT / (key + '.js')).write_text(f'window.aircraftBlock("{key}","{encoded}")')
    print(key, len(encoded), flush=True)


def irradiance(scene):
    # The aircraft remains visible to all secondary rays. Exclude the receiver
    # only from the direct sun so that the live sun shadow can move freely.
    rig.configure(scene, int(os.getenv('APRON_SAMPLES', '64')))
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 2
    scene.render.use_persistent_data = False
    scene.render.resolution_x = scene.render.resolution_y = int(os.getenv('APRON_SIZE', '2048'))
    scene.timeline_markers.clear()
    for ob in scene.objects:
        if ob.type == 'MESH':
            ob.visible_camera = False
    col = bpy.data.collections.new('Light receiver')
    scene.collection.children.link(col)
    scene.camera = rig.camera(col, 'Sky visibility', (36,0,85), (36,0,0), w=160)
    diffuse = studio.mat('Diffuse ground',(.22,.22,.22))
    tree = diffuse.node_tree
    bs = tree.nodes.new('ShaderNodeBsdfDiffuse')
    bs.inputs['Color'].default_value = (.22,.22,.22,1.)
    tree.links.new(bs.outputs[0],tree.nodes['Material Output'].inputs['Surface'])
    plane = studio.mesh('Receiver', [(-460,-460,0),(460,-460,0),(460,460,0),(-460,460,0)],
                        [(0,1,2,3)],col,diffuse,False)
    # Keep the actual concrete under the receiver for paths reflected back
    # onto the aircraft. It still receives the sun and lights the belly.
    plane.location.z = .011
    plane.visible_diffuse = plane.visible_glossy = False
    plane.visible_transmission = plane.visible_shadow = False
    exclude = bpy.data.collections.new('Sun exclusion')
    exclude.objects.link(plane)
    exclude.collection_objects[0].light_linking.link_state = 'EXCLUDE'
    scene.objects['High sun'].light_linking.receiver_collection = exclude
    scene.render.image_settings.file_format = 'OPEN_EXR'
    scene.render.image_settings.color_depth = '16'
    scene.render.filepath = str(OUT.parent / f'irradiance{SUFFIX}.exr')
    if '--reuse-light' not in sys.argv:
        bpy.ops.render.render(scene=scene.name, write_still=True)
    # A separate, linear direct-visibility pass for cameras that cannot fit
    # every parked caster in the live sun map. One texel spans 23.4 mm.
    if '--reuse-sun' in sys.argv:
        return
    scene.collection.children['Studio • Apron'].hide_render = True
    plane.location.z = 0
    sun = scene.objects['High sun']
    sun.light_linking.receiver_collection = None
    sun.data.color = (1,1,1)
    for ob in scene.objects:
        if ob.type == 'LIGHT' and ob != sun:
            ob.hide_render = True
    scene.world = None
    scene.camera.data.ortho_scale = 96
    scene.camera.location.x = 41
    scene.render.resolution_x = scene.render.resolution_y = 4096
    scene.cycles.max_bounces = 0
    scene.cycles.samples = 128
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = .012
    scene.cycles.adaptive_min_samples = 8
    scene.render.filepath = str(OUT.parent / f'sun{SUFFIX}.exr')
    bpy.ops.render.render(scene=scene.name, write_still=True)


def image_block(scene, name, filename, scale):
    img = bpy.data.images.load(str(filename))
    pixel = np.empty(img.size[0] * img.size[1] * 4, np.float32)
    img.pixels.foreach_get(pixel)
    if name == 'sun':
        # Normalize to the measured irradiance on an unoccluded patch.
        mono = pixel[0::4]
        white = np.median(mono[:img.size[0]])
        fraction = np.clip(mono/white,0,1)
        assert np.isfinite(white) and white > 0 and np.mean(fraction < .01) > .05
        fraction[fraction>.980] = 1.
        fraction[fraction<.004] = 0.
        pixel.reshape(-1,4)[:,:3] = fraction[:,None]
    else:
        pixel.reshape(-1,4)[:,:3] *= scale
    img.pixels.foreach_set(pixel)
    scene.view_settings.view_transform = 'Raw'
    scene.view_settings.look = 'None'
    scene.view_settings.exposure = 0
    fmt = scene.render.image_settings
    fmt.file_format = 'JPEG'
    fmt.color_mode = 'BW' if name != 'light' else 'RGB'
    fmt.quality = 88 if name == 'noise' else 97
    out = OUT.parent / f'{name}{SUFFIX}.jpg'
    img.save_render(str(out), scene=scene)
    block(name, out.read_bytes())
    bpy.data.images.remove(img)


def noise():
    # Project the actual texture node over a square large enough for the
    # whole slab grid. Reuse its frequency bands at the other two scales.
    s = bpy.data.scenes.new('Concrete')
    rig.configure(s, 1)
    s.cycles.use_denoising = False
    s.cycles.use_adaptive_sampling = False
    s.cycles.device = 'CPU'
    s.render.resolution_x = s.render.resolution_y = 2048
    s.render.filter_size = .02
    s.camera = rig.camera(s.collection,'Texture',(33,0,2),(33,0,0),w=336)
    mat = bpy.data.materials['Stage • concrete'].copy()
    studio.mesh('Concrete', [(-460,-460,0),(460,-460,0),(460,460,0),(-460,460,0)],
                [(0,1,2,3)],s.collection,mat,False)
    nt = mat.node_tree
    n = min((n for n in nt.nodes if n.type == 'TEX_NOISE'), key=lambda n:n.inputs['Scale'].default_value)
    nt.links.new(n.outputs['Fac'], nt.nodes['Material Output'].inputs['Surface'])
    s.render.image_settings.file_format = 'OPEN_EXR'
    s.render.image_settings.color_depth = '16'
    s.render.filepath = str(OUT.parent / 'noise.exr')
    bpy.ops.render.render(scene=s.name, write_still=True)
    image_block(s, 'noise', s.render.filepath, 1)


def field(scene):
    # A small spatial index of physical rectangles. The shader integrates
    # their projected coverage analytically, including the 12 cm stripes.
    runway = scene.collection.children['Studio • Apron'].objects
    lines = np.zeros((74,90,16,4), '<f4')
    counts = np.zeros(lines.shape[:2], np.int32)
    marks = []
    for name in ['Arrival centreline and service markings','Remote taxiways • striping']:
        mesh = runway[name].data
        for poly in mesh.polygons:
            if poly.normal.z < .99:
                continue
            xy = np.array([mesh.vertices[i].co[:2] for i in poly.vertices])
            style = mesh.materials[poly.material_index].name.split()[-1]
            marks.append((poly.center.z,xy.min(axis=0),xy.max(axis=0),style))
    for _,lo,hi,style in sorted(marks, key=lambda a:a[0]):
        x0,y0 = np.maximum(0,np.floor((lo+147)/4)).astype(int)
        x1,y1 = np.ceil((hi+149)/4).astype(int)
        signs = {'black':(1,1),'yellow':(-1,1),'Chalk':(1,-1),'paint':(-1,-1)}
        for j in range(y0,min(74,y1)):
            for i in range(x0,min(90,x1)):
                lines[j,i,counts[j,i]] = [*(.5*(lo+hi)),*(.5*(hi-lo)*signs[style])]
                counts[j,i] += 1
    layers = int(counts.max())
    print('Rectangles per tile', layers, flush=True)
    colors = runway['Cast slab grid'].data.attributes['Batch'].data
    slabs = np.array([colors[i].color[0] for i in range(0,len(colors),8)], '<f4').reshape(54,48).T

    # Two material batches from the exact apron scene. Horizontal coplanar
    # strips keep their source order. The skyline keeps full parallax.
    terrain, skyline = [], []
    for name in ['Backdrop • Grass, runway and distant hills', 'Backdrop • Control tower and hangars']:
        mesh = runway[name].data
        palette = []
        for mat in mesh.materials:
            bs = mat.node_tree.nodes['Principled BSDF']
            palette.append([*mat.diffuse_color[:3], bs.inputs['Emission Strength'].default_value])
        for tri in mesh.loop_triangles:
            xyz = [mesh.vertices[v].co[:] for v in tri.vertices]
            if xyz[0][2] == xyz[1][2] == xyz[2][2] and name.startswith('Backdrop • Grass'):
                # Runway paint is well below pixel size. The viewer filters
                # its exact stripe pattern on the asphalt instead.
                if xyz[0][2] < -.05 or mesh.materials[tri.material_index].name.endswith('Range markings'):
                    continue
                batch = terrain
            else:
                batch = skyline
            batch.extend((*p,*palette[tri.material_index]) for p in xyz)
    # Structure of arrays keeps decompression directly usable by WebGL.
    records = [np.array([layers,len(terrain),len(skyline)],'<i4'),slabs,lines[:,:,:layers]]
    for batch in (terrain,skyline):
        data = np.array(batch,'<f4')
        records.extend([data[:,:3],np.rint(data[:,3:]*255).astype('u1')])
    block('field',zlib.compress(b''.join(a.tobytes() for a in records),9))
    block('stand',(ROOT/'assets'/'stand.jpg').read_bytes())


scene = next(s for s in bpy.data.scenes if s.name.startswith(POSE+' '))
bpy.context.window.scene = scene
if POSE=='48':scene.frame_set(1)
if not SUFFIX:
    field(scene)
exr = OUT.parent / f'irradiance{SUFFIX}.exr'
irradiance(scene)
image_block(scene, 'sun', OUT.parent / f'sun{SUFFIX}.exr', 1.)
image_block(scene, 'light', exr, .5/.22)
if not SUFFIX:
    noise()
